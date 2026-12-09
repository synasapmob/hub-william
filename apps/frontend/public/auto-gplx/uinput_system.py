"""The Linux system of the keys engine (engine.py) for a session that has no X server to talk to: Wayland.

Wayland keeps an app from sending keys and clicks to other apps and from seeing the keys they get, so this works one level
down, with the kernel: a virtual keyboard and a virtual mouse made through /dev/uinput send the keys and the clicks, and the
keys held are read from the keyboards in /dev/input. Both need a permission the installer gives (see auto-gplx-linux.sh).
Nothing here is imported from outside the standard library, so the tables and the numbers are tested on any system.
"""
import fcntl
import glob
import os
import struct
import threading
import time

import key_sequence
from engine import InputUnavailable  # noqa: F401  (raised here, and the name is kept for whoever imports it from here)

EV_SYN, EV_KEY, EV_ABS = 0, 1, 3
SYN_REPORT = 0
ABS_X, ABS_Y = 0, 1
BTN_LEFT, BTN_RIGHT, BTN_MIDDLE = 0x110, 0x111, 0x112
KEY_A, KEY_SPACE, KEY_ESC = 30, 57, 1
KEY_MAX = 0x2FF
ABS_MAX = 32767  # the pointer is told where it is as a part of this, and the system puts it on the desktop
BUS_USB = 3
VIRTUAL_NAME = "Auto GPLX virtual"  # the names of the two devices begin so, and the keyboards that are read do not
INPUT_EVENT = struct.Struct("llHHi")  # struct input_event of a 64-bit system: the time, then type, code and value
SETTLE = 0.5  # seconds a new device is given to be noticed by the system before it is used
KEY_GAP = 0.02  # between a key going down and coming up
MODIFIER_WAIT = 0.6  # the most a key waits for the modifier the person holds to come up
RESCAN_SECONDS = 3.0  # how often the keyboards are looked for again (one may be plugged in)
KEYBOARD_STATE_BYTES = 96  # KEY_MAX + 1 bits

# the number of a key of Linux (input-event-codes.h) for each key the engine can press: the physical key, whatever the layout
KEYCODES = {
    "0": 11, "1": 2, "2": 3, "3": 4, "4": 5, "5": 6, "6": 7, "7": 8, "8": 9, "9": 10,
    "up": 103, "down": 108, "left": 105, "right": 106, "space": 57, "tab": 15, "return": 28,
    "a": 30, "b": 48, "c": 46, "d": 32, "e": 18, "f": 33, "g": 34, "h": 35, "i": 23, "j": 36, "k": 37, "l": 38, "m": 50,
    "n": 49, "o": 24, "p": 25, "q": 16, "r": 19, "s": 31, "t": 20, "u": 22, "v": 47, "w": 17, "x": 45, "y": 21, "z": 44,
}
SHORTCUT_CODES = (53, 52, 51)  # slash, period and comma, in the order of key_sequence.SHORTCUTS
ALT_CODES = (56, 100)  # left and right Alt
OTHER_MODIFIER_CODES = (42, 54, 29, 97, 125, 126)  # the Shifts, the Controls, the Supers


def ioctl_number(direction, kind, number, size):
    """_IOC of Linux: the direction (1 write, 2 read) in the top two bits, then the size, the letter and the number."""
    return (direction << 30) | (size << 16) | (ord(kind) << 8) | number


UI_DEV_CREATE = ioctl_number(0, "U", 1, 0)
UI_DEV_DESTROY = ioctl_number(0, "U", 2, 0)
UI_DEV_SETUP = ioctl_number(1, "U", 3, 92)  # struct uinput_setup: the id (8 bytes), the name (80), the force feedback effects (4)
UI_ABS_SETUP = ioctl_number(1, "U", 4, 28)  # struct uinput_abs_setup: the axis (2, and 2 of padding), then struct input_absinfo (24)
UI_SET_EVBIT = ioctl_number(1, "U", 100, 4)
UI_SET_KEYBIT = ioctl_number(1, "U", 101, 4)
UI_SET_ABSBIT = ioctl_number(1, "U", 103, 4)


def eviocgkey(size):
    return ioctl_number(2, "E", 0x18, size)


def eviocgbit(event_type, size):
    return ioctl_number(2, "E", 0x20 + event_type, size)


def eviocgname(size):
    return ioctl_number(2, "E", 0x06, size)


