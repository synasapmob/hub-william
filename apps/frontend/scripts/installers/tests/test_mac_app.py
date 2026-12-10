"""Tests for the window of Auto GPLX (qt_app.py) on a Mac that are about the Mac: its permission, its camera, its sounds, how it steps aside and the
settings of the old Mac app. The window is drawn off screen over the system of mac_system.py with the calls of macOS recorded (see window_harness.py), so
nothing is pressed or clicked. They need a Mac with PyObjC and PySide6, and are skipped anywhere else.
"""

from pathlib import Path
import contextlib
import io
import json
import sys
import threading
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))

from window_harness import AVAILABLE, MacWindowCase  # noqa: E402

if AVAILABLE:
    import app_state
    import mac_system  # noqa: F401
    import qt_app
    from key_sequence import KEY_CODES


@unittest.skipUnless(AVAILABLE, "needs a Mac with PyObjC and PySide6")
class MacWindowTest(MacWindowCase):
    # ----- the system

    def test_a_mac_is_a_mac_and_its_shortcuts_are_option_not_alt(self):
        self.assertEqual(qt_app.input_mode(), "mac")
        self.assertEqual(self.window.mode, "mac")
        self.assertEqual(qt_app.SHORTCUT_NAMES, ["Opt+/", "Opt+.", "Opt+,"])
        self.assertEqual([self.window.keyboard.step_rows[0].entry.itemText(index) for index in range(self.window.keyboard.step_rows[0].entry.count())], ["none", "Retry", "Practice"])
        self.assertIsInstance(self.window.system, mac_system.MacSystem)

    def test_the_sounds_of_a_mac_are_those_of_mac_system(self):
        self.assertIsInstance(qt_app.make_sounds("mac"), mac_system.Sounds)

    # ----- the permission

    def test_allowed_the_window_has_no_notice_and_asked_once_with_a_prompt(self):
        self.assertFalse(self.window.note.isVisible())
        self.assertIsNone(self.window.problem)
        self.assertEqual(len(self.asked), 1)  # at the start only, and macOS explains if it is not allowed

    def test_not_allowed_the_window_says_so_and_nothing_can_be_started(self):
        self.allowed = False

        window = self.make_window()
        window.position = (5, 6)
        window.refresh_start()

        self.assertTrue(window.note.isVisible())
        self.assertIn("Accessibility", window.note.text())
        self.assertFalse(window.start_button.isEnabled())
        self.assertFalse(window.keyboard.button.isEnabled())
        self.assertIn("Accessibility", window.keyboard.button.toolTip())

    def test_not_allowed_nothing_in_the_tabs_works_and_the_page_of_the_settings_is_opened_and_can_be_again(self):
        self.allowed = False

        window = self.make_window()

        self.assertFalse(window.tabs.isEnabled())
        self.assertEqual(len(self.settings_opened), 1)  # at the start, since macOS explains only once
        self.assertTrue(window.settings_button.isVisibleTo(window))

        window.settings_button.click()

        self.assertEqual(len(self.settings_opened), 2)

        self.allowed = True

        self.assertTrue(self.wait_for(lambda: window.tabs.isEnabled(), 3))
        self.assertFalse(window.settings_button.isVisibleTo(window))

    def test_allowed_the_tabs_work_and_the_settings_are_not_opened(self):
        self.assertTrue(self.window.tabs.isEnabled())
        self.assertEqual(self.settings_opened, [])
        self.assertFalse(self.window.settings_button.isVisibleTo(self.window))

    def test_the_moment_it_is_allowed_the_notice_goes_and_the_buttons_come(self):
        self.allowed = False

        window = self.make_window()
        window.position = (5, 6)

        self.assertTrue(window.permission_timer.isActive())

        self.allowed = True

        self.assertTrue(self.wait_for(lambda: not window.note.isVisible(), 3))  # the timer of the window sees it
        self.assertIsNone(window.problem)
        self.assertTrue(window.start_button.isEnabled())
        self.assertTrue(window.keyboard.button.isEnabled())
        self.assertFalse(window.permission_timer.isActive())

    def test_a_permission_turned_off_while_the_app_is_open_stops_the_start_and_says_so(self):
        window = self.window

        window.position = (5, 6)
        window.refresh_start()

        self.assertTrue(window.start_button.isEnabled())

        self.allowed = False
        self.asked.clear()

        window.start_clicked()
        self.pump(0.2)

        self.assertIsNone(window.cancel)  # nothing started
        self.assertEqual(self.asked, [True])  # and macOS was asked to explain
        self.assertEqual(self.clicked, [])
        self.assertTrue(window.note.isVisible())

        window.keyboard.button.click()

        self.assertIsNone(window.cancel)

    def test_check_tells_what_the_mac_allows_and_fails_when_it_does_not(self):
        output = io.StringIO()

        with contextlib.redirect_stdout(output):
            self.assertEqual(qt_app.run_check(), 0)

        self.assertIn("macOS", output.getvalue())
        self.assertIn("Accessibility: allowed", output.getvalue())

        self.allowed = False
        output = io.StringIO()

        with contextlib.redirect_stdout(output):
            self.assertEqual(qt_app.run_check(), 1)

        self.assertIn("NOT allowed", output.getvalue())

    # ----- saving a position

    def test_a_position_is_saved_by_clicking_the_screen(self):
        window = self.window

        window.begin_capture(None)

        self.assertTrue(window.capturing)

        self.pointer.update(x=320.0, y=240.0, down=False)
        window.poll_capture()  # the button is up: the click that pressed Save position is over
        self.pointer["down"] = True
        window.poll_capture()

        self.assertEqual(window.position, (320, 240))
        self.assertFalse(window.capturing)
        self.assertIn("320", window.save_button.text())

    def test_a_shortcut_position_is_saved_for_that_shortcut(self):
        window = self.window

        window.keyboard.pick_spot(1)  # (what Pick on screen does for the second shortcut)
        window.poll_capture()
        self.pointer.update(x=11.0, y=22.0, down=True)
        window.poll_capture()

        self.assertEqual(window.keyboard.shortcut_positions, [None, (11, 22), None])

    # ----- the clicks

    def test_the_clicks_go_to_the_spot_with_no_modifier_and_a_double_click_is_two(self):
        window = self.window

        window.position = (300, 200)
        window.click_buttons[1].setChecked(True)  # Double-Click
        window.first_clicks_field.setText("1")
        window.refresh_start()
        window.start_clicked()

        self.assertTrue(self.wait_for(lambda: len(self.clicked) >= 1))
        self.assertEqual(self.clicked[0][:3], (300, 200, 2))
        self.assertEqual(self.clicked[0][3], 0)  # carrying no modifier
        self.assertIn(("keep", "Auto clicking"), self.awake)

        window.start_clicked()  # Cancel

        self.assertIsNone(window.cancel)
        self.assertEqual(self.awake[-1], "let")

    def test_the_click_sound_follows_each_click(self):
        window = self.window

        window.position = (1, 2)
        window.click_check.setChecked(True)
        window.first_clicks_field.setText("1")
        window.refresh_start()
        window.start_clicked()

        self.assertTrue(self.wait_for(lambda: "click" in self.sounds.heard))

        window.start_clicked()

    # ----- the keys

    def test_the_keys_press_the_first_step_and_the_app_steps_aside_and_comes_back(self):
        window = self.window

        window.keyboard.set_rows([("a", None, "0"), ("b", None, "0")])
        window.keyboard.press_delays = "0.2"
        window.keyboard.then_delays = "0.3"
        window.keyboard.button.click()

        self.assertEqual(self.hidden, ["hide"])  # the keys go to the app behind, not to this one
        self.assertIn(("keep", "Pressing keys"), self.awake)
        self.assertTrue(self.wait_for(lambda: KEY_CODES["a"] in self.pressed, 8))
        self.assertNotIn(KEY_CODES["b"], self.pressed)  # the first step, the one on top, and 00:00 keeps it there

        window.keyboard.button.click()  # Cancel

        self.assertIsNone(window.cancel)
        self.assertEqual(self.hidden, ["hide", "show"])
        self.assertEqual(self.awake[-1], "let")

    def test_a_shortcut_click_has_no_modifier(self):
        window = self.window

        window.keyboard.set_rows([("a", 1, "0")])  # Opt+. at the start of the step: it clicks the spot of Opt+.
        window.keyboard.shortcut_positions[1] = (640, 360)
        window.keyboard.press_delays = "0.2"
        window.keyboard.button.click()

        self.assertTrue(self.wait_for(lambda: bool(self.clicked), 8))
        self.assertEqual(self.clicked[0], (640, 360, 1, 0))

        window.keyboard.button.click()

    # ----- the camera

    def test_both_tabs_show_the_camera_and_it_is_one_setting(self):
        window = self.window

        self.assertTrue(window.camera_check.isChecked())  # on, as in the first run of the old app
        self.assertTrue(window.keyboard.camera_check.isChecked())

        window.camera_check.setChecked(False)

        self.assertFalse(window.keyboard.camera_check.isChecked())
        self.assertFalse(window.camera_kept)

        window.keyboard.camera_check.setChecked(True)

        self.assertTrue(window.camera_check.isChecked())
        self.assertTrue(window.camera_kept)

    def test_the_camera_is_looked_at_only_while_something_runs(self):
        window = self.window

        self.assertFalse(window.camera_timer.isActive())

        window.position = (1, 2)
        window.first_clicks_field.setText("1")
        window.refresh_start()
        window.start_clicked()

        self.assertTrue(window.camera_timer.isActive())

        window.camera_check.setChecked(False)

        self.assertFalse(window.camera_timer.isActive())

        window.camera_check.setChecked(True)

        self.assertTrue(window.camera_timer.isActive())

        window.start_clicked()

        self.assertFalse(window.camera_timer.isActive())

    def test_the_camera_turning_on_makes_one_sound_and_one_already_on_makes_none(self):
        window = self.window

        self.camera["on"] = True  # on before the run: not a camera that turns on
        window.cancel = threading.Event()
        window.sync_camera_watch()
        window.poll_camera()

        self.assertNotIn("camera", self.sounds.heard)

        self.camera["on"] = False
        window.poll_camera()
        self.camera["on"] = True
        window.poll_camera()
        window.poll_camera()

        self.assertEqual(self.sounds.heard.count("camera"), 1)

        window.cancel = None
        window.sync_camera_watch()

    def test_no_sound_when_the_camera_setting_is_off(self):
        window = self.window

        window.camera_check.setChecked(False)
        window.cancel = threading.Event()
        window.sync_camera_watch()

        self.assertFalse(window.camera_timer.isActive())

        window.cancel = None

    # ----- what is kept

    def test_the_camera_setting_and_the_rest_come_back_in_the_next_window(self):
        window = self.window

        window.camera_check.setChecked(False)
        window.keyboard.set_rows([("a", 1, "130"), ("space", None, "0")])
        window.position = (5, 6)
        window.save_state()

        with open(self.state_file) as file:
            self.assertFalse(json.load(file)["camera"])

        again = self.make_window()

        self.assertFalse(again.camera_check.isChecked())
        self.assertFalse(again.keyboard.camera_check.isChecked())
        self.assertEqual([step_row.values() for step_row in again.keyboard.step_rows], [("a", 1, "130"), ("space", None, "0")])
        self.assertEqual(again.position, (5, 6))

    def test_the_state_file_of_the_old_mac_app_is_read_and_what_it_had_for_ocr_is_let_be(self):
        old = {
            "version": app_state.VERSION,
            "tab": 1,
            "camera": False,
            "click": {"mode": 0, "time": "00:07", "type": 1, "first_clicks": "2", "position": [640, 360], "sound": True},
            "keys": {
                "steps": [{"key": "1", "entry": 2, "time": "03:00"}, {"key": "2", "entry": None, "time": "04:00"}],  # (the old Mac app had a time for each step)
                "step": 1, "press_delays": "1.2, 1.5", "then_delays": "0.5", "positions": [[10, 20], None, None], "count": True,
            },
            "ocr": {"on": True, "region": [1, 2, 3, 4]},
        }

        with open(self.state_file, "w") as file:
            json.dump(old, file)

        window = self.make_window()

        self.assertEqual(window.tabs.currentIndex(), 1)
        self.assertFalse(window.camera_check.isChecked())
        self.assertEqual(window.position, (640, 360))
        self.assertEqual(window.time_field.text(), "00:07")
        self.assertEqual(window.click_group.checkedId(), 1)
        self.assertEqual([step_row.values() for step_row in window.keyboard.step_rows], [("1", 2, "0"), ("2", None, "0")])  # a time becomes no limit of presses: its keys and actions are kept
        self.assertEqual(window.keyboard.shortcut_positions[0], (10, 20))
        self.assertTrue(window.keyboard.count_check.isChecked())

        window.keyboard.count_check.setChecked(False)  # a change, so that it is written (it is written over only when something changed)
        window.save_state()  # and it writes its own, without the parts nothing reads

        with open(self.state_file) as file:
            written = json.load(file)

        self.assertNotIn("ocr", written)
        self.assertNotIn("step", written["keys"])

    # ----- the look

    def test_the_window_is_light_fusion_on_a_mac_too(self):
        app = self.app
        style, palette = app.style().objectName(), app.palette()

        self.addCleanup(app.setStyle, style)
        self.addCleanup(app.setPalette, palette)

        qt_app.apply_theme(app)

        self.assertEqual(app.style().objectName(), "fusion")
        self.assertGreater(app.palette().color(qt_app.QPalette.Window).lightness(), 220)


if __name__ == "__main__":
    unittest.main()
