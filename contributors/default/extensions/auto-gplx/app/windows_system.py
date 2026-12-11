"""The Windows system of the keys engine (engine.py): keys and clicks through SendInput, the keys held through GetAsyncKeyState, the
click through winsound and the spoken count through the speech of Windows (System.Speech, by a PowerShell that stays open).

Windows lets an app do all of that to the apps of the same person without asking, with two limits it keeps: an app run as
administrator does not take keys and clicks from one that is not (UIPI), and a few games and anti-cheat programs refuse them.
Apart from where an answer is (found through UI Automation, with the `uiautomation` package), only the standard library is used, and the calls go
through `user32`, which a test can replace, so the logic is tested on any system.
"""
import ctypes
import os
import subprocess
import tempfile
import threading
import time

import key_sequence
from click_sound import click_wave
from engine import InputUnavailable

INPUT_MOUSE, INPUT_KEYBOARD = 0, 1
KEYEVENTF_EXTENDEDKEY, KEYEVENTF_KEYUP = 0x0001, 0x0002
MOUSEEVENTF_MOVE, MOUSEEVENTF_LEFTDOWN, MOUSEEVENTF_LEFTUP = 0x0001, 0x0002, 0x0004
MOUSEEVENTF_VIRTUALDESK, MOUSEEVENTF_ABSOLUTE = 0x4000, 0x8000
SM_XVIRTUALSCREEN, SM_YVIRTUALSCREEN, SM_CXVIRTUALSCREEN, SM_CYVIRTUALSCREEN = 76, 77, 78, 79
MAPVK_VK_TO_VSC, MAPVK_VSC_TO_VK = 0, 1
ABSOLUTE_MAX = 65535  # the pointer is told where it is as a part of this, over the whole desktop
KEY_GAP = 0.02  # between a key going down and coming up
MODIFIER_WAIT = 0.6  # the most a key waits for the modifier the person holds to come up
CREATE_NO_WINDOW = 0x08000000
SEARCH_LIMIT = 4000  # the most elements one look for an answer goes through: the window of an app has some hundreds
SEARCH_TIME = 2.0  # seconds one look may take

VK_ESCAPE, VK_LBUTTON = 0x1B, 0x01
VK_ALT, VK_SHIFT, VK_CONTROL, VK_LWIN, VK_RWIN = 0x12, 0x10, 0x11, 0x5B, 0x5C  # VK_MENU is either Alt
MODIFIER_VKS = {"ctrl": (VK_CONTROL,), "alt": (VK_ALT,), "shift": (VK_SHIFT,), "cmd": (VK_LWIN, VK_RWIN)}  # the names of key_sequence.MODIFIERS; cmd is the Windows key

# the virtual key of each key the engine can press
VKEYS = {
    "0": 0x30, "1": 0x31, "2": 0x32, "3": 0x33, "4": 0x34, "5": 0x35, "6": 0x36, "7": 0x37, "8": 0x38, "9": 0x39,
    "left": 0x25, "up": 0x26, "right": 0x27, "down": 0x28, "space": 0x20, "tab": 0x09, "return": 0x0D,
    **{letter: ord(letter.upper()) for letter in "abcdefghijklmnopqrstuvwxyz"},  # VK_A to VK_Z are the codes of the capital letters
}
EXTENDED = ("left", "up", "right", "down")  # told apart from the arrows of the number pad by this flag
# The shortcut keys by the place on the keyboard (the scan codes of a US keyboard), so a layout that has them elsewhere still has them under the
# same fingers; the virtual keys of a US keyboard are what is used when the layout cannot say.
SHORTCUT_SCANCODES = {
    "/": 0x35, ".": 0x34, ",": 0x33, ";": 0x27, "'": 0x28, "[": 0x1A, "]": 0x1B, "\\": 0x2B, "-": 0x0C, "=": 0x0D, "`": 0x29,
    **{key: 0x02 + number for number, key in enumerate("123456789")}, "0": 0x0B,
    **{key: scan for scan, key in zip(range(0x10, 0x1A), "qwertyuiop")},
    **{key: scan for scan, key in zip(range(0x1E, 0x27), "asdfghjkl")},
    **{key: scan for scan, key in zip(range(0x2C, 0x33), "zxcvbnm")},
}
SHORTCUT_FALLBACK_VKS = {
    "/": 0xBF, ".": 0xBE, ",": 0xBC, ";": 0xBA, "'": 0xDE, "[": 0xDB, "]": 0xDD, "\\": 0xDC, "-": 0xBD, "=": 0xBB, "`": 0xC0,
    **{key: ord(key.upper()) for key in "abcdefghijklmnopqrstuvwxyz0123456789"},
}
SHORTCUT_SCANCODE_NAMES = {scan: key for key, scan in SHORTCUT_SCANCODES.items()}  # for the window, which learns a shortcut from the key pressed

