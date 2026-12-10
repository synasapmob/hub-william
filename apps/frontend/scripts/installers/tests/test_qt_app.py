"""Tests for the window of Auto GPLX (qt_app.py) in a Linux session: the real window, the real clock, a real X server.

A window of Tk records the clicks and keys that reach it. They need Xvfb, tkinter, python-xlib and PySide6, and are skipped
where one is missing (the macOS machine, CI). Run them in Ubuntu: apt install xvfb python3-tk, pip install python-xlib PySide6-Essentials.
"""

from pathlib import Path
import atexit
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock

SOURCE = Path(__file__).resolve().parents[3] / "public" / "auto-gplx"

sys.path.insert(0, str(SOURCE))
sys.path.insert(0, str(Path(__file__).resolve().parent))  # the helpers of the uinput tests

try:
    import tkinter  # noqa: F401
    from PySide6.QtWidgets import QApplication
    from Xlib import X, XK, display
    from Xlib.ext import xtest

    AVAILABLE = shutil.which("Xvfb") is not None
except ImportError:
    AVAILABLE = False

import test_uinput_system as uinput_tests  # noqa: E402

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
SERVER = {}


def x_server():
    """The name of one X server for every test of this file, kept until the process ends: a Qt application talks to only one."""
    if not SERVER:
        name = ":%d" % (80 + os.getpid() % 9)
        process = subprocess.Popen(["Xvfb", name, "-screen", "0", "1280x800x24"], stderr=subprocess.DEVNULL)

        atexit.register(process.terminate)

        for _ in range(100):
            if os.path.exists("/tmp/.X11-unix/X%s" % name[1:]):
                break

            time.sleep(0.05)

        SERVER["name"] = name

    return SERVER["name"]


