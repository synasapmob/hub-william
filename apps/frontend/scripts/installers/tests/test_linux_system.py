"""Tests for the X11 side of the keys engine (linux_system.py), against a real X server and a real window.

They need Xvfb, tkinter and python-xlib, and are skipped where one of them is missing (the macOS machine, CI).
Run them where there are all three, for example in Ubuntu: apt install xvfb python3-tk, pip install python-xlib.
"""

from pathlib import Path
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest

SOURCE = Path(__file__).resolve().parents[3] / "public" / "auto-gplx"

sys.path.insert(0, str(SOURCE))

try:
    import tkinter  # noqa: F401
    from Xlib import X, display
    from Xlib.ext import xtest

    import engine
    import key_sequence as keys
    import linux_system

    AVAILABLE = shutil.which("Xvfb") is not None
except ImportError:
    AVAILABLE = False

WINDOW = r'''
import json, os, sys, tkinter as tk
log = []
root = tk.Tk()
root.geometry("500x260+100+80")
root.title("Auto GPLX test")
tk.Frame(root, width=500, height=260).pack()
root.bind("<Button-1>", lambda e: log.append(["click", e.x_root, e.y_root]))
root.bind("<Key>", lambda e: log.append(["key", e.keysym, bool(e.state & 0x8), bool(e.state & 0x1)]))  # Alt (Mod1), Shift
def dump():  # written aside and renamed, so a reader never sees half of it
    open(sys.argv[1] + ".part", "w").write(json.dumps(log))
    os.replace(sys.argv[1] + ".part", sys.argv[1])
    root.after(50, dump)
dump()
root.mainloop()
'''


