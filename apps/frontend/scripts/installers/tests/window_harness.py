"""What the tests of the window of Auto GPLX share: the window on a Mac, drawn off screen, with the calls of macOS (keys, clicks, keys held, the
permission, the camera) replaced by stand-ins that write down what they were asked, so nothing is pressed or clicked and no sound is made.
They need a Mac with PyObjC and PySide6, and are skipped anywhere else.
"""

from pathlib import Path
import os
import sys
import tempfile
import time
import unittest
from unittest import mock

SOURCE = Path(__file__).resolve().parents[3] / "public" / "auto-gplx"

sys.path.insert(0, str(SOURCE))

try:
    if sys.platform != "darwin":
        raise ImportError("not a Mac")

    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")  # only here: another test in the same run may need a screen of its own

    from PySide6.QtWidgets import QApplication

    import mac_system
    import qt_app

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
class MacWindowCase(unittest.TestCase):
    """A window of Auto GPLX on a Mac (drawn off screen) whose calls of macOS are recorded, for a test to drive and look at."""

    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.folder = tempfile.mkdtemp()
        cls.bank_file = os.path.join(cls.folder, "questions.json")  # a bank of its own: the file of questions of this computer, when it has one, is no part of a test

        with open(cls.bank_file, "w", encoding="utf-8") as file:
            file.write('[{"q": "Which colour is the sky?", "a": 3, "o": ["Red", "Green", "Blue"]}]')

    def setUp(self):
        self.state_file = os.path.join(self.folder, "state-%s.json" % self._testMethodName)
        os.environ["AUTO_GPLX_STATE"] = self.state_file
        os.environ["AUTO_GPLX_QUESTIONS"] = self.bank_file

        self.allowed = True  # what macOS says of Accessibility; a test turns it off
        self.escape = {"down": False}  # whether Esc is held; a test presses it
        self.asked = []  # the times the window asked with a prompt
        self.settings_opened = []  # the times the page of System Settings for Accessibility was opened
        self.answers = {}  # {number of an answer: where it is on the screen}, for a test to fill
        self.texts = []  # what the window in front says, for a test to fill (the Smart Pointer tab reads the question in it)
        self.pressed = []
        self.press_times = []  # when each key of `pressed` was pressed, on the same clock as `click_times`
        self.clicked = []
        self.click_times = []  # when each click of `clicked` was made, on the clock of time.monotonic
        self.pointer = {"x": 0.0, "y": 0.0, "down": False}
        self.camera = {"on": False}
        self.hidden = []
        self.awake = []
        self.windows = []
        self.looked_at = []  # the shortcuts the engine asked about, each time it looked
        self.shortcut_down = None  # the number of a shortcut that is held by hand now, or None

        def trusted(prompt=False):
            if prompt:
                self.asked.append(True)

            return self.allowed

        patches = [
            mock.patch.object(mac_system, "AXIsProcessTrusted", side_effect=lambda: self.allowed),
            mock.patch.object(mac_system, "AXIsProcessTrustedWithOptions", side_effect=lambda _options: (self.asked.append(True), self.allowed)[1]),
            mock.patch.object(mac_system, "open_accessibility_settings", side_effect=lambda: self.settings_opened.append(True)),
            mock.patch.object(mac_system, "find_option", side_effect=lambda number: self.answers.get(number)),
            mock.patch.object(mac_system, "read_texts", side_effect=lambda: list(self.texts)),
            mock.patch.object(mac_system, "press_key", side_effect=lambda code, gap=0: (self.pressed.append(code), self.press_times.append(time.monotonic()))),
            mock.patch.object(mac_system, "force_click", side_effect=lambda x, y, count=1, gap=0.02, flags=None: (self.clicked.append((x, y, count, flags)), self.click_times.append(time.monotonic()))),
            mock.patch.object(mac_system, "escape_pressed", side_effect=lambda: self.escape["down"]),
            mock.patch.object(mac_system, "cursor_position", side_effect=lambda: (self.pointer["x"], self.pointer["y"])),
            mock.patch.object(mac_system, "left_button_down", side_effect=lambda: self.pointer["down"]),
            mock.patch.object(mac_system, "shortcuts_down", side_effect=self.look_at_shortcuts),
            mock.patch.object(mac_system, "modifier_down", side_effect=lambda: False),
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

    def look_at_shortcuts(self, bindings):
        self.looked_at.append(list(bindings))

        return [index == self.shortcut_down for index in range(len(bindings))]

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

    def centre_of(self, window, widget):
        """The middle of `widget` across the window, in pixels from the window's left edge."""
        return widget.mapTo(window, widget.rect().center()).x()

    def top_of(self, window, widget):
        return widget.mapTo(window, widget.rect().topLeft()).y()

    def bottom_of(self, window, widget):
        return widget.mapTo(window, widget.rect().bottomLeft()).y()

    def orange_pixels(self, window, widget):
        """How many pixels of `widget`, in the window as it is drawn, are orange (the colour of the key of the step under way)."""
        image = window.grab().toImage()
        ratio = image.devicePixelRatio()
        top_left = widget.mapTo(window, widget.rect().topLeft())
        count = 0

        for y in range(int(top_left.y() * ratio), int((top_left.y() + widget.height()) * ratio)):
            for x in range(int(top_left.x() * ratio), int((top_left.x() + widget.width()) * ratio)):
                colour = image.pixelColor(x, y)

                if colour.red() > 200 and 70 < colour.green() < 170 and colour.blue() < 90:
                    count += 1

        return count

    def hold_shortcut_by_hand(self, number):
        self.shortcut_down = number
        self.pump(0.15)
        self.shortcut_down = None
        self.pump(0.15)

    def ink(self, widget):
        """(silver, dark) pixels of `widget`, in the window as it is drawn: silver is grey in the middle, dark is the colour of what is typed."""
        image = self.window.grab().toImage()
        ratio = image.devicePixelRatio()
        top_left = widget.mapTo(self.window, widget.rect().topLeft())
        silver = dark = 0

        for y in range(int(top_left.y() * ratio), int((top_left.y() + widget.height()) * ratio)):
            for x in range(int(top_left.x() * ratio), int((top_left.x() + widget.width()) * ratio)):
                colour = image.pixelColor(x, y)
                red, green, blue = colour.red(), colour.green(), colour.blue()

                if abs(red - green) < 12 and abs(green - blue) < 12:
                    if 90 < red < 190:
                        silver += 1
                    elif red < 70:
                        dark += 1

        return silver, dark

    def groups(self, widget):
        """The runs of ink across `widget` (a box), as (left, right) in pixels from the left edge of the box: the glyphs of a word are one run, a space makes
        another."""
        image = self.window.grab().toImage()
        ratio = image.devicePixelRatio()
        top_left = widget.mapTo(self.window, widget.rect().topLeft())
        x_from, x_to = int((top_left.x() + 3) * ratio), int((top_left.x() + widget.width() - 3) * ratio)  # (inside the frame of the box)
        y_from, y_to = int((top_left.y() + 3) * ratio), int((top_left.y() + widget.height() - 3) * ratio)
        inked = [any(image.pixelColor(x, y).lightness() < 200 for y in range(y_from, y_to)) for x in range(x_from, x_to)] + [False]
        runs, begin = [], None

        for place, on in enumerate(inked):
            if on and begin is None:
                begin = place
            elif not on and begin is not None:
                runs.append([begin / ratio + 3, (place - 1) / ratio + 3])  # (+ 3: the crop begins inside the frame)

                begin = None

        merged = []

        for run in runs:
            if merged and run[0] - merged[-1][1] - 1 / ratio < 3:  # less than three pixels apart: one word
                merged[-1][1] = run[1]
            else:
                merged.append(run)

        return merged
