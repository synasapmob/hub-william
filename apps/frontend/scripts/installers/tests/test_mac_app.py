"""Tests for the window of Auto GPLX (qt_app.py) on a Mac: the real window and the real engine over mac_system.py.

The window is drawn off screen, and the calls of macOS (keys, clicks, keys held, the permission, the camera) are replaced by stand-ins that write
down what they were asked, so nothing is pressed or clicked and no sound is made. They need a Mac with PyObjC and PySide6, and are skipped anywhere
else (Ubuntu runs the same window in test_qt_app.py).
"""

from pathlib import Path
import contextlib
import io
import json
import os
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock

SOURCE = Path(__file__).resolve().parents[3] / "public" / "auto-gplx"

sys.path.insert(0, str(SOURCE))

try:
    if sys.platform != "darwin":
        raise ImportError("not a Mac")

    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")  # only here: other systems' tests in the same run need their own screen

    from PySide6.QtWidgets import QApplication

    import app_state
    import mac_system
    import qt_app
    from key_sequence import KEY_CODES, SHORTCUTS

    AVAILABLE = True
except ImportError:
    AVAILABLE = False


class FakeSounds:
    def __init__(self):
        self.heard = []

    def ping(self):
        self.heard.append("click")

    def camera(self):
        self.heard.append("camera")

    def say(self, words):
        self.heard.append(("say", words))

    def stop(self):
        self.heard.append("stop")


