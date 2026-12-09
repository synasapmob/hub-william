"""What the keys engine (engine.py) asks of Linux, on X11: the keys and clicks, the keys held, and the sounds.

Keys and clicks are sent through the XTEST extension and the keys held are read from the X server, so this works on an
X11 session (Xorg, Xfce, GNOME on Xorg) and for the windows of XWayland, but not for the apps of a Wayland session.
`xdotool` is not needed: python-xlib does it all.
"""
import os
import shutil
import struct
import subprocess
import threading
import time
import wave

from Xlib import X, XK, display
from Xlib.ext import xtest

import key_sequence

KEY_GAP = 0.02  # between a key going down and coming up
KEYSYMS = {  # the name of a key (see KEY_NAMES) in the names X11 knows
    **{digit: digit for digit in "0123456789"},
    "up": "Up", "down": "Down", "left": "Left", "right": "Right", "space": "space", "tab": "Tab", "return": "Return",
}
ALT = ("Alt_L", "Alt_R")
OTHER_MODIFIERS = ("Shift_L", "Shift_R", "Control_L", "Control_R", "Super_L", "Super_R", "Meta_L", "Meta_R", "ISO_Level3_Shift")
PLAYERS = (("paplay",), ("pw-play",), ("aplay", "-q"))  # what plays a sound file, in the order tried
SPEAKERS = (("espeak-ng", "-s", "150"), ("espeak", "-s", "150"), ("spd-say", "-w"))  # what says a sentence


class X11System:
    """The system of the engine on X11. The engine's thread is the only one that calls the keys and clicks."""

    def __init__(self, sounds=None, show_number=None, display_name=None):
        self.display = display.Display(display_name)
        self.lock = threading.Lock()  # python-xlib's connection is for one thread at a time
        self.sounds = sounds
        self.shown = show_number
        self.codes = {name: self.keycode(keysym) for name, keysym in KEYSYMS.items()}
        self.shortcut_codes = [self.keycode(name) for name in key_sequence.SHORTCUT_KEYS]
        self.alt_codes = [self.keycode(name) for name in ALT]
        self.other_codes = [self.keycode(name) for name in OTHER_MODIFIERS if self.keycode(name)]

    def keycode(self, keysym):
        return self.display.keysym_to_keycode(XK.string_to_keysym(keysym))

    now = staticmethod(time.monotonic)

    @staticmethod
    def wait(cancel, seconds):
        return cancel.wait(seconds)

    def held(self):
        """The keycodes down now."""
        keymap = self.display.query_keymap()

        return {code for code in range(8, 256) if keymap[code // 8] & (1 << (code % 8))}

    def fake(self, kind, detail, x=0, y=0):
        xtest.fake_input(self.display, kind, detail, X.CurrentTime, X.NONE, x, y)

    def press_key(self, name):
        """Press and release a key. A modifier the person holds is let go for that moment, so it does not turn the key into a shortcut."""
        code = self.codes[name]

        with self.lock:
            modifiers = [held for held in self.held() if held in self.alt_codes + self.other_codes]

            for modifier in modifiers:
                self.fake(X.KeyRelease, modifier)

            self.fake(X.KeyPress, code)
            self.display.sync()
            time.sleep(KEY_GAP)
            self.fake(X.KeyRelease, code)

            for modifier in modifiers:
                self.fake(X.KeyPress, modifier)

            self.display.sync()

    def click(self, x, y):
        with self.lock:
            self.fake(X.MotionNotify, 0, x, y)
            self.fake(X.ButtonPress, 1)
            self.display.sync()
            time.sleep(KEY_GAP)
            self.fake(X.ButtonRelease, 1)
            self.display.sync()

    def shortcuts_down(self):
        """For each of SHORTCUTS, whether it is held now: its key together with Alt, and no other modifier."""
        with self.lock:
            held = self.held()

        alt_only = any(code in held for code in self.alt_codes) and not any(code in held for code in self.other_codes)

        return [alt_only and code in held for code in self.shortcut_codes]

    def modifier_down(self):
        with self.lock:
            held = self.held()

        return any(code in held for code in self.alt_codes)

    def ping(self):
        if self.sounds:
            self.sounds.ping()

    def say(self, words):
        if self.sounds:
            self.sounds.say(words)

    def show_number(self, number):
        if self.shown:
            self.shown(number)


def click_wave(path, rate=22050):
    """A short, soft click: a tone that dies away in a few hundredths of a second."""
    frames = bytearray()

    for index in range(int(rate * 0.06)):
        level = int(9000 * (1 - index / (rate * 0.06)) ** 3 * (1 if (index * 1300 // rate) % 2 == 0 else -1))

        frames += struct.pack("<h", level)

    os.makedirs(os.path.dirname(path), exist_ok=True)

    with wave.open(path, "wb") as sound:
        sound.setnchannels(1)
        sound.setsampwidth(2)
        sound.setframerate(rate)
        sound.writeframes(bytes(frames))


class Sounds:
    """The click and the spoken count, through the programs a desktop has, and nothing when it has none."""

    def __init__(self, folder=None):
        folder = folder or os.path.join(os.environ.get("XDG_CACHE_HOME") or os.path.expanduser("~/.cache"), "auto-gplx")
        self.click_path = os.path.join(folder, "click.wav")
        self.player = next((command for command in PLAYERS if shutil.which(command[0])), None)
        self.speaker = next((command for command in SPEAKERS if shutil.which(command[0])), None)
        self.speech = None
        self.running = []

        if self.player and not os.path.exists(self.click_path):
            click_wave(self.click_path)

    def start(self, command):
        self.running = [process for process in self.running if process.poll() is None]  # the ones done are let go of

        process = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

        self.running.append(process)

        return process

    def ping(self):
        if self.player:
            self.start([*self.player, self.click_path])

    def say(self, words):
        """Says the count now, however far the last one got: the number heard is the number of presses so far."""
        if not self.speaker:
            return

        if self.speech is not None and self.speech.poll() is None:
            self.speech.terminate()

        self.speech = self.start([*self.speaker, words])