def bit_set(state, code):
    return code // 8 < len(state) and bool(state[code // 8] >> (code % 8) & 1)


def to_absolute(value, origin, size):
    """Where `value` pixels of a desktop that starts at `origin` and is `size` wide are on the 0 to ABS_MAX axis."""
    return max(0, min(ABS_MAX, int((value - origin + 0.5) / size * ABS_MAX)))


class VirtualDevice:
    """A device made through /dev/uinput: it is there as long as this object is, and sends the events it is given."""

    def __init__(self, name, keys=(), axes=()):
        try:
            self.fd = os.open("/dev/uinput", os.O_WRONLY | os.O_NONBLOCK)
        except PermissionError:
            raise InputUnavailable("this user may not use /dev/uinput (to send keys and clicks); run the installer again, it gives the permission")
        except FileNotFoundError:
            raise InputUnavailable("/dev/uinput is not there (to send keys and clicks); run the installer again, it loads it")

        try:
            fcntl.ioctl(self.fd, UI_SET_EVBIT, EV_KEY)

            for code in keys:
                fcntl.ioctl(self.fd, UI_SET_KEYBIT, code)

            if axes:
                fcntl.ioctl(self.fd, UI_SET_EVBIT, EV_ABS)

            for axis in axes:
                fcntl.ioctl(self.fd, UI_SET_ABSBIT, axis)
                fcntl.ioctl(self.fd, UI_ABS_SETUP, struct.pack("Hxx6i", axis, 0, 0, ABS_MAX, 0, 0, 0))  # the axis, then value, minimum, maximum, fuzz, flat, resolution

            fcntl.ioctl(self.fd, UI_DEV_SETUP, struct.pack("HHHH80sI", BUS_USB, 0x1209, 0x0001, 1, name.encode(), 0))
            fcntl.ioctl(self.fd, UI_DEV_CREATE)
        except OSError as error:
            os.close(self.fd)

            raise InputUnavailable(f"/dev/uinput would not make a device: {error}")

        time.sleep(SETTLE)

    def send(self, *events):
        """Writes (type, code, value) events and closes them with a SYN_REPORT, so the system takes them as one."""
        data = b"".join(INPUT_EVENT.pack(0, 0, kind, code, value) for kind, code, value in (*events, (EV_SYN, SYN_REPORT, 0)))

        os.write(self.fd, data)

    def close(self):
        try:
            fcntl.ioctl(self.fd, UI_DEV_DESTROY)
        finally:
            os.close(self.fd)