SPEAKER_SCRIPT = (
    "Add-Type -AssemblyName System.Speech; $s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
    "while (($line = [Console]::In.ReadLine()) -ne $null) { $s.SpeakAsyncCancelAll(); if ($line.Length -gt 0) { $s.SpeakAsync($line) | Out-Null } }"
)


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [("dx", ctypes.c_int32), ("dy", ctypes.c_int32), ("mouseData", ctypes.c_uint32), ("dwFlags", ctypes.c_uint32),
                ("time", ctypes.c_uint32), ("dwExtraInfo", ctypes.c_size_t)]


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [("wVk", ctypes.c_uint16), ("wScan", ctypes.c_uint16), ("dwFlags", ctypes.c_uint32), ("time", ctypes.c_uint32),
                ("dwExtraInfo", ctypes.c_size_t)]


class HARDWAREINPUT(ctypes.Structure):
    _fields_ = [("uMsg", ctypes.c_uint32), ("wParamL", ctypes.c_uint16), ("wParamH", ctypes.c_uint16)]


class INPUTUNION(ctypes.Union):
    _fields_ = [("mi", MOUSEINPUT), ("ki", KEYBDINPUT), ("hi", HARDWAREINPUT)]


class INPUT(ctypes.Structure):
    _fields_ = [("type", ctypes.c_uint32), ("u", INPUTUNION)]  # 40 bytes on a 64-bit Windows, which is what SendInput wants


class POINT(ctypes.Structure):
    _fields_ = [("x", ctypes.c_int32), ("y", ctypes.c_int32)]


def to_normalized(value, origin, size):
    """Where `value` pixels of a desktop that starts at `origin` and is `size` wide are on the 0 to ABSOLUTE_MAX axis."""
    return max(0, min(ABSOLUTE_MAX, round((value - origin) * ABSOLUTE_MAX / max(size - 1, 1))))


def key_input(vk, scan, up, extended):
    flags = (KEYEVENTF_KEYUP if up else 0) | (KEYEVENTF_EXTENDEDKEY if extended else 0)
    event = INPUT(type=INPUT_KEYBOARD)

    event.u.ki = KEYBDINPUT(wVk=vk, wScan=scan, dwFlags=flags)

    return event


def mouse_input(flags, x=0, y=0):
    event = INPUT(type=INPUT_MOUSE)

    event.u.mi = MOUSEINPUT(dx=x, dy=y, dwFlags=flags)

    return event


class Speaker:
    """The speech of Windows, through a PowerShell that stays open and says each line it is given (the next line cuts the last one)."""

    def __init__(self):
        self.process = None

    def say(self, words):
        if self.process is None or self.process.poll() is not None:
            try:
                self.process = subprocess.Popen(
                    ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", SPEAKER_SCRIPT],
                    stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                    creationflags=CREATE_NO_WINDOW, text=True,
                )
            except OSError:
                self.process = None

                return

        self.write(words)

    def stop(self):
        if self.process is not None and self.process.poll() is None:
            self.write("")

    def write(self, line):
        try:
            self.process.stdin.write(line + "\n")
            self.process.stdin.flush()
        except (OSError, ValueError):
            self.process = None

    def close(self):
        if self.process is not None:
            try:
                self.process.stdin.close()
            except (OSError, ValueError):
                pass

            self.process.terminate()
            self.process = None