@unittest.skipUnless(AVAILABLE, "needs Xvfb, tkinter and python-xlib")
class X11Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = tempfile.mkdtemp()
        cls.name = ":%d" % (90 + os.getpid() % 9)
        cls.xvfb = subprocess.Popen(["Xvfb", cls.name, "-screen", "0", "1024x768x24"], stderr=subprocess.DEVNULL)

        socket = "/tmp/.X11-unix/X%s" % cls.name[1:]

        for _ in range(100):
            if os.path.exists(socket):
                break

            time.sleep(0.05)

        os.environ["DISPLAY"] = cls.name
        cls.log_path = os.path.join(cls.folder, "events.json")
        cls.window = subprocess.Popen([sys.executable, "-c", WINDOW, cls.log_path])
        cls.hand = display.Display(cls.name)  # a second connection, for the "person" at the keyboard

        time.sleep(1.5)

    @classmethod
    def tearDownClass(cls):
        cls.window.terminate()
        cls.xvfb.terminate()
        cls.window.wait()
        cls.xvfb.wait()
        shutil.rmtree(cls.folder, ignore_errors=True)

    def setUp(self):
        self.system = linux_system.X11System()
        self.system.click(300, 200)  # the pointer is over the window, which is where the keys go
        time.sleep(0.3)
        self.start = len(self.events())

    def tearDown(self):
        for name in ("Alt_L", "Shift_L", "slash", "period", "comma", "Escape"):
            self.press_by_hand(name, False)

    def events(self):
        time.sleep(0.25)

        with open(self.log_path) as file:
            return json.load(file)

    def new(self, kind):
        return [event[1:] for event in self.events()[self.start :] if event[0] == kind]

    def press_by_hand(self, name, down):
        code = self.hand.keysym_to_keycode(__import__("Xlib.XK").XK.string_to_keysym(name))

        xtest.fake_input(self.hand, X.KeyPress if down else X.KeyRelease, code)
        self.hand.sync()

    def test_a_click_arrives_at_the_spot(self):
        self.system.click(321, 187)

        self.assertEqual(self.new("click")[-1], [321, 187])

    def test_a_double_click_is_two_clicks_at_the_same_spot(self):
        self.system.click(250, 150, 2, 0.05)

        self.assertEqual(self.new("click"), [[250, 150], [250, 150]])

    def test_the_pointer_and_its_button_are_read(self):
        self.system.click(333, 222)

        x, y, down = self.system.pointer()

        self.assertEqual((x, y, down), (333, 222, False))

        xtest.fake_input(self.hand, X.ButtonPress, 1)
        self.hand.sync()

        self.assertTrue(self.system.pointer()[2])

        xtest.fake_input(self.hand, X.ButtonRelease, 1)
        self.hand.sync()

        self.assertFalse(self.system.pointer()[2])

    def test_escape_is_seen_while_it_is_held(self):
        self.assertFalse(self.system.escape_down())
        self.press_by_hand("Escape", True)
        self.assertTrue(self.system.escape_down())
        self.press_by_hand("Escape", False)
        self.assertFalse(self.system.escape_down())

    def test_every_key_the_app_can_press_arrives_by_its_name(self):
        names = sorted(keys.KEY_CODES)

        for name in names:
            self.system.press_key(name)

        arrived = [key for key, _alt, _shift in self.new("key")]

        self.assertEqual(arrived, [linux_system.KEYSYMS[name] for name in names])

    def test_the_names_of_the_engine_are_all_keys_this_system_knows(self):
        self.assertEqual(set(keys.KEY_NAMES.values()), set(linux_system.KEYSYMS))

    def test_a_key_pressed_while_alt_is_held_has_no_alt_and_alt_is_held_again_after(self):
        self.press_by_hand("Alt_L", True)
        self.system.press_key("1")

        arrived = [event for event in self.new("key") if event[0] == "1"]

        self.assertEqual(arrived, [["1", False, False]])  # (the Alt let go of and pressed again around it arrive too)
        self.assertTrue(self.system.modifier_down())  # still held, as the person does

        self.press_by_hand("Alt_L", False)

        self.assertFalse(self.system.modifier_down())

    def test_shortcuts_are_seen_only_with_alt_and_no_other_modifier(self):
        self.assertEqual(self.system.shortcuts_down(), [False, False, False])

        for index, name in enumerate(("slash", "period", "comma")):
            self.press_by_hand("Alt_L", True)
            self.press_by_hand(name, True)

            expected = [i == index for i in range(3)]

            self.assertEqual(self.system.shortcuts_down(), expected, name)

            self.press_by_hand(name, False)
            self.press_by_hand("Alt_L", False)

        self.press_by_hand("slash", True)  # the key alone
        self.assertEqual(self.system.shortcuts_down(), [False, False, False])
        self.press_by_hand("slash", False)

        self.press_by_hand("Alt_L", True)  # Alt and Shift together is another shortcut, not ours
        self.press_by_hand("Shift_L", True)
        self.press_by_hand("slash", True)
        self.assertEqual(self.system.shortcuts_down(), [False, False, False])

    def test_the_engine_runs_on_it_end_to_end(self):
        import random

        shown = []
        refresh = threading.Event()
        steps = [keys.Step(18 + number, None, 0) for number in range(4)]  # the keys 1 to 4
        cycle = keys.KeyCycle(steps, [0.2], keys.parse_key("arrow-right"), [0.2], 1)
        positions = [(100, 110), (200, 210), (300, 190)]
        run = engine.KeysEngine(linux_system.X11System(show_step=shown.append), cycle, positions, keys.Phases(steps),
                                keys.SpokenCount([1], random.Random(1)), refresh, lambda: False, start_delay=0.1)
        cancel = threading.Event()
        thread = threading.Thread(target=run.run, args=(cancel,))

        thread.start()
        time.sleep(0.6)  # "2" came at .3 and "Right" at .5, the next "2" is at .7: this is between them
        self.press_by_hand("Alt_L", True)  # Alt+/ by hand: its click, the next number
        self.press_by_hand("slash", True)
        time.sleep(0.2)
        self.press_by_hand("slash", False)
        self.press_by_hand("Alt_L", False)
        time.sleep(0.8)
        cancel.set()
        thread.join(3)

        arrived = self.new("key")
        by_hand = {"Alt_L", "slash"}
        pressed = [key for key, _alt, _shift in arrived if key not in by_hand]  # what the engine pressed

        self.assertEqual(shown, [2])  # the third step, as an index
        self.assertEqual([click for click in self.new("click") if click == [100, 110]], [[100, 110]])
        self.assertEqual(pressed[:3], ["2", "Right", "3"])  # the round began again with the number key, now 3
        self.assertFalse(any(alt for key, alt, _shift in arrived if key not in by_hand))  # none of them arrived with Alt