class Keyboards:
    """The keys held on the keyboards of the machine, read as a state (the keys of Xlib's query_keymap), not as events."""

    def __init__(self, directory="/dev/input"):
        self.directory = directory
        self.devices = {}  # path -> file descriptor
        self.denied = 0  # the devices that exist and may not be read
        self.scanned = None

    def scan(self):
        self.scanned = time.monotonic()
        self.denied = 0

        for path in glob.glob(os.path.join(self.directory, "event*")):
            if path in self.devices:
                continue

            try:
                fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK)
            except PermissionError:
                self.denied += 1

                continue
            except OSError:
                continue

            try:
                name = bytearray(256)

                fcntl.ioctl(fd, eviocgname(256), name)

                capabilities = bytearray(KEY_MAX // 8 + 1)

                fcntl.ioctl(fd, eviocgbit(EV_KEY, len(capabilities)), capabilities)

                keyboard = bit_set(capabilities, KEY_A) and bit_set(capabilities, KEY_SPACE)

                if not keyboard or bytes(name).startswith(VIRTUAL_NAME.encode()):
                    os.close(fd)

                    continue
            except OSError:
                os.close(fd)

                continue

            self.devices[path] = fd

    def held(self):
        """The set of the codes of the keys that are down on any keyboard."""
        if self.scanned is None or time.monotonic() - self.scanned > RESCAN_SECONDS:
            self.scan()

        down = set()

        for path, fd in list(self.devices.items()):
            state = bytearray(KEYBOARD_STATE_BYTES)

            try:
                fcntl.ioctl(fd, eviocgkey(KEYBOARD_STATE_BYTES), state)
            except OSError:  # unplugged
                os.close(fd)

                del self.devices[path]

                continue

            down.update(code for code in (*ALT_CODES, *OTHER_MODIFIER_CODES, *SHORTCUT_CODES, KEY_ESC, *KEYCODES.values()) if bit_set(state, code))

        return down

    def close(self):
        for fd in self.devices.values():
            os.close(fd)

        self.devices.clear()


class InputSystem:
    """The system of the engine through uinput and /dev/input. The engine's thread is the only one that sends keys and clicks.

    `desktop` is a function that gives (x, y, width, height) of the whole desktop in the pixels the positions are in.
    """

    def __init__(self, desktop, sounds=None, show_step=None, input_directory="/dev/input"):
        self.desktop = desktop
        self.sounds = sounds
        self.shown = show_step
        self.lock = threading.Lock()
        self.keyboards = Keyboards(input_directory)
        self.keyboard = VirtualDevice(f"{VIRTUAL_NAME} keyboard", keys=sorted(set(KEYCODES.values())))
        self.pointer = None

        try:
            self.pointer = VirtualDevice(f"{VIRTUAL_NAME} pointer", keys=(BTN_LEFT, BTN_RIGHT, BTN_MIDDLE), axes=(ABS_X, ABS_Y))
        except InputUnavailable:
            self.keyboard.close()

            raise

        self.keyboards.scan()

    def close(self):
        for device in (self.keyboard, self.pointer):
            device.close()

        self.keyboards.close()

    now = staticmethod(time.monotonic)

    @staticmethod
    def wait(cancel, seconds):
        return cancel.wait(seconds)

    def press_key(self, name):
        """Press and release a key, once the modifier the person may hold is up (so it is not a shortcut of the app in front)."""
        code = KEYCODES[name]
        deadline = time.monotonic() + MODIFIER_WAIT

        while self.modifier_down() and time.monotonic() < deadline:
            time.sleep(0.01)

        with self.lock:
            self.keyboard.send((EV_KEY, code, 1))
            time.sleep(KEY_GAP)
            self.keyboard.send((EV_KEY, code, 0))

    def click(self, x, y, count=1, gap=KEY_GAP):
        """Click with the left button `count` times, `gap` seconds apart (2 is a double click)."""
        left, top, width, height = self.desktop()

        with self.lock:
            self.pointer.send((EV_ABS, ABS_X, to_absolute(x, left, width)), (EV_ABS, ABS_Y, to_absolute(y, top, height)))
            time.sleep(KEY_GAP)

            for number in range(count):
                if number:
                    time.sleep(gap)

                self.pointer.send((EV_KEY, BTN_LEFT, 1))
                time.sleep(KEY_GAP)
                self.pointer.send((EV_KEY, BTN_LEFT, 0))

    def shortcuts_down(self):
        """For each of SHORTCUTS, whether it is held now: its key together with Alt, and no other modifier."""
        held = self.keyboards.held()
        alt_only = any(code in held for code in ALT_CODES) and not any(code in held for code in OTHER_MODIFIER_CODES)

        return [alt_only and code in held for code in SHORTCUT_CODES]

    def modifier_down(self):
        held = self.keyboards.held()

        return any(code in held for code in ALT_CODES)

    def escape_down(self):
        return KEY_ESC in self.keyboards.held()

    def ping(self):
        if self.sounds:
            self.sounds.ping()

    def say(self, words):
        if self.sounds:
            self.sounds.say(words)

    def stop_speaking(self):
        if self.sounds:
            self.sounds.stop()

    def show_step(self, number):
        if self.shown:
            self.shown(number)


def check(input_directory="/dev/input"):
    """What the person (and whoever helps) needs to know about whether this machine lets the app work: a list of lines."""
    lines = []

    try:
        device = VirtualDevice(f"{VIRTUAL_NAME} check", keys=(KEY_A,))

        device.close()
        lines.append("virtual keyboard and mouse: allowed")
    except InputUnavailable as error:
        lines.append(f"virtual keyboard and mouse: NOT allowed: {error}")

    keyboards = Keyboards(input_directory)

    keyboards.scan()
    lines.append(f"keyboards that can be read: {len(keyboards.devices)}" + (f" ({keyboards.denied} more that may not be read)" if keyboards.denied else ""))

    if keyboards.denied and not keyboards.devices:
        lines.append("the keys held cannot be seen: run the installer again, it gives the permission")

    keyboards.close()

    return lines


assert INPUT_EVENT.size == 24, "the layout of input_event is that of a 64-bit system"
assert set(KEYCODES) == set(key_sequence.KEY_NAMES.values()), "every key the engine can press must have a code"