class Sounds:
    """The click, through winsound, and the spoken count."""

    def __init__(self, folder=None):
        folder = folder or os.path.join(tempfile.gettempdir(), "auto-gplx")
        self.click_path = os.path.join(folder, "click.wav")
        self.speaker = Speaker()

        if not os.path.exists(self.click_path):
            click_wave(self.click_path)

    def ping(self):
        import winsound

        winsound.PlaySound(self.click_path, winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT)

    def say(self, words):
        self.speaker.say(words)

    def stop(self):
        self.speaker.stop()

    def close(self):
        self.speaker.close()


class WindowsSystem:
    """The system of the engine on Windows. The engine's thread is the only one that sends keys and clicks.

    `user32` is the library of Windows that does the work; a test gives another one.
    """

    def __init__(self, sounds=None, show_step=None, user32=None):
        if user32 is None:
            try:
                user32 = ctypes.windll.user32
            except AttributeError:
                raise InputUnavailable("this is not Windows")

            user32.GetAsyncKeyState.restype = ctypes.c_short

            try:
                user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))  # per monitor: the pixels of the screen, not the scaled ones
            except (AttributeError, OSError):
                pass  # already set by the window, or an older Windows

        self.user32 = user32
        self.sounds = sounds
        self.shown = show_step
        self.lock = threading.Lock()
        self.shortcut_vks = {key: self.user32.MapVirtualKeyW(scan, MAPVK_VSC_TO_VK) or SHORTCUT_FALLBACK_VKS[key]
                             for key, scan in SHORTCUT_SCANCODES.items()}

    now = staticmethod(time.monotonic)

    @staticmethod
    def wait(cancel, seconds):
        return cancel.wait(seconds)

    def send(self, *events):
        array = (INPUT * len(events))(*events)

        return self.user32.SendInput(len(events), array, ctypes.sizeof(INPUT))

    def down(self, vk):
        return bool(self.user32.GetAsyncKeyState(vk) & 0x8000)

    def desktop(self):
        """(x, y, width, height) of the whole desktop, in the pixels the cursor is given in."""
        metrics = self.user32.GetSystemMetrics

        return metrics(SM_XVIRTUALSCREEN), metrics(SM_YVIRTUALSCREEN), metrics(SM_CXVIRTUALSCREEN), metrics(SM_CYVIRTUALSCREEN)

    def press_key(self, name):
        """Press and release a key, once the modifiers the person may hold are up (so it is not a shortcut of the app in front)."""
        vk = VKEYS[name]
        scan = self.user32.MapVirtualKeyW(vk, MAPVK_VK_TO_VSC)
        extended = name in EXTENDED
        deadline = time.monotonic() + MODIFIER_WAIT

        while self.modifier_down() and time.monotonic() < deadline:
            time.sleep(0.01)

        with self.lock:
            self.send(key_input(vk, scan, False, extended))
            time.sleep(KEY_GAP)
            self.send(key_input(vk, scan, True, extended))

    def click(self, x, y, count=1, gap=KEY_GAP):
        """Click with the left button `count` times, `gap` seconds apart (2 is a double click)."""
        left, top, width, height = self.desktop()
        move = MOUSEEVENTF_MOVE | MOUSEEVENTF_ABSOLUTE | MOUSEEVENTF_VIRTUALDESK

        with self.lock:
            self.send(mouse_input(move, to_normalized(x, left, width), to_normalized(y, top, height)))
            time.sleep(KEY_GAP)

            for number in range(count):
                if number:
                    time.sleep(gap)

                self.send(mouse_input(MOUSEEVENTF_LEFTDOWN))
                time.sleep(KEY_GAP)
                self.send(mouse_input(MOUSEEVENTF_LEFTUP))

    @staticmethod
    def find_option(number):
        """Where the answer that begins with `number` and a dash is, in the window in front (None when it is not there): asked of the app itself through
        UI Automation, which says the text and the place of what it shows, so nothing on the screen is read."""
        import uiautomation  # here and nowhere else: the rest of this file needs nothing that is not in Python

        with uiautomation.UIAutomationInitializerInThread():  # the thread of the engine is not the one that began COM
            window = uiautomation.GetForegroundControl()

            if window is None or window.ProcessId == os.getpid():
                return None  # this window has not stepped aside yet

            deadline = time.monotonic() + SEARCH_TIME

            for count, (control, _depth) in enumerate(uiautomation.WalkControl(window, includeTop=True)):
                if count >= SEARCH_LIMIT or time.monotonic() > deadline:
                    return None

                if key_sequence.option_matches(control.Name, number):
                    area = control.BoundingRectangle

                    if area.width() > 0 and area.height() > 0:
                        return area.xcenter(), area.ycenter()

        return None

    @staticmethod
    def read_texts():
        """Every text the window in front says (empty when there is none, or it is this one): what the Smart Pointer tab reads the question in, asked of
        the app itself through UI Automation, with the same limits as find_option."""
        import uiautomation  # here and nowhere else: the rest of this file needs nothing that is not in Python

        with uiautomation.UIAutomationInitializerInThread():
            window = uiautomation.GetForegroundControl()

            if window is None or window.ProcessId == os.getpid():
                return []

            deadline = time.monotonic() + SEARCH_TIME
            texts = []

            for count, (control, _depth) in enumerate(uiautomation.WalkControl(window, includeTop=True)):
                if count >= SEARCH_LIMIT or time.monotonic() > deadline:
                    break

                if isinstance(control.Name, str) and control.Name.strip():
                    texts.append(control.Name)

        return texts

    def pointer(self):
        """(x, y, whether the left button is down) of the cursor, on the whole desktop."""
        point = POINT()

        self.user32.GetCursorPos(ctypes.byref(point))

        return point.x, point.y, self.down(VK_LBUTTON)

    def modifiers_held(self):
        """The modifier keys held now, as a set of names of key_sequence.MODIFIERS."""
        return frozenset(name for name, vks in MODIFIER_VKS.items() if any(self.down(vk) for vk in vks))

    def shortcuts_down(self, bindings):
        """For each of `bindings`, whether it is held now: its key together with exactly its modifiers."""
        held = self.modifiers_held()

        return [held == binding.mods and self.down(self.shortcut_vks[binding.key]) for binding in bindings]

    def modifier_down(self):
        """Whether any modifier key is held."""
        return bool(self.modifiers_held())

    def escape_down(self):
        return self.down(VK_ESCAPE)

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

    def close(self):
        if self.sounds and hasattr(self.sounds, "close"):
            self.sounds.close()


