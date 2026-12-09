"""Tests for the window of Auto GPLX on Linux (linux_app.py): the real window, the real clock, a real X server.

A window of Tk records the clicks and keys that reach it. They need Xvfb, tkinter, python-xlib and PySide6, and are skipped
where one is missing (the macOS machine, CI). Run them in Ubuntu: apt install xvfb python3-tk, pip install python-xlib PySide6-Essentials.
"""

from pathlib import Path
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest

SOURCE = Path(__file__).resolve().parents[3] / "public" / "auto-gplx"

sys.path.insert(0, str(SOURCE))

try:
    import tkinter  # noqa: F401
    from PySide6.QtWidgets import QApplication
    from Xlib import X, XK, display
    from Xlib.ext import xtest

    AVAILABLE = shutil.which("Xvfb") is not None
except ImportError:
    AVAILABLE = False

TARGET = r'''
import json, os, sys, tkinter as tk
log = []
root = tk.Tk()
root.geometry("500x260+100+80")
root.title("Auto GPLX target")
tk.Frame(root, width=500, height=260).pack()
root.bind("<Button-1>", lambda e: log.append(["click", e.x_root, e.y_root]))
root.bind("<Key>", lambda e: log.append(["key", e.keysym, bool(e.state & 0x8)]))
def dump():
    open(sys.argv[1] + ".part", "w").write(json.dumps(log))
    os.replace(sys.argv[1] + ".part", sys.argv[1])
    root.after(50, dump)
dump()
root.mainloop()
'''
SPOT, ENTRY_SPOT = (300, 200), (200, 150)


