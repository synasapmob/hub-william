"""Tests for the window of Auto GPLX (qt_app.py): its steps, its click spots, its layout, its grip, its look and what it keeps. They are about the window
and are the same on every system, so they run on a Mac, drawn off screen over the system of mac_system.py with the calls of macOS recorded (see
auto_gplx_window_harness.py), and are skipped where there is no Mac with PyObjC and PySide6. What belongs to the Mac itself is in auto_gplx_mac_app_test.py.
"""

from pathlib import Path
import contextlib
import io
import json
import os
import sys
import time
import threading
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))

from auto_gplx_window_harness import AVAILABLE, MacWindowCase  # noqa: E402

if AVAILABLE:
    import qt_app

SPOT = (300, 200)


@unittest.skipUnless(AVAILABLE, "needs a Mac with PyObjC and PySide6")
class WindowTest(MacWindowCase):
    module = qt_app if AVAILABLE else None

    def setUp(self):
        super().setUp()
        self.window.tabs.setCurrentIndex(0)
        self.pump(0.1)

    def type_spot(self, x, y):
        popover = self.window.pointer.spot_popover

        for edit, text in ((popover.x_field, x), (popover.y_field, y)):
            edit.setText(text)
            edit.textEdited.emit(text)  # as if typed

    def test_each_shortcut_has_a_row_of_three_boxes_what_it_does_its_keys_and_where(self):
        window = self.window

        self.assertEqual([box.text() for box in window.pointer.role_boxes], ["Done", "Retry", "Practice"])
        self.assertEqual([box.text() for box in window.pointer.shortcut_boxes], ["Opt+/", "Opt+.", "Opt+,"])
        self.assertEqual([chip.text() for chip in window.pointer.spot_chips], ["X=0, Y=0"] * 3)  # the numbers are there before a spot is set
        self.assertFalse(hasattr(window, "spot_arrows"))  # no menu box: the box of where is pressed to change it
        self.assertEqual(window.pointer.spot_chips[0].toolTip(), "Opt+/: Clicks its spot, then goes on to the next step (press to change where)")

    def test_the_three_boxes_of_a_row_are_apart_in_that_order_on_one_line(self):
        window = self.window

        window.tabs.setCurrentIndex(1)
        self.pump(0.4)

        for index in (0, 2):
            boxes = [window.pointer.role_boxes[index], window.pointer.shortcut_boxes[index], window.pointer.spot_chips[index]]
            lefts = [self.centre_of(window, box) - box.width() // 2 for box in boxes]
            rights = [left + box.width() for left, box in zip(lefts, boxes)]
            middles = [self.top_of(window, box) + box.height() // 2 for box in boxes]

            self.assertEqual(lefts, sorted(lefts))
            self.assertTrue(all(later - earlier >= 6 for earlier, later in zip(rights, lefts[1:])), (lefts, rights))  # a gap between each, not a block
            self.assertLessEqual(max(middles) - min(middles), 2)  # and level

        names = [box.width() for box in (window.pointer.role_boxes[0], window.pointer.role_boxes[1], window.pointer.role_boxes[2])]

        self.assertEqual(len(set(names)), 1)  # the columns line up from one row to the next

    def test_a_click_on_a_chip_opens_the_popover_for_that_shortcut(self):
        window = self.window

        window.pointer.spot_chips[1].click()
        self.pump(0.2)

        popover = window.pointer.spot_popover

        self.assertTrue(popover.isVisible())
        self.assertEqual((popover.title.text(), popover.about.text()), ("Opt+.", "Clicks its spot"))
        self.assertEqual((popover.x_field.text(), popover.y_field.text()), ("", ""))
        self.assertEqual(popover.users.text(), "Used by: nothing")

    def test_the_box_of_where_opens_the_popover_and_there_is_no_other_button_for_it(self):
        from PySide6.QtWidgets import QPushButton

        window = self.window

        window.tabs.setCurrentIndex(1)
        self.pump(0.3)

        window.pointer.spot_chips[2].click()
        self.pump(0.2)

        self.assertTrue(window.pointer.spot_popover.isVisible())
        self.assertEqual(window.pointer.spot_popover.title.text(), "Opt+,")

        buttons = [button for button in window.findChildren(QPushButton) if button.text() == "\u25be"]

        self.assertEqual(buttons, [])  # no arrow anywhere in the window

    def test_the_boxes_of_where_are_not_pressed_while_the_keys_run(self):
        window = self.window

        window.set_inputs_enabled(False)

        self.assertFalse(any(chip.isEnabled() for chip in window.pointer.spot_chips))

        window.set_inputs_enabled(True)

        self.assertTrue(all(chip.isEnabled() for chip in window.pointer.spot_chips))


    def test_typing_both_coordinates_sets_the_spot_and_the_chip_follows(self):
        window = self.window

        window.pointer.open_spot(1)
        self.type_spot("640", "420")

        self.assertEqual(window.pointer.shortcut_positions[1], (640, 420))
        self.assertEqual(window.pointer.spot_chips[1].text(), "X=640, Y=420")

    def test_a_coordinate_alone_or_not_a_number_leaves_the_spot_as_it_was(self):
        window = self.window

        window.pointer.shortcut_positions[1] = (5, 6)
        window.pointer.open_spot(1)
        self.type_spot("", "9")
        self.type_spot("abc", "9")
        self.type_spot("1.5", "9")

        self.assertEqual(window.pointer.shortcut_positions[1], (5, 6))

    def test_a_spot_on_another_screen_may_have_a_negative_coordinate(self):
        window = self.window

        window.pointer.open_spot(2)
        self.type_spot("-1280", "200")

        self.assertEqual(window.pointer.shortcut_positions[2], (-1280, 200))

    def test_clear_takes_the_spot_away(self):
        window = self.window

        window.pointer.shortcut_positions[1] = (5, 6)
        window.pointer.refresh_spots()
        window.pointer.open_spot(1)

        self.assertEqual((window.pointer.spot_popover.x_field.text(), window.pointer.spot_popover.y_field.text()), ("5", "6"))

        window.pointer.spot_popover.clear.click()

        self.assertIsNone(window.pointer.shortcut_positions[1])
        self.assertEqual((window.pointer.spot_popover.x_field.text(), window.pointer.spot_popover.y_field.text()), ("", ""))
        self.assertEqual(window.pointer.spot_chips[1].text(), "X=0, Y=0")  # cleared: the numbers are those of no spot

    def test_a_spot_is_not_edited_while_the_keys_run(self):
        window = self.window

        window.cancel = threading.Event()
        window.pointer.open_spot(1)

        self.assertFalse(window.pointer.spot_popover.isVisible())

        window.cancel = None

    def test_no_delays_are_shown_and_every_wait_is_one_of_1_3_1_6_or_1_9_whatever_a_file_says(self):
        from PySide6.QtWidgets import QLabel

        window = self.window

        self.assertEqual(window.pointer.press_delays, "1.3, 1.6, 1.9")
        self.assertFalse(hasattr(window.pointer, "then_delays"))  # (the right arrow waits the same as everything)
        self.assertFalse(any(hasattr(window, name) for name in ("press_delays_field", "then_delays_field", "then_key_field")))
        self.assertTrue({"Delays", "Press:", "Navigate:"}.isdisjoint({label.text() for label in window.findChildren(QLabel)}))  # no section of them

        window.pointer.set_rows([("3", None, "5")])  # a change, so that the settings are written
        window.save_state()

        with open(self.state_file) as file:
            kept = json.load(file)["pointer"]

        self.assertNotIn("press_delays", kept)
        self.assertNotIn("then_delays", kept)  # not kept either

        with open(self.state_file, "w") as file:
            json.dump({"version": 1, "pointer": {"press_delays": "0.1", "then_delays": "0.1"}}, file)

        again = self.make_window()

        self.assertEqual(again.pointer.press_delays, "1.3, 1.6, 1.9")  # and an old file does not change them


    def test_the_keys_start_with_nothing_typed_for_the_delays_since_they_are_not_a_thing_to_be_wrong(self):
        window = self.window

        window.pointer.set_rows([("1", None, "0")])
        window.pointer.button.click()
        self.pump(0.3)

        self.assertIsNotNone(window.cancel)

        window.pointer.button.click()

    def test_the_arrow_at_shortcut_when_stopped_starts_the_count_from_one_again(self):
        window = self.window

        window.pointer.step_rows[0].times.setText("2")
        window.pointer.spoken.pressed(3)
        window.pointer.spoken.pressed(3)
        window.pointer.reset_button.click()

        snapshot = window.pointer.spoken.snapshot()

        self.assertEqual((snapshot["count"], snapshot["number"]), (0, None))  # (when it is next said is picked at random)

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

        # the Click tab: the form, then Save position and Start Auto under it
        form = self.bottom_of(window, window.click_check)

        self.assertGreaterEqual(self.top_of(window, window.save_button) - form, self.module.BLOCK_GAP - 2)
        self.assertLess(self.bottom_of(window, window.save_button), self.top_of(window, window.start_button))
        self.assertLessEqual(window.height() - self.bottom_of(window, window.start_button), self.module.MARGIN_BOTTOM + self.module.MARGIN_SIDE + 8)

        window.tabs.setCurrentIndex(1)
        self.pump(0.4)

        self.assertGreaterEqual(self.top_of(window, window.pointer.button) - self.bottom_of(window, window.pointer.count_check), self.module.BLOCK_GAP - 2)
        self.assertLessEqual(window.height() - self.bottom_of(window, window.pointer.button), self.module.MARGIN_BOTTOM + self.module.MARGIN_SIDE + 8)

    def test_a_taller_window_gives_its_space_between_the_form_and_the_buttons(self):
        window = self.window

        window.tabs.setCurrentIndex(1)
        self.pump(0.4)

        header = self.top_of(window, window.title)
        steps = self.top_of(window, window.pointer.step_rows[0])
        buttons = self.top_of(window, window.pointer.button)
        height = window.height()

        window.resize(window.width(), height + 120)
        self.pump(0.4)

        self.assertEqual(self.top_of(window, window.title), header)  # the header and the form stay where they were
        self.assertEqual(self.top_of(window, window.pointer.step_rows[0]), steps)
        self.assertAlmostEqual(self.top_of(window, window.pointer.button), buttons + 120, delta=3)  # the buttons stay at the foot

    def test_the_sections_of_the_pointer_tab_are_a_section_gap_apart_and_not_one_lump(self):
        window = self.window

        window.tabs.setCurrentIndex(1)
        self.pump(0.4)

        spots_heading = [label for label in window.pointer.findChildren(self.module.QLabel) if label.text() == "Actions"][0]
        extensions = [label for label in window.tabs.widget(1).findChildren(self.module.QLabel) if label.text() == "Extensions"][0]

        self.assertGreaterEqual(self.top_of(window, spots_heading) - self.bottom_of(window, window.pointer.step_rows[-1]), self.module.SECTION_GAP)
        self.assertGreaterEqual(self.top_of(window, extensions) - self.bottom_of(window, window.pointer.spot_chips[-1]), self.module.SECTION_GAP)

    def test_each_tab_is_as_tall_as_it_wants_and_the_short_one_has_no_gap_left_at_the_foot(self):
        window = self.window

        self.pump(0.3)

        click_height = window.height()
        click_hints = (window.tabs.sizeHint().height(), window.tabs.minimumSizeHint().height())

        window.tabs.setCurrentIndex(1)
        self.pump(0.4)

        keys_height = window.height()
        keys_hints = (window.tabs.sizeHint().height(), window.tabs.minimumSizeHint().height())

        self.assertNotEqual(keys_hints[0], click_hints[0])  # what the tabs ask for is what the tab in view needs: both the size they like...
        self.assertNotEqual(keys_hints[1], click_hints[1])  # ...and the least they can have
        self.assertNotEqual(keys_height, click_height)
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
        return [step_row.option.text() for step_row in window.pointer.step_rows]

    def listed_keys(self, window):
        """The keys in the order the rows are on the screen, top to bottom."""
        return [step_row.option.text() for step_row in sorted(window.pointer.step_rows, key=lambda row: row.mapToGlobal(row.rect().topLeft()).y())]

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

    def test_count_has_the_icon_of_a_speaker_because_it_speaks(self):
        self.assertFalse(self.window.pointer.count_check.icon().isNull())
        self.assertEqual(self.window.pointer.count_check.text(), "Count")


    def test_the_sounds_of_the_pointer_tab_have_the_word_extensions_before_them_as_on_the_click_tab(self):
        from PySide6.QtWidgets import QLabel

        window = self.window

        window.tabs.setCurrentIndex(1)
        self.pump(0.4)

        word = [label for label in window.tabs.widget(1).findChildren(QLabel) if label.text() == "Extensions"]

        self.assertEqual(len(word), 1)
        self.assertEqual([label.text() for label in window.tabs.widget(0).findChildren(QLabel) if label.text() == "Extensions"], ["Extensions"])  # the Click tab has it too

        word = word[0]

        self.assertLess(self.centre_of(window, word) + word.width() // 2, self.centre_of(window, window.pointer.count_check) - window.pointer.count_check.width() // 2 + 2)  # before the sounds
        self.assertLess(abs(self.top_of(window, word) + word.height() // 2 - (self.top_of(window, window.pointer.count_check) + window.pointer.count_check.height() // 2)), 6)  # on their line
        self.assertLess(self.bottom_of(window, window.pointer.spot_chips[-1]), self.top_of(window, word))  # under the Clicks

    # ----- the buttons that start a run

    def background_of(self, window, widget):
        """The colour of the background of a button as it is drawn: a pixel at its left, in the middle, where no text is."""
        from PySide6.QtCore import QPoint

        image = window.grab().toImage()
        ratio = image.devicePixelRatio()
        point = widget.mapTo(window, QPoint(10, widget.height() // 2))

        return image.pixelColor(int(point.x() * ratio), int(point.y() * ratio)).getRgb()[:3]

    def test_start_auto_and_save_position_are_32_pixels_high_and_stay_so_while_a_run_goes_on(self):
        window = self.window

        window.tabs.setCurrentIndex(1)
        self.pump(0.4)

        self.assertEqual(self.module.BUTTON_HEIGHT, 32)
        self.assertEqual([button.height() for button in (window.start_button, window.pointer.button, window.save_button)], [32, 32, 32])

        window.pointer.button.click()  # Start Auto becomes Cancel: the same button, the same height
        self.pump(0.3)

        self.assertEqual((window.pointer.button.text(), window.pointer.button.height()), ("Cancel (ESC)", 32))

        window.pointer.button.click()
        self.pump(0.2)

        self.assertEqual(window.pointer.button.height(), 32)

    def test_both_start_buttons_say_start_auto(self):
        window = self.window

        self.assertEqual((window.start_button.text(), window.pointer.button.text()), ("Start Auto", "Start Auto"))

    def test_a_start_button_is_blue_with_white_text_and_red_while_it_cancels(self):
        window = self.window

        window.position = (5, 6)
        window.refresh_start()
        self.pump(0.2)

        self.assertIn("#007bff", window.start_button.styleSheet())
        self.assertIn("color: white", window.start_button.styleSheet())
        self.assertEqual(self.background_of(window, window.start_button), (0, 123, 255))  # #007bff, as it is drawn

        window.start_button.click()
        self.pump(0.3)

        self.assertEqual(window.start_button.text(), "Cancel (ESC)")
        self.assertIn("#dc3545", window.start_button.styleSheet())
        self.assertEqual(self.background_of(window, window.start_button), (220, 53, 69))  # #dc3545

        window.start_button.click()
        self.pump(0.2)

        self.assertEqual(self.background_of(window, window.start_button), (0, 123, 255))  # and blue again

    def test_the_start_button_of_the_pointer_tab_is_blue_and_red_in_the_same_way(self):
        window = self.window

        window.tabs.setCurrentIndex(1)
        self.pump(0.4)

        self.assertEqual(self.background_of(window, window.pointer.button), (0, 123, 255))

        window.pointer.button.click()
        self.pump(0.3)

        self.assertEqual(self.background_of(window, window.pointer.button), (220, 53, 69))

        window.pointer.button.click()
        self.pump(0.2)

        self.assertEqual(self.background_of(window, window.pointer.button), (0, 123, 255))
        self.assertIn("#007bff", window.pointer.button.styleSheet())

    def test_a_start_button_that_cannot_be_pressed_is_a_paler_blue_and_still_says_so(self):
        window = self.window

        self.assertFalse(window.start_button.isEnabled())  # no position saved yet
        self.assertEqual(window.start_button.text(), "Start Auto")

        pale = self.background_of(window, window.start_button)

        self.assertEqual(pale, (128, 189, 255))  # #80bdff: blue, but not the one of a button that works
        self.assertNotEqual(pale, (0, 123, 255))

    # ----- the step under way

    def test_what_is_kept_is_written_within_half_a_second_of_a_change_and_not_when_nothing_changed(self):
        window = self.window

        self.assertEqual(self.module.STATE_SAVE_MS, 500)

        window.tabs.setCurrentIndex(1)
        window.pointer.step_rows[0].times.setText("3")

        self.assertTrue(self.wait_for(lambda: os.path.exists(self.state_file), 2))  # by itself: nothing called save_state

        with open(self.state_file) as file:
            self.assertEqual(json.load(file)["pointer"]["steps"][0]["times"], "3")

        stamp = os.stat(self.state_file).st_mtime_ns

        self.pump(1.2)

        self.assertEqual(os.stat(self.state_file).st_mtime_ns, stamp)  # nothing changed: nothing written

    def test_the_click_sound_is_off_on_a_first_run_and_a_saved_choice_is_kept(self):
        window = self.window

        self.assertFalse(window.click_check.isChecked())
        self.assertFalse(window.click_sound_on)

        window.click_check.setChecked(True)
        window.save_state()

        again = self.make_window()

        self.assertTrue(again.click_check.isChecked())  # what was chosen comes back; only a first run is off

    def test_the_names_of_the_shortcuts_of_a_first_run_are_those_of_option_with_slash_period_and_comma(self):
        self.assertEqual(self.module.SHORTCUT_NAMES, ["Opt+/", "Opt+.", "Opt+,"])
        self.assertEqual(self.window.pointer.shortcut_names(), self.module.SHORTCUT_NAMES)

    # ----- the keys of a shortcut, changed by pressing them

    def press(self, box, key, modifiers=0, native=0, text=""):
        """A key pressed in `box` as a keyboard does it: Qt's key, the modifiers, and the code of the key on the keyboard (a Mac's)."""
        from PySide6.QtCore import QEvent, Qt
        from PySide6.QtGui import QKeyEvent
        from PySide6.QtWidgets import QApplication

        QApplication.sendEvent(box, QKeyEvent(QEvent.KeyPress, key, Qt.KeyboardModifier(modifiers), 0, native, 0, text))
        self.pump(0.05)

    def code(self, key):
        return self.module.SHORTCUT_KEY_CODES[key] if hasattr(self.module, "SHORTCUT_KEY_CODES") else __import__("key_sequence").SHORTCUT_KEY_CODES[key]

    def test_pressing_the_box_of_a_shortcut_waits_for_the_keys_and_a_second_press_gives_up(self):
        window = self.window
        box = window.pointer.shortcut_boxes[0]

        box.click()

        self.assertTrue(box.recording)
        self.assertEqual(box.text(), "Press keys...")
        self.assertNotEqual(box.styleSheet(), "")  # it looks like it is waiting

        box.click()

        self.assertFalse(box.recording)
        self.assertEqual(box.text(), "Opt+/")
        self.assertEqual(box.styleSheet(), "")

    def test_the_keys_pressed_become_the_shortcut_and_the_box_says_them(self):
        from PySide6.QtCore import Qt

        window = self.window
        box = window.pointer.shortcut_boxes[0]

        box.click()
        self.press(box, Qt.Key_K, Qt.AltModifier | Qt.ShiftModifier, self.code("k"), "k")

        self.assertEqual(window.pointer.shortcut_bindings[0], self.module.Binding(frozenset({"alt", "shift"}), "k"))
        self.assertFalse(box.recording)
        self.assertEqual(box.text(), "Opt+Shift+K")
        self.assertEqual(window.pointer.shortcut_names(), ["Opt+Shift+K", "Opt+.", "Opt+,"])
        self.assertEqual(window.pointer.shortcut_boxes[1].text(), "Opt+.")  # the others are as they were

    def test_everything_that_names_the_keys_follows_a_change_of_them(self):
        from PySide6.QtCore import Qt

        window = self.window
        box = window.pointer.shortcut_boxes[0]

        box.click()
        self.press(box, Qt.Key_J, Qt.AltModifier, self.code("j"), "j")

        self.assertEqual(window.pointer.spot_chips[0].toolTip(), "Opt+J: Clicks its spot, then goes on to the next step (press to change where)")
        self.assertIn("(Opt+J)", window.pointer.step_rows[0].times.toolTip())  # what runs when its presses are made: it is not an entry of a step

        window.pointer.open_spot(0)

        self.assertEqual(window.pointer.spot_popover.title.text(), "Opt+J")

    def test_keys_with_no_modifier_are_refused_and_the_box_goes_on_waiting(self):
        from PySide6.QtCore import Qt

        window = self.window
        box = window.pointer.shortcut_boxes[1]

        box.click()
        self.press(box, Qt.Key_K, 0, self.code("k"), "k")  # a key alone would fire as the person types anywhere

        self.assertTrue(box.recording)
        self.assertEqual(window.pointer.shortcut_bindings[1], self.module.DEFAULT_BINDINGS[1])
        self.assertEqual(box.text(), "Press keys...")

    def test_keys_that_are_a_shortcut_already_are_refused_and_the_old_ones_stay(self):
        from PySide6.QtCore import Qt

        window = self.window
        box = window.pointer.shortcut_boxes[0]

        box.click()
        self.press(box, Qt.Key_Period, Qt.AltModifier, self.code("."), ".")  # Opt+. is "Retry"

        self.assertTrue(box.recording)
        self.assertEqual(window.pointer.shortcut_bindings, list(self.module.DEFAULT_BINDINGS))

        self.press(box, Qt.Key_L, Qt.AltModifier, self.code("l"), "l")  # and others do

        self.assertEqual(window.pointer.shortcut_bindings[0].key, "l")

    def test_a_key_no_shortcut_may_use_is_refused(self):
        from PySide6.QtCore import Qt

        window = self.window
        box = window.pointer.shortcut_boxes[0]

        box.click()
        self.press(box, Qt.Key_Space, Qt.AltModifier, 49, " ")  # space

        self.assertTrue(box.recording)
        self.assertEqual(window.pointer.shortcut_bindings[0], self.module.DEFAULT_BINDINGS[0])

        self.press(box, Qt.Key_F1, Qt.AltModifier, 122, "")

        self.assertTrue(box.recording)

    def test_escape_gives_up_and_the_box_says_its_old_keys(self):
        from PySide6.QtCore import Qt

        window = self.window
        box = window.pointer.shortcut_boxes[2]

        box.click()
        self.press(box, Qt.Key_Escape, 0, 53)

        self.assertFalse(box.recording)
        self.assertEqual(box.text(), "Opt+,")
        self.assertEqual(window.pointer.shortcut_bindings, list(self.module.DEFAULT_BINDINGS))

    def test_a_click_elsewhere_gives_up(self):
        from PySide6.QtCore import QEvent, Qt
        from PySide6.QtGui import QFocusEvent
        from PySide6.QtWidgets import QApplication

        box = self.window.pointer.shortcut_boxes[1]

        box.click()
        QApplication.sendEvent(box, QFocusEvent(QEvent.FocusOut, Qt.MouseFocusReason))

        self.assertFalse(box.recording)
        self.assertEqual(box.text(), "Opt+.")

    def test_a_modifier_alone_is_shown_and_waited_on(self):
        from PySide6.QtCore import Qt

        box = self.window.pointer.shortcut_boxes[0]

        box.click()
        self.press(box, Qt.Key_Alt, Qt.AltModifier)

        self.assertTrue(box.recording)
        self.assertEqual(box.text(), "Opt+...")

        self.press(box, Qt.Key_Shift, Qt.AltModifier | Qt.ShiftModifier)

        self.assertEqual(box.text(), "Opt+Shift+...")

        from PySide6.QtCore import QEvent
        from PySide6.QtGui import QKeyEvent
        from PySide6.QtWidgets import QApplication

        QApplication.sendEvent(box, QKeyEvent(QEvent.KeyRelease, Qt.Key_Shift, Qt.AltModifier, 0, 0, 0, ""))  # Shift is let go

        self.assertEqual(box.text(), "Opt+...")
        self.assertTrue(box.recording)

    def test_the_new_keys_are_kept_and_are_there_in_the_next_window(self):
        from PySide6.QtCore import Qt

        window = self.window
        box = window.pointer.shortcut_boxes[1]

        box.click()
        self.press(box, Qt.Key_Q, Qt.AltModifier, self.code("q"), "q")
        window.save_state()

        with open(self.state_file) as file:
            kept = json.load(file)["pointer"]["shortcuts"]

        self.assertEqual(kept[1], {"mods": ["alt"], "key": "q"})

        again = self.make_window()

        self.assertEqual(again.pointer.shortcut_names(), ["Opt+/", "Opt+Q", "Opt+,"])
        self.assertEqual([box.text() for box in again.pointer.shortcut_boxes], ["Opt+/", "Opt+Q", "Opt+,"])

    def test_a_file_with_no_shortcuts_or_nonsense_in_their_place_has_the_three_of_a_first_run(self):
        for shortcuts in (None, "alt+/", [{"mods": [], "key": "/"}] * 3, [{"mods": ["alt"], "key": "/"}] * 3):  # none, no list, no modifier, all the same
            pointer = {"steps": [{"option": "1", "entry": None, "times": "0"}]}

            if shortcuts is not None:
                pointer["shortcuts"] = shortcuts

            with open(self.state_file, "w") as file:
                json.dump({"version": 1, "pointer": pointer}, file)

            self.assertEqual(self.make_window().pointer.shortcut_names(), ["Opt+/", "Opt+.", "Opt+,"], shortcuts)

    def test_the_boxes_of_the_keys_are_off_while_the_keys_run_and_a_waiting_one_stops_waiting(self):
        window = self.window
        box = window.pointer.shortcut_boxes[0]

        box.click()

        self.assertTrue(box.recording)

        window.set_inputs_enabled(False)

        self.assertFalse(box.recording)
        self.assertFalse(any(shortcut_box.isEnabled() for shortcut_box in window.pointer.shortcut_boxes))

        window.set_inputs_enabled(True)

        self.assertTrue(all(shortcut_box.isEnabled() for shortcut_box in window.pointer.shortcut_boxes))

    def test_the_modifiers_of_a_key_event_are_those_of_the_system(self):
        from PySide6.QtCore import Qt

        both = Qt.ControlModifier | Qt.MetaModifier | Qt.AltModifier | Qt.ShiftModifier

        with mock.patch.object(self.module, "MAC", True):
            self.assertEqual(self.module.modifiers_of(Qt.ControlModifier), frozenset({"cmd"}))  # Qt calls a Mac's Command Control...
            self.assertEqual(self.module.modifiers_of(Qt.MetaModifier), frozenset({"ctrl"}))  # ...and its Control Meta
            self.assertEqual(self.module.modifiers_of(both), frozenset({"cmd", "ctrl", "alt", "shift"}))

        with mock.patch.object(self.module, "MAC", False):
            self.assertEqual(self.module.modifiers_of(Qt.ControlModifier), frozenset({"ctrl"}))
            self.assertEqual(self.module.modifiers_of(Qt.MetaModifier), frozenset({"cmd"}))  # the Windows key

        self.assertEqual(self.module.modifiers_of(Qt.NoModifier), frozenset())

    def test_the_key_of_an_event_is_by_its_place_on_the_keyboard_on_each_system(self):
        from PySide6.QtCore import QEvent, Qt
        from PySide6.QtGui import QKeyEvent

        def event(native_scan, native_virtual):
            return QKeyEvent(QEvent.KeyPress, Qt.Key_division, Qt.AltModifier, native_scan, native_virtual, 0, "\u00f7")  # Option with "/" types a division sign

        with mock.patch.object(self.module, "MAC", True), mock.patch.object(self.module, "WINDOWS", False):
            self.assertEqual(self.module.key_of_event(event(0, 44)), "/")  # the key code of the key, not the sign it types
            self.assertIsNone(self.module.key_of_event(event(0, 49)))  # space is no shortcut key

        with mock.patch.object(self.module, "MAC", False), mock.patch.object(self.module, "WINDOWS", True):
            self.assertEqual(self.module.key_of_event(event(0x35, 0)), "/")
            self.assertEqual(self.module.key_of_event(event(0x25, 0)), "k")
            self.assertIsNone(self.module.key_of_event(event(0x39, 0)))  # space


    def test_what_is_typed_and_saved_is_there_in_the_next_window(self):
        window = self.window

        window.tabs.setCurrentIndex(1)
        window.pointer.step_rows[0].times.setText("130")
        window.pointer.shortcut_positions[0] = (11, 22)
        window.pointer.count_check.setChecked(True)
        window.mode_control.setCurrentIndex(1)  # Always; its change brings that mode's default time
        window.time_field.setText("250")
        window.position = (5, 6)
        window.click_check.setChecked(True)
        window.save_state()

        with open(self.state_file) as file:
            state = json.load(file)

        self.assertEqual(state["pointer"]["positions"][0], [11, 22])
        self.assertEqual(state["pointer"]["steps"], [{"times": "130"}])
        self.assertNotIn("step", state["pointer"])  # a run always starts at the step on top, so there is no step to keep
        self.assertNotIn("phase_timers", state["pointer"])
        self.assertNotIn("press", state["pointer"])
        self.assertNotIn("then", state["pointer"])  # the other key is the right arrow and is not kept

        again = self.make_window()

        self.assertEqual(again.tabs.currentIndex(), 1)
        self.assertEqual([step_row.values() for step_row in again.pointer.step_rows], [("1", 2, "130")])
        self.assertEqual(again.pointer.shortcut_positions[0], (11, 22))
        self.assertTrue(again.pointer.count_check.isChecked())
        self.assertEqual(again.mode_control.currentIndex(), 1)
        self.assertEqual(again.time_field.text(), "250")  # not the default of the mode
        self.assertEqual(again.position, (5, 6))
        self.assertTrue(again.click_check.isChecked())

    def test_a_state_file_with_nonsense_in_it_starts_as_a_first_run(self):
        with open(self.state_file, "w") as file:
            json.dump({"version": 1, "pointer": {"steps": [{"option": 9}], "step": 99, "positions": "no"}, "click": {"time": "x"}}, file)

        window = self.make_window()

        self.assertEqual([step_row.values() for step_row in window.pointer.step_rows], [("1", 2, "10")])
        self.assertEqual(window.time_field.text(), "00:00:10")
        self.assertEqual(window.pointer.shortcut_positions, [None, None, None])

    # ----- the runs, driven through the system of the Mac with its calls recorded

    def test_escape_leaves_the_saving_of_a_position_with_nothing_saved(self):
        window = self.window

        window.pointer.open_spot(1)
        window.pointer.spot_popover.pick.click()
        self.pump(0.2)

        self.assertTrue(window.capturing)

        self.escape["down"] = True
        self.pump(0.2)
        self.escape["down"] = False
        self.pointer.update(x=float(SPOT[0]), y=float(SPOT[1]), down=True)  # a click after it is nobody's
        self.pump(0.2)

        self.assertFalse(window.capturing)
        self.assertEqual(window.pointer.shortcut_positions, [None, None, None])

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
        self.assertEqual([click[:2] for click in self.clicked], [SPOT] * 4)

        gaps = [later - earlier for earlier, later in zip(self.click_times, self.click_times[1:])]

        self.assertAlmostEqual(gaps[0], 0.5, delta=0.2)
        self.assertAlmostEqual(gaps[1], 1.0, delta=0.2)
        self.assertAlmostEqual(gaps[2], 1.0, delta=0.2)

        window.start_button.click()
        self.pump(1.5)

        self.assertEqual(len(self.clicked), 4)  # none after Cancel
        self.assertEqual(window.start_button.text(), "Start Auto")
        self.assertTrue(window.time_field.isEnabled())

    def test_escape_stops_the_clicks_and_the_window_shows_it(self):
        window = self.window

        window.position = SPOT
        window.time_field.setText("1")
        window.refresh_start()
        window.start_button.click()
        self.pump(0.8)

        self.escape["down"] = True
        self.pump(0.5)
        self.escape["down"] = False

        self.assertIsNone(window.cancel)
        self.assertEqual(window.start_button.text(), "Start Auto")

    # ----- the systems the app runs on

    def test_a_system_the_app_does_not_run_on_is_refused_with_a_message_and_check_fails(self):
        with mock.patch.object(qt_app, "MAC", False), mock.patch.object(qt_app, "WINDOWS", False):
            with self.assertRaises(qt_app.InputUnavailable) as raised:
                qt_app.input_mode()

            self.assertIn("macOS and Windows", str(raised.exception))

            with self.assertRaises(qt_app.InputUnavailable):
                qt_app.make_system("x11", None, None)

            with self.assertRaises(qt_app.InputUnavailable):
                qt_app.make_sounds("x11")

            output = io.StringIO()

            with contextlib.redirect_stdout(output):
                self.assertEqual(qt_app.run_check(), 1)

            self.assertIn("macOS and Windows", output.getvalue())

    def test_only_a_mac_and_windows_have_a_mode(self):
        with mock.patch.object(qt_app, "MAC", False), mock.patch.object(qt_app, "WINDOWS", True):
            self.assertEqual(qt_app.input_mode(), "win32")

        with mock.patch.object(qt_app, "MAC", True), mock.patch.object(qt_app, "WINDOWS", False):
            self.assertEqual(qt_app.input_mode(), "mac")

    def test_the_window_in_the_mode_of_windows_has_no_accessibility_notice_and_no_camera_box(self):
        import windows_system

        with mock.patch.object(windows_system, "WindowsSystem", lambda sounds=None, show_step=None: mock.MagicMock()):  # the real one is Windows only
            window = qt_app.Window(None, mode="win32")

        self.windows.append(window)
        window.show()
        self.pump(0.2)

        self.assertTrue(qt_app.permitted("win32", prompt=True))  # only a Mac asks for a permission
        self.assertIsNone(window.problem)
        self.assertFalse(window.note.isVisible())
        self.assertFalse(window.camera_check.isVisible())  # the Camera is the Mac's
        self.assertFalse(window.pointer.camera_check.isVisible())

    def test_the_names_of_the_shortcuts_are_option_on_a_mac_and_alt_on_windows(self):
        self.assertEqual(qt_app.SHORTCUT_NAMES, ["Opt+/", "Opt+.", "Opt+,"])  # this is a Mac; the names are made once, from the system the module is loaded on
        self.assertEqual(["Alt+" + name[4:] for name in qt_app.SHORTCUT_NAMES], ["Alt+/", "Alt+.", "Alt+,"])


if __name__ == "__main__":
    unittest.main()