@unittest.skipUnless(AVAILABLE, "needs a Mac with PyObjC and PySide6")
class MacWindowTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.folder = tempfile.mkdtemp()

    def setUp(self):
        self.state_file = os.path.join(self.folder, "state-%s.json" % self._testMethodName)
        os.environ["AUTO_GPLX_STATE"] = self.state_file

        self.allowed = True  # what macOS says of Accessibility; a test turns it off
        self.asked = []  # the times the window asked with a prompt
        self.pressed = []
        self.clicked = []
        self.pointer = {"x": 0.0, "y": 0.0, "down": False}
        self.camera = {"on": False}
        self.hidden = []
        self.awake = []
        self.windows = []

        def trusted(prompt=False):
            if prompt:
                self.asked.append(True)

            return self.allowed

        patches = [
            mock.patch.object(mac_system, "AXIsProcessTrusted", side_effect=lambda: self.allowed),
            mock.patch.object(mac_system, "AXIsProcessTrustedWithOptions", side_effect=lambda _options: (self.asked.append(True), self.allowed)[1]),
            mock.patch.object(mac_system, "press_key", side_effect=lambda code, gap=0: self.pressed.append(code)),
            mock.patch.object(mac_system, "force_click", side_effect=lambda x, y, count=1, gap=0.02, flags=None: self.clicked.append((x, y, count, flags))),
            mock.patch.object(mac_system, "escape_pressed", side_effect=lambda: False),
            mock.patch.object(mac_system, "cursor_position", side_effect=lambda: (self.pointer["x"], self.pointer["y"])),
            mock.patch.object(mac_system, "left_button_down", side_effect=lambda: self.pointer["down"]),
            mock.patch.object(mac_system, "shortcuts_down", side_effect=lambda: [False] * len(SHORTCUTS)),
            mock.patch.object(mac_system, "option_down", side_effect=lambda: False),
            mock.patch.object(mac_system, "camera_in_use", side_effect=lambda: self.camera["on"]),
            mock.patch.object(mac_system.MacSystem, "hide_app", side_effect=lambda: self.hidden.append("hide")),
            mock.patch.object(mac_system.MacSystem, "show_app", side_effect=lambda: self.hidden.append("show")),
            mock.patch.object(mac_system.MacSystem, "keep_awake", side_effect=lambda reason: self.awake.append(("keep", reason))),
            mock.patch.object(mac_system.MacSystem, "let_sleep", side_effect=lambda: self.awake.append("let")),
        ]

        for patch in patches:
            patch.start()
            self.addCleanup(patch.stop)

        self.sounds = FakeSounds()
        self.window = self.make_window()

    def tearDown(self):
        for window in self.windows:
            if window.cancel is not None:
                window.cancel.set()

            window.camera_timer.stop()
            window.permission_timer.stop()
            window.hide()

        self.pump(0.2)

    def make_window(self):
        window = qt_app.Window(self.sounds)

        window.move(50, 50)
        window.show()
        self.windows.append(window)
        self.pump(0.1)

        return window

    def pump(self, seconds):
        end = time.monotonic() + seconds

        while time.monotonic() < end:
            self.app.processEvents()
            time.sleep(0.01)

    def wait_for(self, condition, seconds=6):
        end = time.monotonic() + seconds

        while time.monotonic() < end:
            self.pump(0.02)

            if condition():
                return True

        return False

    # ----- the system

    def test_a_mac_is_a_mac_and_its_shortcuts_are_option_not_alt(self):
        self.assertEqual(qt_app.input_mode(), "mac")
        self.assertEqual(self.window.mode, "mac")
        self.assertEqual(qt_app.SHORTCUT_NAMES, ["Opt+/", "Opt+.", "Opt+,"])
        self.assertEqual([self.window.step_rows[0].entry.itemText(index) for index in range(4)], ["none", "Opt+/", "Opt+.", "Opt+,"])
        self.assertIsInstance(self.window.system, mac_system.MacSystem)
        self.assertIsNone(qt_app.session_notice("mac"))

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
        self.assertFalse(window.keys_button.isEnabled())
        self.assertIn("Accessibility", window.keys_button.toolTip())

    def test_the_moment_it_is_allowed_the_notice_goes_and_the_buttons_come(self):
        self.allowed = False

        window = self.make_window()
        window.position = (5, 6)

        self.assertTrue(window.permission_timer.isActive())

        self.allowed = True

        self.assertTrue(self.wait_for(lambda: not window.note.isVisible(), 3))  # the timer of the window sees it
        self.assertIsNone(window.problem)
        self.assertTrue(window.start_button.isEnabled())
        self.assertTrue(window.keys_button.isEnabled())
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

        window.keys_button.click()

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

        window.begin_capture(1)
        window.poll_capture()
        self.pointer.update(x=11.0, y=22.0, down=True)
        window.poll_capture()

        self.assertEqual(window.shortcut_positions, [None, (11, 22), None])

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

        window.set_rows([("a", None, "00:00"), ("b", None, "00:00")])
        window.press_delays_field.setText("0.2")
        window.then_delays_field.setText("0.3")
        window.keys_button.click()

        self.assertEqual(self.hidden, ["hide"])  # the keys go to the app behind, not to this one
        self.assertIn(("keep", "Pressing keys"), self.awake)
        self.assertTrue(self.wait_for(lambda: KEY_CODES["a"] in self.pressed, 8))
        self.assertNotIn(KEY_CODES["b"], self.pressed)  # the first step, the one on top, and 00:00 keeps it there

        window.keys_button.click()  # Cancel

        self.assertIsNone(window.cancel)
        self.assertEqual(self.hidden, ["hide", "show"])
        self.assertEqual(self.awake[-1], "let")

    def test_the_keys_start_at_the_step_on_top_whatever_the_order(self):
        window = self.window

        window.set_rows([("b", None, "00:00"), ("a", None, "00:00")])
        window.press_delays_field.setText("0.2")
        window.then_delays_field.setText("0.3")
        window.keys_button.click()

        self.assertTrue(self.wait_for(lambda: bool(self.pressed), 8))
        self.assertEqual(self.pressed[0], KEY_CODES["b"])

        window.keys_button.click()

    def test_a_shortcut_click_has_no_modifier(self):
        window = self.window

        window.set_rows([("a", 1, "00:00")])  # Opt+. at the start of the step: it clicks the spot of Opt+.
        window.shortcut_positions[1] = (640, 360)
        window.press_delays_field.setText("0.2")
        window.keys_button.click()

        self.assertTrue(self.wait_for(lambda: bool(self.clicked), 8))
        self.assertEqual(self.clicked[0], (640, 360, 1, 0))

        window.keys_button.click()

    # ----- the camera

    def test_both_tabs_show_the_camera_and_it_is_one_setting(self):
        window = self.window

        self.assertTrue(window.camera_check.isChecked())  # on, as in the first run of the old app
        self.assertTrue(window.keys_camera_check.isChecked())

        window.camera_check.setChecked(False)

        self.assertFalse(window.keys_camera_check.isChecked())
        self.assertFalse(window.camera_kept)

        window.keys_camera_check.setChecked(True)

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
        window.set_rows([("a", 1, "01:30"), ("space", None, "00:00")])
        window.position = (5, 6)
        window.save_state()

        with open(self.state_file) as file:
            self.assertFalse(json.load(file)["camera"])

        again = self.make_window()

        self.assertFalse(again.camera_check.isChecked())
        self.assertFalse(again.keys_camera_check.isChecked())
        self.assertEqual([step_row.values() for step_row in again.step_rows], [("a", 1, "01:30"), ("space", None, "00:00")])
        self.assertEqual(again.position, (5, 6))

    def test_the_state_file_of_the_old_mac_app_is_read_and_what_it_had_for_ocr_is_let_be(self):
        old = {
            "version": app_state.VERSION,
            "tab": 1,
            "camera": False,
            "click": {"mode": 0, "time": "00:07", "type": 1, "first_clicks": "2", "position": [640, 360], "sound": True},
            "keys": {
                "steps": [{"key": "1", "entry": 2, "time": "03:00"}, {"key": "2", "entry": None, "time": "04:00"}],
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
        self.assertEqual([step_row.values() for step_row in window.step_rows], [("1", 2, "03:00"), ("2", None, "04:00")])
        self.assertEqual(window.shortcut_positions[0], (10, 20))
        self.assertTrue(window.count_check.isChecked())

        window.press_delays_field.setText("0.4")  # a change, so that it is written (it is written over only when something changed)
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