@unittest.skipUnless(AVAILABLE, "needs Xvfb, tkinter, python-xlib and PySide6")
class WindowTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = tempfile.mkdtemp()
        cls.name = ":%d" % (80 + os.getpid() % 9)
        cls.xvfb = subprocess.Popen(["Xvfb", cls.name, "-screen", "0", "1280x800x24"], stderr=subprocess.DEVNULL)

        for _ in range(100):
            if os.path.exists("/tmp/.X11-unix/X%s" % cls.name[1:]):
                break

            time.sleep(0.05)

        os.environ["DISPLAY"] = cls.name
        os.environ.pop("XDG_SESSION_TYPE", None)
        os.environ.pop("WAYLAND_DISPLAY", None)

        cls.log_path = os.path.join(cls.folder, "events.json")
        cls.target = subprocess.Popen([sys.executable, "-c", TARGET, cls.log_path])
        cls.hand = display.Display(cls.name)
        cls.app = QApplication.instance() or QApplication([])

        import linux_app

        cls.module = linux_app

        time.sleep(1.5)

    @classmethod
    def tearDownClass(cls):
        cls.target.terminate()
        cls.xvfb.terminate()
        cls.target.wait()
        cls.xvfb.wait()
        shutil.rmtree(cls.folder, ignore_errors=True)

    def setUp(self):
        self.state_file = os.path.join(self.folder, "state-%s.json" % self._testMethodName)
        os.environ["AUTO_GPLX_STATE"] = self.state_file
        self.windows = []
        self.window = self.make_window()
        self.start = len(self.events())

    def tearDown(self):
        for window in self.windows:
            if window.cancel is not None:
                window.cancel.set()

            window.hide()

        self.pump(0.3)

        for name in ("Escape", "Alt_L", "slash"):
            self.by_hand(name, False)

        self.hand_button(False)

    def make_window(self):
        window = self.module.Window(None)

        window.move(700, 0)  # away from the target, so the pointer is over the target when the window is not wanted
        window.show()
        self.windows.append(window)
        self.pump(0.2)

        return window

    def pump(self, seconds):
        end = time.monotonic() + seconds

        while time.monotonic() < end:
            self.app.processEvents()
            time.sleep(0.01)

    def events(self):
        with open(self.log_path) as file:
            return json.load(file)

    def new(self, kind):
        self.pump(0.2)

        return [event[1:] for event in self.events()[self.start :] if event[0] == kind]

    def by_hand(self, name, down):
        code = self.hand.keysym_to_keycode(XK.string_to_keysym(name))

        xtest.fake_input(self.hand, X.KeyPress if down else X.KeyRelease, code)
        self.hand.sync()

    def hand_button(self, down):
        xtest.fake_input(self.hand, X.ButtonPress if down else X.ButtonRelease, 1)
        self.hand.sync()

    def hand_click_at(self, x, y):
        xtest.fake_input(self.hand, X.MotionNotify, False, X.CurrentTime, X.NONE, x, y)
        self.hand.sync()
        self.hand_button(True)
        self.pump(0.1)
        self.hand_button(False)

    # ----- saving a position

    def test_a_position_is_saved_by_clicking_the_screen(self):
        window = self.window

        self.assertFalse(window.start_button.isEnabled())
        self.assertEqual(window.start_button.toolTip(), "Save position first")

        window.save_button.click()
        self.pump(0.2)

        self.assertTrue(window.capturing)

        self.hand_click_at(*SPOT)
        self.pump(0.2)

        self.assertFalse(window.capturing)
        self.assertEqual(window.position, SPOT)
        self.assertEqual(window.save_button.text(), "Save position (X=300, Y=200)")
        self.assertTrue(window.start_button.isEnabled())

    def test_escape_leaves_the_saving_of_a_position_with_nothing_saved(self):
        window = self.window

        window.shortcut_buttons[1].click()
        self.pump(0.2)
        self.by_hand("Escape", True)
        self.pump(0.2)
        self.by_hand("Escape", False)
        self.hand_click_at(*SPOT)  # a click after it is nobody's
        self.pump(0.2)

        self.assertFalse(window.capturing)
        self.assertEqual(window.shortcut_positions, [None, None, None])

    def test_a_shortcut_position_is_saved_for_that_shortcut(self):
        window = self.window

        window.shortcut_buttons[2].click()
        self.pump(0.2)
        self.hand_click_at(*ENTRY_SPOT)
        self.pump(0.2)

        self.assertEqual(window.shortcut_positions, [None, None, ENTRY_SPOT])
        self.assertEqual(window.shortcut_buttons[2].text(), "Save position (X=200, Y=150)")

    # ----- the clicks

    def test_the_first_clicks_then_the_timer_then_cancel(self):
        window = self.window

        window.position = SPOT
        window.first_clicks_field.setText("2")
        window.time_field.setText("1")
        window.refresh_start()
        window.start_button.click()
        self.pump(3.2)  # clicks at 0 and .5 (first clicks), then at 1.5 and 2.5 (the timer counts on from the last one)

        self.assertEqual(window.start_button.text(), "Cancel (ESC)")
        self.assertFalse(window.time_field.isEnabled())
        self.assertEqual(self.new("click"), [list(SPOT)] * 4)

        window.start_button.click()
        self.pump(1.5)

        self.assertEqual(len(self.new("click")), 4)  # none after Cancel
        self.assertEqual(window.start_button.text(), "Start click")
        self.assertTrue(window.time_field.isEnabled())

    def test_a_double_click_is_two_clicks(self):
        window = self.window

        window.position = SPOT
        window.click_buttons[1].setChecked(True)
        window.first_clicks_field.setText("1")
        window.refresh_start()
        window.start_button.click()
        self.pump(0.6)
        window.start_button.click()

        self.assertEqual(self.new("click"), [list(SPOT)] * 2)

    def test_escape_stops_the_clicks_and_the_window_shows_it(self):
        window = self.window

        window.position = SPOT
        window.time_field.setText("1")
        window.refresh_start()
        window.start_button.click()
        self.pump(0.8)
        self.by_hand("Escape", True)
        self.pump(0.5)
        self.by_hand("Escape", False)

        self.assertIsNone(window.cancel)
        self.assertEqual(window.start_button.text(), "Start click")

    # ----- the keys

    def run_keys(self, seconds):
        window = self.window

        window.press_delays_field.setText("0.2")
        window.then_delays_field.setText("0.3")

        for edit in window.phase_timer_fields:
            edit.setText("00:02")

        window.shortcut_positions = [SPOT, (250, 200), ENTRY_SPOT]
        window.keys_button.click()
        self.pump(seconds)

    def test_the_keys_run_the_phases_and_the_number_moves_on_by_itself(self):
        window = self.window

        self.run_keys(2.9)  # the engine's own delay of 1 s, then "1" and "Right"; number 1 is left 2 s after the first look

        keys = [key for key, _alt in self.new("key")]

        self.assertEqual(keys[:2], ["1", "Right"])
        self.assertIn(list(ENTRY_SPOT), self.new("click"))  # the entry of number 1, Alt+, : a second after it began
        self.assertEqual(window.press_key_field.text(), "2")  # Alt+/ went on to number 2 at about 3 s from Start
        self.assertEqual(window.keys_button.text(), "Cancel (ESC)")

        window.keys_button.click()

        self.assertEqual(window.keys_button.text(), "Start keys")
        self.assertTrue(window.press_key_field.isEnabled())

    def test_no_key_arrives_with_alt_and_the_shortcut_by_hand_goes_to_the_next_number(self):
        window = self.window

        self.run_keys(1.7)
        self.by_hand("Alt_L", True)
        self.by_hand("slash", True)
        self.pump(0.2)
        self.by_hand("slash", False)
        self.by_hand("Alt_L", False)
        self.pump(0.5)

        engine_keys = [(key, alt) for key, alt in self.new("key") if key not in ("Alt_L", "slash")]

        self.assertEqual(window.press_key_field.text(), "2")
        self.assertIn(list(SPOT), self.new("click"))  # Alt+/ clicked the spot saved for it
        self.assertFalse(any(alt for _key, alt in engine_keys))

        window.keys_button.click()

    def test_refresh_while_the_keys_run_goes_back_to_one(self):
        window = self.window

        window.press_key_field.setText("3")
        self.run_keys(1.5)
        window.refresh_button.click()
        self.pump(0.5)

        self.assertEqual(window.press_key_field.text(), "1")

        window.keys_button.click()

    def test_refresh_when_stopped_puts_press_back_to_one_and_the_count_from_one(self):
        window = self.window

        window.press_key_field.setText("4")
        window.spoken.pressed(4)
        window.spoken.pressed(4)
        window.refresh_button.click()

        self.assertEqual(window.press_key_field.text(), "1")
        snapshot = window.spoken.snapshot()

        self.assertEqual((snapshot["count"], snapshot["number"]), (0, None))  # (when it is next said is picked at random)

    def test_a_field_that_is_not_accepted_stops_the_start_and_says_why(self):
        window = self.window

        window.press_key_field.setText("7")

        self.assertFalse(window.keys_button.isEnabled())
        self.assertTrue(window.keys_button.toolTip().startswith("Press:"))

        window.press_key_field.setText("2")

        self.assertTrue(window.keys_button.isEnabled())

    # ----- what is kept

    def test_what_is_typed_and_saved_is_there_in_the_next_window(self):
        window = self.window

        window.tabs.setCurrentIndex(1)
        window.press_delays_field.setText("0.4, 0.6")
        window.phase_timer_fields[2].setText("01:30")
        window.shortcut_positions[0] = (11, 22)
        window.count_check.setChecked(True)
        window.mode_control.setCurrentIndex(1)  # Always; its change brings that mode's default time
        window.time_field.setText("250")
        window.position = (5, 6)
        window.click_check.setChecked(True)
        window.save_state()

        with open(self.state_file) as file:
            state = json.load(file)

        self.assertEqual(state["keys"]["press_delays"], "0.4, 0.6")
        self.assertEqual(state["keys"]["positions"][0], [11, 22])

        again = self.make_window()

        self.assertEqual(again.tabs.currentIndex(), 1)
        self.assertEqual(again.press_delays_field.text(), "0.4, 0.6")
        self.assertEqual(again.phase_timer_fields[2].text(), "01:30")
        self.assertEqual(again.shortcut_positions[0], (11, 22))
        self.assertTrue(again.count_check.isChecked())
        self.assertEqual(again.mode_control.currentIndex(), 1)
        self.assertEqual(again.time_field.text(), "250")  # not the default of the mode
        self.assertEqual(again.position, (5, 6))
        self.assertTrue(again.click_check.isChecked())

    def test_a_state_file_with_nonsense_in_it_starts_as_a_first_run(self):
        with open(self.state_file, "w") as file:
            json.dump({"version": 1, "keys": {"press": "9", "positions": "no", "phase_timers": [5]}, "click": {"time": "x"}}, file)

        window = self.make_window()

        self.assertEqual(window.press_key_field.text(), "1")
        self.assertEqual(window.time_field.text(), "00:00:10")
        self.assertEqual(window.shortcut_positions, [None, None, None])


if __name__ == "__main__":
    unittest.main()