@unittest.skipUnless(AVAILABLE, "needs python-xlib to import the module")
class SessionTest(unittest.TestCase):
    def test_an_xorg_session_sends_through_the_x_server_with_nothing_to_warn_about(self):
        environment = {"DISPLAY": ":0", "XDG_SESSION_TYPE": "x11"}

        self.assertEqual(linux_system.input_mode(environment), "x11")
        self.assertIsNone(linux_system.session_warning(environment))
        self.assertIsNone(linux_system.session_warning({"DISPLAY": ":0"}))  # a session that does not say what it is

    def test_a_wayland_session_uses_the_virtual_devices_by_either_variable(self):
        for environment in ({"DISPLAY": ":0", "XDG_SESSION_TYPE": "wayland"}, {"XDG_SESSION_TYPE": "Wayland"}, {"WAYLAND_DISPLAY": "wayland-0"}):
            self.assertEqual(linux_system.input_mode(environment), "uinput", environment)
            self.assertIsNone(linux_system.session_warning(environment), environment)  # it needs no X server

    def test_the_mode_can_be_forced_whatever_the_session(self):
        self.assertEqual(linux_system.input_mode({"XDG_SESSION_TYPE": "wayland", "AUTO_GPLX_INPUT": "x11"}), "x11")
        self.assertEqual(linux_system.input_mode({"DISPLAY": ":0", "AUTO_GPLX_INPUT": "UINPUT"}), "uinput")
        self.assertEqual(linux_system.input_mode({"DISPLAY": ":0", "AUTO_GPLX_INPUT": "nonsense"}), "x11")

    def test_x_forced_on_a_wayland_session_is_told_so(self):
        environment = {"DISPLAY": ":0", "XDG_SESSION_TYPE": "wayland", "AUTO_GPLX_INPUT": "x11"}

        self.assertEqual(linux_system.session_warning(environment), linux_system.WAYLAND_TEXT)

    def test_with_no_display_the_x_server_has_nothing_to_talk_to(self):
        self.assertEqual(linux_system.session_warning({}), linux_system.NO_DISPLAY_TEXT)
        self.assertIsNone(linux_system.session_warning({"XDG_SESSION_TYPE": "wayland"}))


@unittest.skipUnless(AVAILABLE, "needs python-xlib to import the module")
class ModifierCodesTest(unittest.TestCase):
    """The keymaps of different Ubuntu versions, as plain dictionaries: no X server is needed."""

    KEYMAPS = {
        "26.04: Meta on a key of its own": {"Alt_L": 64, "Alt_R": 108, "Shift_L": 50, "Control_L": 37, "Super_L": 133, "Meta_L": 205},
        "22.04: Meta on the keys of Alt": {"Alt_L": 64, "Alt_R": 108, "Shift_L": 50, "Control_L": 37, "Super_L": 133, "Meta_L": 64, "Meta_R": 108},
        "AltGr layout: no Alt_R, ISO_Level3_Shift on its key": {"Alt_L": 64, "Shift_L": 50, "Control_L": 37, "ISO_Level3_Shift": 108},
    }

    def test_alt_is_never_another_modifier_whatever_the_keymap(self):
        for title, keymap in self.KEYMAPS.items():
            alt, others = linux_system.modifier_codes(lambda name, keymap=keymap: keymap.get(name, 0))

            self.assertTrue(alt, title)
            self.assertFalse(set(alt) & set(others), title)
            self.assertNotIn(0, alt + others, title)

    def test_the_other_modifiers_are_still_found(self):
        alt, others = linux_system.modifier_codes(lambda name: self.KEYMAPS["22.04: Meta on the keys of Alt"].get(name, 0))

        self.assertEqual(alt, [64, 108])
        self.assertEqual(sorted(others), [37, 50, 133])

    def test_with_alt_and_a_shift_held_it_is_not_alt_on_its_own(self):
        alt, others = linux_system.modifier_codes(lambda name: self.KEYMAPS["22.04: Meta on the keys of Alt"].get(name, 0))
        held = {64, 50, 61}  # Alt_L, Shift_L, slash

        self.assertTrue(any(code in held for code in alt) and any(code in held for code in others))


class SoundsTest(unittest.TestCase):
    def test_with_no_player_and_no_speaker_nothing_happens_and_nothing_fails(self):
        import unittest.mock

        if not AVAILABLE:
            self.skipTest("needs python-xlib to import the module")

        with tempfile.TemporaryDirectory() as folder, unittest.mock.patch.object(shutil, "which", return_value=None):
            sounds = linux_system.Sounds(folder)

            sounds.ping()
            sounds.say("one")

            self.assertIsNone(sounds.player)
            self.assertEqual(os.listdir(folder), [])  # there was nothing to play it with, so no file either

    def test_the_click_is_a_short_valid_wave_file(self):
        import wave

        if not AVAILABLE:
            self.skipTest("needs python-xlib to import the module")

        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "click.wav")

            linux_system.click_wave(path)

            with wave.open(path) as sound:
                self.assertEqual((sound.getnchannels(), sound.getsampwidth()), (1, 2))
                self.assertLess(sound.getnframes() / sound.getframerate(), 0.2)


if __name__ == "__main__":
    unittest.main()