@unittest.skipUnless(AVAILABLE, "needs Xvfb, tkinter, python-xlib and PySide6")
class WindowTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = tempfile.mkdtemp()
        cls.name = x_server()

        os.environ["DISPLAY"] = cls.name
        os.environ.pop("XDG_SESSION_TYPE", None)
        os.environ.pop("WAYLAND_DISPLAY", None)

        cls.log_path = os.path.join(cls.folder, "events.json")
        cls.target = subprocess.Popen([sys.executable, "-c", TARGET, cls.log_path])
        cls.hand = display.Display(cls.name)
        cls.app = QApplication.instance() or QApplication([])

        import qt_app

        cls.module = qt_app

        time.sleep(1.5)

    @classmethod
    def tearDownClass(cls):
        cls.target.terminate()
        cls.target.wait()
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

        window.open_spot(1)
        window.spot_popover.pick.click()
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

        window.open_spot(2)
        window.spot_popover.pick.click()
        self.pump(0.2)
        self.hand_click_at(*ENTRY_SPOT)
        self.pump(0.2)

        self.assertEqual(window.shortcut_positions, [None, None, ENTRY_SPOT])
        self.assertTrue(window.spot_chips[2].text().startswith("click   (200, 150)"))

    # ----- the click spots: a chip each, and the popover that opens from it

    def type_spot(self, x, y):
        popover = self.window.spot_popover

        for edit, text in ((popover.x_field, x), (popover.y_field, y)):
            edit.setText(text)
            edit.textEdited.emit(text)  # as if typed

    def test_the_chips_say_the_role_of_each_shortcut_and_that_no_spot_is_set(self):
        window = self.window

        self.assertEqual([chip.text() for chip in window.spot_chips], ["next step   not set", "click   not set", "click   not set"])
        self.assertEqual(window.spot_chips[0].toolTip(), "Alt+/: Clicks its spot, then goes on to the next step")

    def test_a_click_on_a_chip_opens_the_popover_for_that_shortcut(self):
        window = self.window

        window.spot_chips[1].click()
        self.pump(0.2)

        popover = window.spot_popover

        self.assertTrue(popover.isVisible())
        self.assertEqual((popover.title.text(), popover.about.text()), ("Alt+.", "Clicks its spot"))
        self.assertEqual((popover.x_field.text(), popover.y_field.text()), ("", ""))
        self.assertEqual(popover.users.text(), "Used by: no step")

    def test_the_arrow_has_a_box_of_its_own_beside_the_text_and_opens_the_same_popover(self):
        window = self.window

        self.assertEqual([arrow.text() for arrow in window.spot_arrows], ["\u25be"] * 3)
        self.assertTrue(all("\u25be" not in chip.text() for chip in window.spot_chips))  # the text box has no arrow in it

        window.spot_arrows[2].click()
        self.pump(0.2)

        self.assertTrue(window.spot_popover.isVisible())
        self.assertEqual(window.spot_popover.title.text(), "Alt+,")

        window.spot_popover.close()
        window.spot_chips[1].click()
        self.pump(0.2)

        self.assertEqual(window.spot_popover.title.text(), "Alt+.")  # the box of the text opens it too

    def test_the_arrow_boxes_are_not_pressed_while_the_keys_run(self):
        window = self.window

        window.set_inputs_enabled(False)

        self.assertFalse(any(arrow.isEnabled() for arrow in window.spot_arrows))

        window.set_inputs_enabled(True)

        self.assertTrue(all(arrow.isEnabled() for arrow in window.spot_arrows))

    def test_the_popover_says_who_uses_the_spot(self):
        window = self.window

        window.set_rows([("1", 1, "00:10"), ("2", 0, "00:10"), ("3", 1, "00:10")])
        window.open_spot(0)

        self.assertEqual(window.spot_popover.users.text(), "Used by: the end of every step, step 2 (on start)")

        window.open_spot(1)

        self.assertEqual(window.spot_popover.users.text(), "Used by: steps 1 and 3 (on start)")

    def test_typing_both_coordinates_sets_the_spot_and_the_chip_follows(self):
        window = self.window

        window.open_spot(1)
        self.type_spot("640", "420")

        self.assertEqual(window.shortcut_positions[1], (640, 420))
        self.assertTrue(window.spot_chips[1].text().startswith("click   (640, 420)"))

    def test_a_coordinate_alone_or_not_a_number_leaves_the_spot_as_it_was(self):
        window = self.window

        window.shortcut_positions[1] = (5, 6)
        window.open_spot(1)
        self.type_spot("", "9")
        self.type_spot("abc", "9")
        self.type_spot("1.5", "9")

        self.assertEqual(window.shortcut_positions[1], (5, 6))

    def test_a_spot_on_another_screen_may_have_a_negative_coordinate(self):
        window = self.window

        window.open_spot(2)
        self.type_spot("-1280", "200")

        self.assertEqual(window.shortcut_positions[2], (-1280, 200))

    def test_clear_takes_the_spot_away(self):
        window = self.window

        window.shortcut_positions[1] = (5, 6)
        window.refresh_spots()
        window.open_spot(1)

        self.assertEqual((window.spot_popover.x_field.text(), window.spot_popover.y_field.text()), ("5", "6"))

        window.spot_popover.clear.click()

        self.assertIsNone(window.shortcut_positions[1])
        self.assertEqual((window.spot_popover.x_field.text(), window.spot_popover.y_field.text()), ("", ""))
        self.assertTrue(window.spot_chips[1].text().startswith("click   not set"))

    def test_a_spot_is_not_edited_while_the_keys_run(self):
        window = self.window

        window.cancel = threading.Event()
        window.open_spot(1)

        self.assertFalse(window.spot_popover.isVisible())

        window.cancel = None

    def test_a_step_that_starts_with_a_shortcut_that_has_no_spot_gets_a_warning_beside_it(self):
        window = self.window

        window.set_rows([("1", 1, "00:10"), ("2", 1, "00:10"), ("3", None, "00:10")])

        self.assertEqual(window.spot_warnings[1].text(), "\u26a0 steps 1 and 2 use it")
        self.assertEqual((window.spot_warnings[0].text(), window.spot_warnings[2].text()), ("", ""))

        window.shortcut_positions[1] = (1, 2)
        window.refresh_spots()

        self.assertEqual(window.spot_warnings[1].text(), "")  # set: nothing to warn about

    def test_opt_slash_at_the_end_of_a_step_is_no_reason_for_a_warning(self):
        window = self.window

        window.set_rows([("1", None, "00:10"), ("2", None, "00:10")])

        self.assertEqual([warning.text() for warning in window.spot_warnings], ["", "", ""])

    def test_the_warning_follows_a_change_of_the_entry_of_a_row(self):
        window = self.window

        window.step_rows[0].entry.setCurrentIndex(window.step_rows[0].entry.findText("Alt+,"))

        self.assertEqual(window.spot_warnings[2].text(), "\u26a0 step 1 uses it")

    # ----- the delays

    def test_the_delays_are_two_rows_press_and_navigate_and_the_other_key_is_not_shown(self):
        window = self.window

        self.assertEqual((window.press_delays_field.text(), window.then_delays_field.text()), ("1.2, 1.5, 1.7", "0.5, 0.8, 1"))
        self.assertFalse(hasattr(window, "then_key_field"))

    def test_a_delay_that_is_not_accepted_stops_the_start_and_says_which(self):
        window = self.window

        window.then_delays_field.setText("x")

        self.assertFalse(window.keys_button.isEnabled())
        self.assertTrue(window.keys_button.toolTip().startswith("Navigate delay:"))

        window.then_delays_field.setText("0.5")
        window.press_delays_field.setText("0")

        self.assertTrue(window.keys_button.toolTip().startswith("Press delay:"))

    # ----- Wayland: a clear layer takes the click, and the window says when the keys and clicks cannot be sent

    def test_the_layer_over_the_screen_takes_the_click_as_the_spot(self):
        window = self.window

        window.mode = "uinput"  # the way of choosing a spot that Wayland needs, on this X server
        window.begin_capture(None)
        self.pump(0.3)

        self.assertEqual(len(window.overlays), 1)

        self.hand_click_at(*SPOT)
        self.pump(0.3)

        self.assertEqual(window.position, SPOT)
        self.assertEqual(window.save_button.text(), "Save position (X=300, Y=200)")
        self.assertEqual(window.overlays, [])
        self.assertFalse(window.capturing)

    def test_the_layer_is_given_up_with_escape_and_saves_nothing(self):
        window = self.window

        window.mode = "uinput"
        window.begin_capture(1)
        self.pump(0.3)
        xtest.fake_input(self.hand, X.MotionNotify, False, X.CurrentTime, X.NONE, 400, 300)  # the keys go to the window under the pointer
        self.hand.sync()
        self.pump(0.2)
        self.by_hand("Escape", True)
        self.pump(0.2)
        self.by_hand("Escape", False)
        self.pump(0.2)

        self.assertEqual(window.overlays, [])
        self.assertEqual(window.shortcut_positions, [None, None, None])
        self.assertFalse(window.capturing)

    def test_without_the_permission_the_window_says_so_and_nothing_can_be_started(self):
        refused = self.module.InputUnavailable("this user may not use /dev/uinput (to send keys and clicks); run the installer again, it gives the permission")

        with mock.patch("uinput_system.InputSystem", side_effect=refused):  # the window loads the system of its mode when it needs it
            window = self.module.Window(None, mode="uinput")

        self.windows.append(window)

        self.assertIn("run the installer again", window.problem)
        self.assertFalse(window.keys_button.isEnabled())
        self.assertFalse(window.start_button.isEnabled())
        self.assertEqual(window.keys_button.toolTip(), window.problem)

        window.position = SPOT
        window.refresh_start()

        self.assertFalse(window.start_button.isEnabled())  # a saved spot does not make it possible

    def test_the_mode_follows_the_session(self):
        self.assertEqual(self.window.mode, "x11")  # this test runs in an X session

        with mock.patch.dict(os.environ, {"XDG_SESSION_TYPE": "wayland"}):
            self.assertEqual(self.module.input_mode(), "uinput")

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

    ROWS = [("1", 2, "00:02"), ("2", 1, "00:02"), ("3", 1, "00:02"), ("4", 1, "00:02")]  # four steps, Alt+, for the first and Alt+. for the rest

    def run_keys(self, seconds, rows=None):
        window = self.window

        window.press_delays_field.setText("0.2")
        window.then_delays_field.setText("0.3")
        window.set_rows(rows or self.ROWS)

        window.shortcut_positions = [SPOT, (250, 200), ENTRY_SPOT]
        window.keys_button.click()
        self.pump(seconds)

    def test_the_keys_run_the_steps_and_the_list_moves_on_by_itself(self):
        window = self.window

        self.run_keys(4.0)  # the engine's own delay of 1 s, then "1" and "Right"; step 1 is left 2 s after the first look, and step 2 presses "2"

        keys = [key for key, _alt in self.new("key")]

        self.assertEqual(keys[:2], ["1", "Right"])
        self.assertIn(list(ENTRY_SPOT), self.new("click"))  # the entry of step 1, Alt+, : a second after it began
        self.assertIn("2", keys)  # Alt+/ went on to step 2 at about 3 s from Start
        self.assertEqual(window.keys_button.text(), "Cancel (ESC)")
        self.assertFalse(window.step_rows[0].key.isEnabled())  # the list is not edited while it runs
        self.assertFalse(window.add_button.isEnabled())

        window.keys_button.click()

        self.assertEqual(window.keys_button.text(), "Start keys")
        self.assertTrue(window.step_rows[0].key.isEnabled())
        self.assertTrue(window.add_button.isEnabled())

    def test_no_key_arrives_with_alt_and_the_shortcut_by_hand_goes_to_the_next_step(self):
        window = self.window

        self.run_keys(1.7)
        self.by_hand("Alt_L", True)
        self.by_hand("slash", True)
        self.pump(0.2)
        self.by_hand("slash", False)
        self.by_hand("Alt_L", False)
        self.pump(0.5)

        engine_keys = [(key, alt) for key, alt in self.new("key") if key not in ("Alt_L", "slash")]

        self.assertIn("2", [key for key, _alt in engine_keys])  # the round began again with the key of step 2
        self.assertIn(list(SPOT), self.new("click"))  # Alt+/ clicked the spot saved for it
        self.assertFalse(any(alt for _key, alt in engine_keys))

        window.keys_button.click()

    def test_the_keys_always_start_at_the_step_on_top(self):
        window = self.window

        self.run_keys(1.5, rows=[("b", None, "00:00"), ("1", None, "00:00")])

        self.assertEqual([key for key, _alt in self.new("key")][:2], ["b", "Right"])
        self.assertFalse(hasattr(window.step_rows[0], "number"))  # a step is not chosen: the first of the list is where it starts

        window.keys_button.click()

    def test_a_key_that_is_a_letter_is_pressed(self):
        self.run_keys(1.5, rows=[("a", None, "00:00")])

        self.assertEqual([key for key, _alt in self.new("key")][:2], ["a", "Right"])

        self.window.keys_button.click()

    def test_a_list_of_two_steps_has_only_two(self):
        window = self.window

        self.run_keys(3.4, rows=[("1", None, "00:02"), ("2", None, "00:02")])

        pressed = {key for key, _alt in self.new("key") if key in "1234"}

        self.assertEqual(pressed, {"1", "2"})  # no 3 and no 4: they are not in the list

        window.keys_button.click()

    def test_refresh_while_the_keys_run_goes_back_to_the_first_step(self):
        window = self.window

        self.run_keys(4.2, rows=self.ROWS)  # step 2 is under way by now: its key, 2, is what is pressed

        self.assertIn("2", [key for key, _alt in self.new("key")])

        before = len(self.new("key"))

        window.refresh_button.click()
        self.pump(1.5)

        after = [key for key, _alt in self.new("key")][before:]

        self.assertEqual(after[:1], ["1"])  # the round begins again with the key of the first step

        window.keys_button.click()

    def test_refresh_when_stopped_starts_the_count_from_one_again(self):
        window = self.window

        window.set_rows(self.ROWS)
        window.spoken.pressed(3)
        window.spoken.pressed(3)
        window.refresh_button.click()

        snapshot = window.spoken.snapshot()

        self.assertEqual((snapshot["count"], snapshot["number"]), (0, None))  # (when it is next said is picked at random)

    # ----- the list of steps

    def test_a_first_run_has_two_steps(self):
        window = self.window

        self.assertEqual([step_row.values() for step_row in window.step_rows], [("1", None, "00:00"), ("2", None, "00:00")])

    def test_the_rows_are_as_far_apart_as_the_click_spots(self):
        window = self.window

        self.assertEqual(window.steps_layout.spacing(), window.tabs.widget(1).layout().spacing())

    def test_add_puts_a_step_at_the_end_with_the_next_number_as_its_key(self):
        window = self.window

        window.tabs.setCurrentIndex(1)  # the list is on this tab: that is where a person adds a step
        self.pump(0.4)

        height = window.height()

        window.add_step()
        window.add_step()
        self.pump(0.4)  # the layout takes its new size when the events are handled

        self.assertEqual([step_row.key.text() for step_row in window.step_rows], ["1", "2", "3", "4"])
        self.assertGreater(window.height(), height)  # the window grows with the list

    def test_changing_tab_makes_the_window_the_size_of_the_tab(self):
        window = self.window

        window.set_rows([("1", None, "00:00")] * 8)  # a long list, saved by an earlier run, while the Click tab is the one in view
        self.pump(0.3)

        window.tabs.setCurrentIndex(1)
        self.pump(0.4)

        long_height = window.height()

        window.set_rows([("1", None, "00:00")] * 2)
        self.pump(0.4)

        self.assertLess(window.height(), long_height)  # and it goes back down with the list
        self.assertGreaterEqual(window.height(), window.sizeHint().height() - 2)

    def test_remove_takes_a_step_out_and_the_rest_are_numbered_again(self):
        window = self.window

        window.set_rows([("a", None, "00:00"), ("b", 1, "00:05"), ("c", 2, "00:09")])
        window.step_rows[1].remove.click()

        self.assertEqual([step_row.values() for step_row in window.step_rows], [("a", None, "00:00"), ("c", 2, "00:09")])

    def test_a_row_taken_out_is_hidden_at_once_and_not_left_drawn_until_it_is_deleted(self):
        window = self.window

        window.tabs.setCurrentIndex(1)  # the rows are in view only on this tab
        window.set_rows([("a", None, "00:00"), ("b", None, "00:00"), ("c", None, "00:00")])
        self.pump(0.3)

        old = list(window.step_rows)

        self.assertTrue(all(step_row.isVisible() for step_row in old))  # (so that "not visible" below means something)

        window.set_rows([("x", None, "00:00")])

        self.assertFalse(any(step_row.isVisible() for step_row in old))  # without any event handled in between

        window.set_rows([("a", None, "00:00"), ("b", None, "00:00")])
        self.pump(0.3)

        gone = window.step_rows[1]

        self.assertTrue(gone.isVisible())

        window.remove_step(gone)

        self.assertFalse(gone.isVisible())

    def test_the_last_step_cannot_be_removed(self):
        window = self.window

        window.set_rows([("a", None, "00:00"), ("b", None, "00:00")])
        window.step_rows[0].remove.click()

        self.assertEqual(len(window.step_rows), 1)
        self.assertFalse(window.step_rows[0].remove.isEnabled())

        window.remove_step(window.step_rows[0])  # not by any other way either

        self.assertEqual(len(window.step_rows), 1)

    def test_the_list_has_a_limit_and_add_says_so_by_being_off(self):
        window = self.window

        for _ in range(40):
            window.add_step()

        self.assertEqual(len(window.step_rows), self.module.MAX_STEPS)
        self.assertFalse(window.add_button.isEnabled())


    def test_a_field_that_is_not_accepted_stops_the_start_and_says_which(self):
        window = self.window

        window.step_rows[0].key.setText("zz")

        self.assertFalse(window.keys_button.isEnabled())
        self.assertTrue(window.keys_button.toolTip().startswith("Step 1 key:"))

        window.step_rows[0].key.setText("a")
        window.step_rows[1].time.setText("00:75")

        self.assertFalse(window.keys_button.isEnabled())
        self.assertTrue(window.keys_button.toolTip().startswith("Step 2 time:"))

        window.step_rows[1].time.setText("00:05")

        self.assertTrue(window.keys_button.isEnabled())

    # ----- the layout of the window: a header, a form and its buttons, spread over the height

    def centre_of(self, window, widget):
        """The middle of `widget` across the window, in pixels from the window's left edge."""
        return widget.mapTo(window, widget.rect().center()).x()

    def top_of(self, window, widget):
        return widget.mapTo(window, widget.rect().topLeft()).y()

    def bottom_of(self, window, widget):
        return widget.mapTo(window, widget.rect().bottomLeft()).y()

    def test_the_icon_is_over_the_name_and_both_are_in_the_middle_with_the_tabs_under_them(self):
        window = self.window

        self.pump(0.3)

        middle = window.width() // 2

        self.assertFalse(window.icon_label.pixmap().isNull())
        self.assertLess(self.bottom_of(window, window.icon_label), self.top_of(window, window.title))
        self.assertLess(self.bottom_of(window, window.title), self.top_of(window, window.tabs.tabBar()))
        self.assertAlmostEqual(self.centre_of(window, window.icon_label), middle, delta=3)
        self.assertAlmostEqual(self.centre_of(window, window.title), middle, delta=3)
        self.assertAlmostEqual(self.centre_of(window, window.tabs.tabBar()), middle, delta=4)

    def test_the_buttons_are_at_the_foot_of_each_tab_and_the_form_keeps_its_distance_from_them(self):
        window = self.window

        self.pump(0.3)

        # the Click tab: the form, then Save position and Start click under it
        form = self.bottom_of(window, window.click_check)

        self.assertGreaterEqual(self.top_of(window, window.save_button) - form, self.module.BLOCK_GAP - 2)
        self.assertLess(self.bottom_of(window, window.save_button), self.top_of(window, window.start_button))
        self.assertLessEqual(window.height() - self.bottom_of(window, window.start_button), self.module.MARGIN_BOTTOM + self.module.MARGIN_SIDE + 8)

        window.tabs.setCurrentIndex(1)
        self.pump(0.4)

        self.assertGreaterEqual(self.top_of(window, window.keys_button) - self.bottom_of(window, window.count_check), self.module.BLOCK_GAP - 2)
        self.assertLessEqual(window.height() - self.bottom_of(window, window.keys_button), self.module.MARGIN_BOTTOM + self.module.MARGIN_SIDE + 8)

    def test_a_taller_window_gives_its_space_between_the_form_and_the_buttons(self):
        window = self.window

        window.tabs.setCurrentIndex(1)
        self.pump(0.4)

        header = self.top_of(window, window.title)
        steps = self.top_of(window, window.step_rows[0])
        buttons = self.top_of(window, window.keys_button)
        height = window.height()

        window.resize(window.width(), height + 120)
        self.pump(0.4)

        self.assertEqual(self.top_of(window, window.title), header)  # the header and the form stay where they were
        self.assertEqual(self.top_of(window, window.step_rows[0]), steps)
        self.assertAlmostEqual(self.top_of(window, window.keys_button), buttons + 120, delta=3)  # the buttons stay at the foot

    def test_the_sections_of_the_keyboard_tab_are_a_section_gap_apart_and_not_one_lump(self):
        window = self.window

        window.tabs.setCurrentIndex(1)
        self.pump(0.4)

        spots_heading = [label for label in window.findChildren(self.module.QLabel) if label.text() == "Click spots"][0]
        delays_heading = [label for label in window.findChildren(self.module.QLabel) if label.text() == "Delays"][0]

        self.assertGreaterEqual(self.top_of(window, spots_heading) - self.bottom_of(window, window.add_button), self.module.SECTION_GAP)
        self.assertGreaterEqual(self.top_of(window, delays_heading) - self.bottom_of(window, window.spot_chips[-1]), self.module.SECTION_GAP)

    def test_each_tab_is_as_tall_as_it_wants_and_the_short_one_has_no_gap_left_at_the_foot(self):
        window = self.window

        self.pump(0.3)

        click_height = window.height()
        click_hints = (window.tabs.sizeHint().height(), window.tabs.minimumSizeHint().height())

        window.tabs.setCurrentIndex(1)
        self.pump(0.4)

        keys_height = window.height()
        keys_hints = (window.tabs.sizeHint().height(), window.tabs.minimumSizeHint().height())

        self.assertGreater(keys_hints[0], click_hints[0])  # what the tabs ask for is what the tab in view needs: both the size they like...
        self.assertGreater(keys_hints[1], click_hints[1])  # ...and the least they can have
        self.assertGreater(keys_height, click_height)
        self.assertGreaterEqual(keys_height, window.sizeHint().height() - 2)

        window.tabs.setCurrentIndex(0)
        self.pump(0.4)

        self.assertEqual(window.height(), click_height)  # and back to the height of the short one

    def opaque_share(self, pixmap):
        """How much of the width of the picture the part that is not see-through takes, and how far from the left it begins (both as shares)."""
        image = pixmap.toImage()
        columns = [x for x in range(image.width()) if any(image.pixelColor(x, y).alpha() > 200 for y in range(0, image.height(), 4))]

        return (columns[-1] - columns[0] + 1) / image.width(), columns[0] / image.width()

    def test_the_icon_is_drawn_in_every_size_it_is_asked_for(self):
        icon = self.module.app_icons()

        self.assertFalse(icon.isNull())
        self.assertGreaterEqual(len(icon.availableSizes()), 4)

        pixmap = self.module.app_icon(56)

        self.assertEqual(pixmap.deviceIndependentSize().width(), 56)
        self.assertEqual(pixmap.toImage().pixelColor(pixmap.width() // 2, 4).alpha(), 255)  # the square is there...
        self.assertEqual(pixmap.toImage().pixelColor(0, 0).alpha(), 0)  # ...and its corners are round

    def test_in_the_window_the_icon_fills_its_square_and_in_the_dock_it_is_the_size_of_the_others(self):
        full, full_start = self.opaque_share(self.module.app_icon(128))
        dock, dock_start = self.opaque_share(self.module.app_icon(128, self.module.DOCK_MARGIN))

        self.assertGreater(full, 0.99)
        self.assertAlmostEqual(dock, 0.80, delta=0.01)  # 824 of 1024 pixels, as the icons of VS Code, Discord, Slack and Chrome measure (80.2%)
        self.assertAlmostEqual(dock_start, 0.098, delta=0.01)  # with the same margin on both sides

    def test_the_icon_of_the_dock_is_the_one_with_the_margin_only_on_a_mac(self):
        for mac in (True, False):
            with mock.patch.object(self.module, "MAC", mac):
                icon = self.module.app_icons()
                share, _start = self.opaque_share(icon.pixmap(256, 256))

            self.assertAlmostEqual(share, 0.80 if mac else 1.0, delta=0.02)

    def test_the_click_box_has_the_icon_of_a_speaker_like_count_and_camera(self):
        self.assertFalse(self.window.click_check.icon().isNull())

    # ----- moving a step by its grip

    def grip_to(self, window, step_row, y, release=True):
        """Hold the grip of `step_row`, move the pointer to `y` on the screen in a few steps, and (by default) let go: with the mouse, as a person does."""
        from PySide6.QtCore import QPoint, Qt
        from PySide6.QtTest import QTest

        handle = step_row.handle
        x = handle.mapToGlobal(handle.rect().center()).x()
        start = handle.mapToGlobal(handle.rect().center()).y()

        def at(screen_y):  # in the pixels of the grip as it is now: the row moves under the pointer
            return handle.mapFromGlobal(QPoint(x, screen_y))

        QTest.mousePress(handle, Qt.LeftButton, Qt.NoModifier, handle.rect().center())
        self.pump(0.05)

        for number in range(1, 7):
            QTest.mouseMove(handle, at(start + (y - start) * number // 6))
            self.pump(0.02)

        if release:
            QTest.mouseRelease(handle, Qt.LeftButton, Qt.NoModifier, at(y))
            self.pump(0.05)

    def keys_of(self, window):
        return [step_row.key.text() for step_row in window.step_rows]

    def listed_keys(self, window):
        """The keys in the order the rows are on the screen, top to bottom."""
        return [step_row.key.text() for step_row in sorted(window.step_rows, key=lambda row: row.mapToGlobal(row.rect().topLeft()).y())]

    def test_each_row_ends_with_a_grip_and_the_x_comes_before_it(self):
        window = self.window

        window.tabs.setCurrentIndex(1)
        self.pump(0.3)

        row = window.step_rows[0]
        left = [row.mapFromGlobal(widget.mapToGlobal(widget.rect().topLeft())).x() for widget in (row.key, row.entry, row.time, row.remove, row.handle)]

        self.assertEqual(left, sorted(left))
        self.assertEqual(len(set(left)), 5)
        self.assertEqual(row.handle.text(), "\u2261")
        self.assertIn("drag", row.handle.toolTip().lower())

    def test_a_step_dragged_down_by_its_grip_goes_below_the_rows_it_passes(self):
        window = self.window

        window.tabs.setCurrentIndex(1)
        window.set_rows([("a", None, "00:00"), ("b", None, "00:00"), ("c", None, "00:00")])
        self.pump(0.4)

        last = window.step_rows[2]

        self.grip_to(window, window.step_rows[0], last.mapToGlobal(last.rect().center()).y() + 5)

        self.assertEqual(self.keys_of(window), ["b", "c", "a"])
        self.assertEqual(self.listed_keys(window), ["b", "c", "a"])  # and the screen shows it, not only the list

    def test_a_step_dragged_up_by_its_grip_goes_above_the_rows_it_passes(self):
        window = self.window

        window.tabs.setCurrentIndex(1)
        window.set_rows([("a", None, "00:00"), ("b", None, "00:00"), ("c", None, "00:00")])
        self.pump(0.4)

        first = window.step_rows[0]

        self.grip_to(window, window.step_rows[2], first.mapToGlobal(first.rect().center()).y() - 5)

        self.assertEqual(self.keys_of(window), ["c", "a", "b"])
        self.assertEqual(self.listed_keys(window), ["c", "a", "b"])

    def test_a_step_dragged_only_as_far_as_the_middle_of_the_next_one_stays_where_it_is(self):
        window = self.window

        window.tabs.setCurrentIndex(1)
        window.set_rows([("a", None, "00:00"), ("b", None, "00:00")])
        self.pump(0.4)

        second = window.step_rows[1]

        self.grip_to(window, window.step_rows[0], second.mapToGlobal(second.rect().center()).y() - 4)

        self.assertEqual(self.keys_of(window), ["a", "b"])

    def test_a_step_moved_keeps_what_was_typed_in_it(self):
        window = self.window

        window.tabs.setCurrentIndex(1)
        window.set_rows([("a", 1, "01:30"), ("space", None, "00:00"), ("2", 2, "00:07")])
        self.pump(0.4)

        last = window.step_rows[2]

        self.grip_to(window, window.step_rows[0], last.mapToGlobal(last.rect().center()).y() + 5)

        self.assertEqual([step_row.values() for step_row in window.step_rows], [("space", None, "00:00"), ("2", 2, "00:07"), ("a", 1, "01:30")])

    def test_the_keys_run_the_steps_in_the_order_they_are_listed_after_a_move(self):
        window = self.window

        window.tabs.setCurrentIndex(1)
        window.set_rows([("a", None, "00:10"), ("b", None, "00:20"), ("c", None, "00:30")])
        self.pump(0.4)

        first = window.step_rows[0]

        self.grip_to(window, window.step_rows[2], first.mapToGlobal(first.rect().center()).y() - 5)  # c to the top

        self.assertEqual([(step.code, step.seconds) for step in window.current_steps()],
                         [(self.module.parse_key("c"), 30), (self.module.parse_key("a"), 10), (self.module.parse_key("b"), 20)])

    def test_the_order_is_kept_for_the_next_window(self):
        window = self.window

        window.tabs.setCurrentIndex(1)
        window.set_rows([("a", None, "00:00"), ("b", None, "00:00"), ("c", None, "00:00")])
        self.pump(0.4)

        last = window.step_rows[2]

        self.grip_to(window, window.step_rows[0], last.mapToGlobal(last.rect().center()).y() + 5)
        window.save_state()

        self.assertEqual(self.keys_of(self.make_window()), ["b", "c", "a"])

    def test_the_warning_of_a_spot_names_the_step_by_its_place_after_a_move(self):
        window = self.window

        window.tabs.setCurrentIndex(1)
        window.set_rows([("a", 1, "00:10"), ("b", None, "00:10")])
        self.pump(0.4)

        self.assertEqual(window.spot_warnings[1].text(), "\u26a0 step 1 uses it")

        last = window.step_rows[1]

        self.grip_to(window, window.step_rows[0], last.mapToGlobal(last.rect().center()).y() + 5)

        self.assertEqual(window.spot_warnings[1].text(), "\u26a0 step 2 uses it")

    def blue_pixels(self, window, widget):
        """How many pixels of `widget`, in the window as it is drawn, are blue (the blue of the colour of a held grip: much more blue than red)."""
        image = window.grab().toImage()
        ratio = image.devicePixelRatio()
        top_left = widget.mapTo(window, widget.rect().topLeft())
        count = 0

        for y in range(int(top_left.y() * ratio), int((top_left.y() + widget.height()) * ratio)):
            for x in range(int(top_left.x() * ratio), int((top_left.x() + widget.width()) * ratio)):
                colour = image.pixelColor(x, y)

                if colour.blue() > colour.red() + 60 and colour.blue() > 180:
                    count += 1

        return count

    def test_only_the_icon_of_the_grip_takes_a_colour_while_it_is_held_and_the_row_does_not(self):
        from PySide6.QtCore import QPoint, Qt
        from PySide6.QtTest import QTest

        window = self.window

        window.tabs.setCurrentIndex(1)
        window.set_rows([("a", None, "00:00"), ("b", None, "00:00")])
        self.pump(0.4)

        row, other = window.step_rows
        x, y = row.width() - 10, row.height() // 2
        at = row.mapTo(window, QPoint(x, y))

        self.assertIsNone(row.childAt(x, y))  # a point of the row where there is no box: only its background

        def background():
            image = window.grab().toImage()

            return image.pixelColor(int(at.x() * image.devicePixelRatio()), int(at.y() * image.devicePixelRatio())).getRgb()

        plain, size = background(), row.handle.size()

        def box():
            """A pixel of the grip's own box, in a corner where no icon is: the box looks pressed (darker) when it is held down as a button."""
            image = window.grab().toImage()
            point = row.handle.mapTo(window, QPoint(5, row.handle.height() // 2))

            return image.pixelColor(int(point.x() * image.devicePixelRatio()), int(point.y() * image.devicePixelRatio())).getRgb()

        box_before = box()
        grip_before, other_before, key_before = (self.blue_pixels(window, widget) for widget in (row.handle, other.handle, row.key))

        QTest.mousePress(row.handle, Qt.LeftButton, Qt.NoModifier, row.handle.rect().center())
        self.pump(0.1)

        self.assertGreater(self.blue_pixels(window, row.handle), grip_before + 8)  # the icon of the grip has the colour...
        self.assertEqual(self.blue_pixels(window, other.handle), other_before)  # ...and no other grip
        self.assertEqual(self.blue_pixels(window, row.key), key_before)
        self.assertEqual(background(), plain)  # the row is as it was
        self.assertEqual(row.styleSheet(), "")
        self.assertEqual(row.handle.size(), size)  # and the grip has not changed its size
        self.assertEqual(box(), box_before)  # nor is its box pressed in: only the icon is coloured

        QTest.mouseRelease(row.handle, Qt.LeftButton, Qt.NoModifier, row.handle.rect().center())
        self.pump(0.1)

        self.assertEqual(self.blue_pixels(window, row.handle), grip_before)  # let go: the colour is gone

    def test_the_grip_is_off_with_one_step_and_while_the_keys_run(self):
        window = self.window

        window.set_rows([("a", None, "00:00")])

        self.assertFalse(window.step_rows[0].handle.isEnabled())

        window.set_rows([("a", None, "00:00"), ("b", None, "00:00")])

        self.assertTrue(all(step_row.handle.isEnabled() for step_row in window.step_rows))

        window.set_inputs_enabled(False)

        self.assertFalse(any(step_row.handle.isEnabled() for step_row in window.step_rows))

        window.set_inputs_enabled(True)

    def test_a_disabled_grip_moves_nothing(self):
        window = self.window

        window.tabs.setCurrentIndex(1)
        window.set_rows([("a", None, "00:00"), ("b", None, "00:00")])
        self.pump(0.4)
        window.set_inputs_enabled(False)

        last = window.step_rows[1]

        self.grip_to(window, window.step_rows[0], last.mapToGlobal(last.rect().center()).y() + 5)

        self.assertEqual(self.keys_of(window), ["a", "b"])

        window.set_inputs_enabled(True)

    def test_the_theme_is_fusion_and_light_on_every_system(self):
        app = self.app
        style, palette = app.style().objectName(), app.palette()

        self.addCleanup(app.setStyle, style)
        self.addCleanup(app.setPalette, palette)

        self.module.apply_theme(app)

        self.assertEqual(app.style().objectName(), "fusion")
        self.assertGreater(app.palette().color(self.module.QPalette.Window).lightness(), 220)
        self.assertLess(app.palette().color(self.module.QPalette.WindowText).lightness(), 70)
        self.assertGreater(app.palette().color(self.module.QPalette.Base).lightness(), app.palette().color(self.module.QPalette.Window).lightness() - 1)

    def test_the_theme_tells_qt_the_scheme_is_light_whatever_the_desktop_says(self):
        calls = []

        class Hints:
            def setColorScheme(self, scheme):
                calls.append(("scheme", scheme))

        class Application:
            def setStyle(self, name):
                calls.append(("style", name))

            def styleHints(self):
                return Hints()

            def setPalette(self, palette):
                calls.append(("palette", palette.color(self.module.QPalette.Window).lightness()))

        Application.module = self.module

        self.module.apply_theme(Application())

        self.assertEqual([call[0] for call in calls], ["style", "scheme", "palette"])  # the style first, then the scheme, then the colours over it
        self.assertEqual(calls[0][1], "Fusion")
        self.assertEqual(calls[1][1], self.module.Qt.ColorScheme.Light)
        self.assertGreater(calls[2][1], 220)

    def test_the_columns_of_the_list_have_no_titles_over_them_and_the_tooltips_say_what_each_is(self):
        from PySide6.QtWidgets import QLabel

        window = self.window
        texts = {label.text() for label in window.findChildren(QLabel)}
        row = window.step_rows[0]

        self.assertFalse({"Key", "On start", "Lasts"} & texts)
        self.assertIn("key", row.key.toolTip().lower())
        self.assertIn("fires", row.entry.toolTip())
        self.assertIn("lasts", row.time.toolTip().lower())

    def test_count_has_the_icon_of_a_speaker_because_it_speaks(self):
        self.assertFalse(self.window.count_check.icon().isNull())
        self.assertEqual(self.window.count_check.text(), "Count")

    def test_each_row_offers_none_and_the_three_entries(self):
        row = self.window.step_rows[0]

        self.assertEqual([row.entry.itemText(index) for index in range(row.entry.count())], ["none", "Alt+/", "Alt+.", "Alt+,"])

    # ----- what is kept

    def test_what_is_typed_and_saved_is_there_in_the_next_window(self):
        window = self.window

        window.tabs.setCurrentIndex(1)
        window.press_delays_field.setText("0.4, 0.6")
        window.set_rows([("a", 1, "01:30"), ("space", None, "00:00"), ("2", 2, "00:07")])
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
        self.assertEqual(state["keys"]["steps"], [{"key": "a", "entry": 1, "time": "01:30"}, {"key": "space", "entry": None, "time": "00:00"},
                                                  {"key": "2", "entry": 2, "time": "00:07"}])
        self.assertNotIn("step", state["keys"])  # a run always starts at the step on top, so there is no step to keep
        self.assertNotIn("phase_timers", state["keys"])
        self.assertNotIn("press", state["keys"])
        self.assertNotIn("then", state["keys"])  # the other key is the right arrow and is not kept

        again = self.make_window()

        self.assertEqual(again.tabs.currentIndex(), 1)
        self.assertEqual(again.press_delays_field.text(), "0.4, 0.6")
        self.assertEqual([step_row.values() for step_row in again.step_rows], [("a", 1, "01:30"), ("space", None, "00:00"), ("2", 2, "00:07")])
        self.assertEqual(again.shortcut_positions[0], (11, 22))
        self.assertTrue(again.count_check.isChecked())
        self.assertEqual(again.mode_control.currentIndex(), 1)
        self.assertEqual(again.time_field.text(), "250")  # not the default of the mode
        self.assertEqual(again.position, (5, 6))
        self.assertTrue(again.click_check.isChecked())

    def test_a_file_of_the_first_version_comes_back_as_four_steps(self):
        with open(self.state_file, "w") as file:
            json.dump({"version": 1, "keys": {"press": "3", "phase_timers": ["00:10", "00:05", "00:00", "00:20"], "press_delays": "0.4, 0.6"}}, file)

        window = self.make_window()

        self.assertEqual([step_row.values() for step_row in window.step_rows],
                         [("1", 2, "00:10"), ("2", 1, "00:05"), ("3", 1, "00:00"), ("4", 1, "00:20")])
        self.assertEqual(window.press_delays_field.text(), "0.4, 0.6")

    def test_the_other_key_of_an_old_settings_file_is_not_read_and_the_right_arrow_is_pressed(self):
        with open(self.state_file, "w") as file:
            json.dump({"version": 1, "keys": {"then": "tab", "then_delays": "0.3"}}, file)

        self.window = self.make_window()

        self.window.set_rows([("1", None, "00:00")])
        self.window.press_delays_field.setText("0.2")
        self.window.keys_button.click()
        self.pump(1.8)

        self.assertEqual([key for key, _alt in self.new("key")][:2], ["1", "Right"])  # not Tab

        self.window.keys_button.click()

    def test_a_state_file_with_nonsense_in_it_starts_as_a_first_run(self):
        with open(self.state_file, "w") as file:
            json.dump({"version": 1, "keys": {"steps": [{"key": 9}], "step": 99, "positions": "no"}, "click": {"time": "x"}}, file)

        window = self.make_window()

        self.assertEqual([step_row.values() for step_row in window.step_rows], [("1", None, "00:00"), ("2", None, "00:00")])
        self.assertEqual(window.time_field.text(), "00:00:10")
        self.assertEqual(window.shortcut_positions, [None, None, None])

@unittest.skipUnless(AVAILABLE and uinput_tests.can_use_uinput() and os.getuid() == 0, "needs a privileged container: /dev/uinput and root")
class WaylandWindowTest(unittest.TestCase):
    """The window in the Wayland mode with the real virtual devices of the kernel: what it clicks is read off the device."""

    @classmethod
    def setUpClass(cls):
        cls.folder = tempfile.mkdtemp()
        cls.name = x_server()

        os.environ["DISPLAY"] = cls.name
        cls.app = QApplication.instance() or QApplication([])

        import qt_app

        cls.module = qt_app

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.folder, ignore_errors=True)

    def test_a_click_run_clicks_the_spot_on_the_desktop_through_the_virtual_mouse(self):
        os.environ["AUTO_GPLX_STATE"] = os.path.join(self.folder, "state.json")

        window = self.module.Window(None, mode="uinput")

        try:
            self.assertIsNone(window.problem)

            uinput_tests.make_nodes(self.folder)

            reader = uinput_tests.Reader(uinput_tests.node_of(self.folder, "Auto GPLX virtual pointer"))

            try:
                window.show()
                window.save_picked(640, 400)  # the middle of the 1280 by 800 screen

                self.assertEqual(window.position, (640, 400))

                window.first_clicks_field.setText("1")
                window.time_field.setText("1")
                window.refresh_start()
                window.start_button.click()

                end = time.monotonic() + 1.0

                while time.monotonic() < end:
                    self.app.processEvents()
                    time.sleep(0.01)

                window.start_button.click()

                events = reader.events()
                x, y = [value for kind, code, value in events if kind == uinput_tests.uinput.EV_ABS][:2]

                self.assertEqual(x, uinput_tests.uinput.to_absolute(640, 0, 1280))
                self.assertEqual(y, uinput_tests.uinput.to_absolute(400, 0, 800))
                self.assertIn((uinput_tests.uinput.EV_KEY, uinput_tests.uinput.BTN_LEFT, 1), events)
                self.assertIn((uinput_tests.uinput.EV_KEY, uinput_tests.uinput.BTN_LEFT, 0), events)
            finally:
                reader.close()
        finally:
            window.close()


if __name__ == "__main__":
    unittest.main()