def check(user32=None):
    """What the person (and whoever helps) needs to know about whether this machine lets the app work: a list of lines."""
    try:
        system = WindowsSystem(user32=user32)
    except InputUnavailable as error:
        return [f"keys and clicks: NOT allowed: {error}"]

    lines = []
    left, top, width, height = system.desktop()

    lines.append(f"desktop: {width} x {height} at ({left}, {top})")

    # A key that no keyboard has (VK 0xFF) is sent down and up: it does nothing, and shows whether Windows takes input from this app.
    sent = system.send(key_input(0xFF, 0, False, False), key_input(0xFF, 0, True, False))

    lines.append("keys and clicks: allowed" if sent == 2 else "keys and clicks: NOT allowed (Windows did not take them)")
    lines.append(f"cursor: {system.pointer()[:2]}")
    lines.append("shortcut keys on this keyboard (/ . ,): " + ", ".join(hex(system.shortcut_vks[key]) for key in "/.,"))
    lines.append("note: an app that runs as administrator does not take keys and clicks from this one unless this one does too")

    return lines


assert ctypes.sizeof(INPUT) in (28, 40), "INPUT is 28 bytes on a 32-bit system and 40 on a 64-bit one"
assert set(VKEYS) == set(key_sequence.KEY_NAMES.values()), "every key the engine can press must have a virtual key"
