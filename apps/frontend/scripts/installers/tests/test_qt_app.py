"""Tests for the window of Auto GPLX (qt_app.py): its steps, its click spots, its layout, its grip, its look and what it keeps. They are about the window
and are the same on every system, so they run on a Mac, drawn off screen over the system of mac_system.py with the calls of macOS recorded (see
window_harness.py), and are skipped where there is no Mac with PyObjC and PySide6. What belongs to the Mac itself is in test_mac_app.py.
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

from window_harness import AVAILABLE, MacWindowCase  # noqa: E402

if AVAILABLE:
    import qt_app
    from key_sequence import KEY_CODES

SPOT, ENTRY_SPOT = (300, 200), (200, 150)


@unittest.skipUnless(AVAILABLE, "needs a Mac with PyObjC and PySide6")
class WindowTest(MacWindowCase):
    module = qt_app if AVAILABLE else None

    def type_spot(self, x, y):
        popover = self.window.keyboard.spot_popover

        for edit, text in ((popover.x_field, x), (popover.y_field, y)):
            edit.setText(text)
            edit.textEdited.emit(text)  # as if typed

    def test_each_shortcut_has_a_row_of_three_boxes_what_it_does_its_keys_and_where(self):
        window = self.window

        self.assertEqual([box.text() for box in window.keyboard.role_boxes], ["Done", "Retry", "Practice"])
        self.assertEqual([box.text() for box in window.keyboard.shortcut_boxes], ["Opt+/", "Opt+.", "Opt+,"])
        self.assertEqual([chip.text() for chip in window.keyboard.spot_chips], ["X=0, Y=0"] * 3)  # the numbers are there before a spot is set
        self.assertFalse(hasattr(window, "spot_arrows"))  # no menu box: the box of where is pressed to change it
        self.assertEqual(window.keyboard.spot_chips[0].toolTip(), "Opt+/: Clicks its spot, then goes on to the next step (press to change where)")

    def test_the_three_boxes_of_a_row_are_apart_in_that_order_on_one_line(self):
        window = self.window

        window.tabs.setCurrentIndex(1)
        self.pump(0.4)

        for index in range(3):
            boxes = [window.keyboard.role_boxes[index], window.keyboard.shortcut_boxes[index], window.keyboard.spot_chips[index]]
            lefts = [self.centre_of(window, box) - box.width() // 2 for box in boxes]
            rights = [left + box.width() for left, box in zip(lefts, boxes)]
            middles = [self.top_of(window, box) + box.height() // 2 for box in boxes]

            self.assertEqual(lefts, sorted(lefts))
            self.assertTrue(all(later - earlier >= 6 for earlier, later in zip(rights, lefts[1:])), (lefts, rights))  # a gap between each, not a block
            self.assertLessEqual(max(middles) - min(middles), 2)  # and level

        names = [box.width() for box in (window.keyboard.role_boxes[0], window.keyboard.role_boxes[1], window.keyboard.role_boxes[2])]

        self.assertEqual(len(set(names)), 1)  # the columns line up from one row to the next

    def test_a_click_on_a_chip_opens_the_popover_for_that_shortcut(self):
        window = self.window

        window.keyboard.spot_chips[1].click()
        self.pump(0.2)

        popover = window.keyboard.spot_popover

        self.assertTrue(popover.isVisible())
        self.assertEqual((popover.title.text(), popover.about.text()), ("Opt+.", "Clicks its spot"))
        self.assertEqual((popover.x_field.text(), popover.y_field.text()), ("", ""))
        self.assertEqual(popover.users.text(), "Used by: no step")

    def test_the_box_of_where_opens_the_popover_and_there_is_no_other_button_for_it(self):
        from PySide6.QtWidgets import QPushButton

        window = self.window

        window.tabs.setCurrentIndex(1)
        self.pump(0.3)

        window.keyboard.spot_chips[2].click()
        self.pump(0.2)

        self.assertTrue(window.keyboard.spot_popover.isVisible())
        self.assertEqual(window.keyboard.spot_popover.title.text(), "Opt+,")

        buttons = [button for button in window.findChildren(QPushButton) if button.text() == "\u25be"]

        self.assertEqual(buttons, [])  # no arrow anywhere in the window

    def test_the_boxes_of_where_are_not_pressed_while_the_keys_run(self):
        window = self.window

        window.set_inputs_enabled(False)

        self.assertFalse(any(chip.isEnabled() for chip in window.keyboard.spot_chips))

        window.set_inputs_enabled(True)

        self.assertTrue(all(chip.isEnabled() for chip in window.keyboard.spot_chips))

    def test_the_popover_says_who_uses_the_spot(self):
        window = self.window

        window.keyboard.set_rows([("1", 1, "00:10"), ("2", 2, "00:10"), ("3", 1, "00:10")])
        window.keyboard.open_spot(0)

        self.assertEqual(window.keyboard.spot_popover.users.text(), "Used by: the end of every step")  # no step starts with it

        window.keyboard.open_spot(1)

        self.assertEqual(window.keyboard.spot_popover.users.text(), "Used by: steps 1 and 3 (on start)")

    def test_typing_both_coordinates_sets_the_spot_and_the_chip_follows(self):
        window = self.window

        window.keyboard.open_spot(1)
        self.type_spot("640", "420")

        self.assertEqual(window.keyboard.shortcut_positions[1], (640, 420))
        self.assertEqual(window.keyboard.spot_chips[1].text(), "X=640, Y=420")

    def test_a_coordinate_alone_or_not_a_number_leaves_the_spot_as_it_was(self):
        window = self.window

        window.keyboard.shortcut_positions[1] = (5, 6)
        window.keyboard.open_spot(1)
        self.type_spot("", "9")
        self.type_spot("abc", "9")
        self.type_spot("1.5", "9")

        self.assertEqual(window.keyboard.shortcut_positions[1], (5, 6))

    def test_a_spot_on_another_screen_may_have_a_negative_coordinate(self):
        window = self.window

        window.keyboard.open_spot(2)
        self.type_spot("-1280", "200")

        self.assertEqual(window.keyboard.shortcut_positions[2], (-1280, 200))

    def test_clear_takes_the_spot_away(self):
        window = self.window

        window.keyboard.shortcut_positions[1] = (5, 6)
        window.keyboard.refresh_spots()
        window.keyboard.open_spot(1)

        self.assertEqual((window.keyboard.spot_popover.x_field.text(), window.keyboard.spot_popover.y_field.text()), ("5", "6"))

        window.keyboard.spot_popover.clear.click()

        self.assertIsNone(window.keyboard.shortcut_positions[1])
        self.assertEqual((window.keyboard.spot_popover.x_field.text(), window.keyboard.spot_popover.y_field.text()), ("", ""))
        self.assertEqual(window.keyboard.spot_chips[1].text(), "X=0, Y=0")  # cleared: the numbers are those of no spot

    def test_a_spot_is_not_edited_while_the_keys_run(self):
        window = self.window

        window.cancel = threading.Event()
        window.keyboard.open_spot(1)

        self.assertFalse(window.keyboard.spot_popover.isVisible())

        window.cancel = None

    def test_a_step_that_starts_with_a_shortcut_that_has_no_spot_gets_a_warning_beside_it(self):
        window = self.window

        window.keyboard.set_rows([("1", 1, "00:10"), ("2", 1, "00:10"), ("3", None, "00:10")])

        self.assertEqual(window.keyboard.spot_warnings[1].text(), "\u26a0 steps 1 and 2 use it")
        self.assertEqual((window.keyboard.spot_warnings[0].text(), window.keyboard.spot_warnings[2].text()), ("", ""))

        window.keyboard.shortcut_positions[1] = (1, 2)
        window.keyboard.refresh_spots()

        self.assertEqual(window.keyboard.spot_warnings[1].text(), "")  # set: nothing to warn about

    def test_opt_slash_at_the_end_of_a_step_is_no_reason_for_a_warning(self):
        window = self.window

        window.keyboard.set_rows([("1", None, "00:10"), ("2", None, "00:10")])

        self.assertEqual([warning.text() for warning in window.keyboard.spot_warnings], ["", "", ""])

    def test_the_warning_follows_a_change_of_the_entry_of_a_row(self):
        window = self.window

        window.keyboard.step_rows[0].entry.setCurrentIndex(window.keyboard.step_rows[0].entry.findText("Practice"))

        self.assertEqual(window.keyboard.spot_warnings[2].text(), "\u26a0 step 1 uses it")

    def test_no_delays_are_shown_and_the_two_keys_of_a_step_wait_1_2_or_1_4_whatever_a_file_says(self):
        from PySide6.QtWidgets import QLabel

        window = self.window

        self.assertEqual((window.keyboard.press_delays, window.keyboard.then_delays), ("1.2, 1.4", "1.2, 1.4"))
        self.assertFalse(any(hasattr(window, name) for name in ("press_delays_field", "then_delays_field", "then_key_field")))
        self.assertTrue({"Delays", "Press:", "Navigate:"}.isdisjoint({label.text() for label in window.findChildren(QLabel)}))  # no section of them

        window.keyboard.set_rows([("a", None, "00:05")])  # a change, so that the settings are written
        window.save_state()

        with open(self.state_file) as file:
            kept = json.load(file)["keys"]

        self.assertNotIn("press_delays", kept)
        self.assertNotIn("then_delays", kept)  # not kept either

        with open(self.state_file, "w") as file:
            json.dump({"version": 1, "keys": {"press_delays": "0.1", "then_delays": "0.1"}}, file)

        again = self.make_window()

        self.assertEqual((again.keyboard.press_delays, again.keyboard.then_delays), ("1.2, 1.4", "1.2, 1.4"))  # and an old file does not change them

    ROWS = [("1", 2, "00:02"), ("2", 1, "00:02"), ("3", 1, "00:02"), ("4", 1, "00:02")]  # four steps, Opt+, for the first and Opt+. for the rest

    def test_the_keys_start_with_nothing_typed_for_the_delays_since_they_are_not_a_thing_to_be_wrong(self):
        window = self.window

        window.keyboard.set_rows([("a", None, "00:00")])
        window.keyboard.button.click()
        self.pump(0.3)

        self.assertIsNotNone(window.cancel)

        window.keyboard.button.click()

    def test_the_arrow_at_shortcut_when_stopped_starts_the_count_from_one_again(self):
        window = self.window

        window.keyboard.set_rows(self.ROWS)
        window.keyboard.spoken.pressed(3)
        window.keyboard.spoken.pressed(3)
        window.keyboard.reset_button.click()

        snapshot = window.keyboard.spoken.snapshot()

        self.assertEqual((snapshot["count"], snapshot["number"]), (0, None))  # (when it is next said is picked at random)

    def test_a_first_run_has_two_steps(self):
        window = self.window

        self.assertEqual([step_row.values() for step_row in window.keyboard.step_rows], [("1", None, "00:00"), ("2", None, "00:00")])

    def test_the_rows_are_as_far_apart_as_the_click_spots(self):
        window = self.window

        self.assertEqual(window.keyboard.steps_layout.spacing(), window.tabs.widget(1).layout().spacing())

    def test_add_puts_a_step_at_the_end_with_the_next_number_as_its_key(self):
        window = self.window

        window.tabs.setCurrentIndex(1)  # the list is on this tab: that is where a person adds a step
        self.pump(0.4)

        height = window.height()

        window.keyboard.add_step()
        window.keyboard.add_step()
        self.pump(0.4)  # the layout takes its new size when the events are handled

        self.assertEqual([step_row.key.text() for step_row in window.keyboard.step_rows], ["1", "2", "3", "4"])
        self.assertGreater(window.height(), height)  # the window grows with the list

    def test_changing_tab_makes_the_window_the_size_of_the_tab(self):
        window = self.window

        window.keyboard.set_rows([("1", None, "00:00")] * 8)  # a long list, saved by an earlier run, while the Click tab is the one in view
        self.pump(0.3)

        window.tabs.setCurrentIndex(1)
        self.pump(0.4)

        long_height = window.height()

        window.keyboard.set_rows([("1", None, "00:00")] * 2)
        self.pump(0.4)

        self.assertLess(window.height(), long_height)  # and it goes back down with the list
        self.assertGreaterEqual(window.height(), window.sizeHint().height() - 2)

    def test_remove_takes_a_step_out_and_the_rest_are_numbered_again(self):
        window = self.window

        window.keyboard.set_rows([("a", None, "00:00"), ("b", 1, "00:05"), ("c", 2, "00:09")])
        window.keyboard.step_rows[1].remove.click()

        self.assertEqual([step_row.values() for step_row in window.keyboard.step_rows], [("a", None, "00:00"), ("c", 2, "00:09")])

    def test_a_row_taken_out_is_hidden_at_once_and_not_left_drawn_until_it_is_deleted(self):
        window = self.window

        window.tabs.setCurrentIndex(1)  # the rows are in view only on this tab
        window.keyboard.set_rows([("a", None, "00:00"), ("b", None, "00:00"), ("c", None, "00:00")])
        self.pump(0.3)

        old = list(window.keyboard.step_rows)

        self.assertTrue(all(step_row.isVisible() for step_row in old))  # (so that "not visible" below means something)

        window.keyboard.set_rows([("x", None, "00:00")])

        self.assertFalse(any(step_row.isVisible() for step_row in old))  # without any event handled in between

        window.keyboard.set_rows([("a", None, "00:00"), ("b", None, "00:00")])
        self.pump(0.3)

        gone = window.keyboard.step_rows[1]

        self.assertTrue(gone.isVisible())

        window.keyboard.remove_step(gone)

        self.assertFalse(gone.isVisible())

    def test_the_last_step_cannot_be_removed(self):
        window = self.window

        window.keyboard.set_rows([("a", None, "00:00"), ("b", None, "00:00")])
        window.keyboard.step_rows[0].remove.click()

        self.assertEqual(len(window.keyboard.step_rows), 1)
        self.assertFalse(window.keyboard.step_rows[0].remove.isEnabled())

        window.keyboard.remove_step(window.keyboard.step_rows[0])  # not by any other way either

        self.assertEqual(len(window.keyboard.step_rows), 1)

    def test_the_list_has_a_limit_and_add_says_so_by_being_off(self):
        window = self.window

        for _ in range(40):
            window.keyboard.add_step()

        self.assertEqual(len(window.keyboard.step_rows), self.module.MAX_STEPS)
        self.assertFalse(window.keyboard.add_button.isEnabled())

    def test_a_field_that_is_not_accepted_stops_the_start_and_says_which(self):
        window = self.window

        window.keyboard.step_rows[0].key.setText("zz")

        self.assertFalse(window.keyboard.button.isEnabled())
        self.assertTrue(window.keyboard.button.toolTip().startswith("Step 1 key:"))

        window.keyboard.step_rows[0].key.setText("a")
        window.keyboard.step_rows[1].time.setText("00:75")

        self.assertFalse(window.keyboard.button.isEnabled())
        self.assertTrue(window.keyboard.button.toolTip().startswith("Step 2 time:"))

        window.keyboard.step_rows[1].time.setText("00:05")

        self.assertTrue(window.keyboard.button.isEnabled())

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

        self.assertGreaterEqual(self.top_of(window, window.keyboard.button) - self.bottom_of(window, window.keyboard.count_check), self.module.BLOCK_GAP - 2)
        self.assertLessEqual(window.height() - self.bottom_of(window, window.keyboard.button), self.module.MARGIN_BOTTOM + self.module.MARGIN_SIDE + 8)

    def test_a_taller_window_gives_its_space_between_the_form_and_the_buttons(self):
        window = self.window

        window.tabs.setCurrentIndex(1)
        self.pump(0.4)

        header = self.top_of(window, window.title)
        steps = self.top_of(window, window.keyboard.step_rows[0])
        buttons = self.top_of(window, window.keyboard.button)
        height = window.height()

        window.resize(window.width(), height + 120)
        self.pump(0.4)

        self.assertEqual(self.top_of(window, window.title), header)  # the header and the form stay where they were
        self.assertEqual(self.top_of(window, window.keyboard.step_rows[0]), steps)
        self.assertAlmostEqual(self.top_of(window, window.keyboard.button), buttons + 120, delta=3)  # the buttons stay at the foot

    def test_the_sections_of_the_keyboard_tab_are_a_section_gap_apart_and_not_one_lump(self):
        window = self.window

        window.tabs.setCurrentIndex(1)
        self.pump(0.4)

        spots_heading = [label for label in window.keyboard.findChildren(self.module.QLabel) if label.text() == "Actions"][0]
        extensions = [label for label in window.tabs.widget(1).findChildren(self.module.QLabel) if label.text() == "Extensions"][0]

        self.assertGreaterEqual(self.top_of(window, spots_heading) - self.bottom_of(window, window.keyboard.step_rows[-1]), self.module.SECTION_GAP)
        self.assertGreaterEqual(self.top_of(window, extensions) - self.bottom_of(window, window.keyboard.spot_chips[-1]), self.module.SECTION_GAP)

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
        return [step_row.key.text() for step_row in window.keyboard.step_rows]

    def listed_keys(self, window):
        """The keys in the order the rows are on the screen, top to bottom."""
        return [step_row.key.text() for step_row in sorted(window.keyboard.step_rows, key=lambda row: row.mapToGlobal(row.rect().topLeft()).y())]

    def test_each_row_ends_with_a_grip_and_the_x_comes_before_it(self):
        window = self.window

        window.tabs.setCurrentIndex(1)
        self.pump(0.3)

        row = window.keyboard.step_rows[0]
        left = [row.mapFromGlobal(widget.mapToGlobal(widget.rect().topLeft())).x() for widget in (row.key, row.entry, row.time, row.remove, row.handle)]

        self.assertEqual(left, sorted(left))
        self.assertEqual(len(set(left)), 5)
        self.assertEqual(row.handle.text(), "\u2261")
        self.assertIn("drag", row.handle.toolTip().lower())

    def test_a_step_dragged_down_by_its_grip_goes_below_the_rows_it_passes(self):
        window = self.window

        window.tabs.setCurrentIndex(1)
        window.keyboard.set_rows([("a", None, "00:00"), ("b", None, "00:00"), ("c", None, "00:00")])
        self.pump(0.4)

        last = window.keyboard.step_rows[2]

        self.grip_to(window, window.keyboard.step_rows[0], last.mapToGlobal(last.rect().center()).y() + 5)

        self.assertEqual(self.keys_of(window), ["b", "c", "a"])
        self.assertEqual(self.listed_keys(window), ["b", "c", "a"])  # and the screen shows it, not only the list

    def test_a_step_dragged_up_by_its_grip_goes_above_the_rows_it_passes(self):
        window = self.window

        window.tabs.setCurrentIndex(1)
        window.keyboard.set_rows([("a", None, "00:00"), ("b", None, "00:00"), ("c", None, "00:00")])
        self.pump(0.4)

        first = window.keyboard.step_rows[0]

        self.grip_to(window, window.keyboard.step_rows[2], first.mapToGlobal(first.rect().center()).y() - 5)

        self.assertEqual(self.keys_of(window), ["c", "a", "b"])
        self.assertEqual(self.listed_keys(window), ["c", "a", "b"])

    def test_a_step_dragged_only_as_far_as_the_middle_of_the_next_one_stays_where_it_is(self):
        window = self.window

        window.tabs.setCurrentIndex(1)
        window.keyboard.set_rows([("a", None, "00:00"), ("b", None, "00:00")])
        self.pump(0.4)

        second = window.keyboard.step_rows[1]

        self.grip_to(window, window.keyboard.step_rows[0], second.mapToGlobal(second.rect().center()).y() - 4)

        self.assertEqual(self.keys_of(window), ["a", "b"])

    def test_a_step_moved_keeps_what_was_typed_in_it(self):
        window = self.window

        window.tabs.setCurrentIndex(1)
        window.keyboard.set_rows([("a", 1, "01:30"), ("space", None, "00:00"), ("2", 2, "00:07")])
        self.pump(0.4)

        last = window.keyboard.step_rows[2]

        self.grip_to(window, window.keyboard.step_rows[0], last.mapToGlobal(last.rect().center()).y() + 5)

        self.assertEqual([step_row.values() for step_row in window.keyboard.step_rows], [("space", None, "00:00"), ("2", 2, "00:07"), ("a", 1, "01:30")])

    def test_the_keys_run_the_steps_in_the_order_they_are_listed_after_a_move(self):
        window = self.window

        window.tabs.setCurrentIndex(1)
        window.keyboard.set_rows([("a", None, "00:10"), ("b", None, "00:20"), ("c", None, "00:30")])
        self.pump(0.4)

        first = window.keyboard.step_rows[0]

        self.grip_to(window, window.keyboard.step_rows[2], first.mapToGlobal(first.rect().center()).y() - 5)  # c to the top

        self.assertEqual([(step.code, step.seconds) for step in window.keyboard.current_steps()],
                         [(self.module.parse_key("c"), 30), (self.module.parse_key("a"), 10), (self.module.parse_key("b"), 20)])

    def test_the_order_is_kept_for_the_next_window(self):
        window = self.window

        window.tabs.setCurrentIndex(1)
        window.keyboard.set_rows([("a", None, "00:00"), ("b", None, "00:00"), ("c", None, "00:00")])
        self.pump(0.4)

        last = window.keyboard.step_rows[2]

        self.grip_to(window, window.keyboard.step_rows[0], last.mapToGlobal(last.rect().center()).y() + 5)
        window.save_state()

        self.assertEqual(self.keys_of(self.make_window()), ["b", "c", "a"])

    def test_the_warning_of_a_spot_names_the_step_by_its_place_after_a_move(self):
        window = self.window

        window.tabs.setCurrentIndex(1)
        window.keyboard.set_rows([("a", 1, "00:10"), ("b", None, "00:10")])
        self.pump(0.4)

        self.assertEqual(window.keyboard.spot_warnings[1].text(), "\u26a0 step 1 uses it")

        last = window.keyboard.step_rows[1]

        self.grip_to(window, window.keyboard.step_rows[0], last.mapToGlobal(last.rect().center()).y() + 5)

        self.assertEqual(window.keyboard.spot_warnings[1].text(), "\u26a0 step 2 uses it")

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
        window.keyboard.set_rows([("a", None, "00:00"), ("b", None, "00:00")])
        self.pump(0.4)

        row, other = window.keyboard.step_rows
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

        window.keyboard.set_rows([("a", None, "00:00")])

        self.assertFalse(window.keyboard.step_rows[0].handle.isEnabled())

        window.keyboard.set_rows([("a", None, "00:00"), ("b", None, "00:00")])

        self.assertTrue(all(step_row.handle.isEnabled() for step_row in window.keyboard.step_rows))

        window.set_inputs_enabled(False)

        self.assertFalse(any(step_row.handle.isEnabled() for step_row in window.keyboard.step_rows))

        window.set_inputs_enabled(True)

    def test_a_disabled_grip_moves_nothing(self):
        window = self.window

        window.tabs.setCurrentIndex(1)
        window.keyboard.set_rows([("a", None, "00:00"), ("b", None, "00:00")])
        self.pump(0.4)
        window.set_inputs_enabled(False)

        last = window.keyboard.step_rows[1]

        self.grip_to(window, window.keyboard.step_rows[0], last.mapToGlobal(last.rect().center()).y() + 5)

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

    def test_the_titles_of_the_steps_and_of_the_clicks_are_silver_small_and_each_over_its_own_box(self):
        window = self.window

        window.tabs.setCurrentIndex(1)
        self.pump(0.4)

        row = window.keyboard.step_rows[0]

        self.assertEqual([title.text() for title in window.keyboard.step_headings], ["Shortcut", "Action", "Time"])
        self.assertEqual([title.text() for title in window.keyboard.click_headings], ["Action", "Shortcut", "Position"])

        widths = [title_box.width() for title_box in window.keyboard.step_title_boxes] + [title.width() for title in window.keyboard.click_headings]

        for (title, width), box in list(zip(zip(window.keyboard.step_headings + window.keyboard.click_headings, widths), (row.key, row.entry, row.time, window.keyboard.role_boxes[0], window.keyboard.shortcut_boxes[0], window.keyboard.spot_chips[0]))):
            self.assertEqual(title.mapTo(window, title.rect().topLeft()).x(), box.mapTo(window, box.rect().topLeft()).x())  # the same left edge
            self.assertEqual(width, box.width())  # and as wide as the column (the word, and the arrow beside it for two of them)
            self.assertLess(self.bottom_of(window, title), self.top_of(window, box))  # over it
            self.assertLess(self.top_of(window, box) - self.bottom_of(window, title), 12)  # and close to it

        hint = window.hint_label.styleSheet()  # the silver of hh:mm:ss on the Click tab

        for title in window.keyboard.step_headings + window.keyboard.click_headings:
            self.assertEqual(title.styleSheet(), hint)
            self.assertIn("gray", title.styleSheet())
            self.assertNotEqual(title.toolTip(), "")

    def test_the_titles_come_under_the_name_of_their_section_and_over_the_first_row(self):
        window = self.window

        window.tabs.setCurrentIndex(1)
        self.pump(0.4)

        names = {label.text(): label for label in window.tabs.widget(1).findChildren(self.module.QLabel)}

        self.assertLess(self.bottom_of(window, names["Steps"]), self.top_of(window, window.keyboard.step_headings[0]))
        self.assertLess(self.bottom_of(window, window.keyboard.step_headings[0]), self.top_of(window, window.keyboard.step_rows[0]))
        self.assertLess(self.bottom_of(window, names["Actions"]), self.top_of(window, window.keyboard.click_headings[0]))
        self.assertLess(self.bottom_of(window, window.keyboard.click_headings[0]), self.top_of(window, window.keyboard.role_boxes[0]))

    def test_the_columns_of_the_list_have_titles_over_them_and_the_tooltips_say_what_each_is(self):
        from PySide6.QtWidgets import QLabel

        window = self.window
        texts = {label.text() for label in window.findChildren(QLabel)}
        row = window.keyboard.step_rows[0]

        self.assertTrue({"Shortcut", "Action", "Time"} <= texts)
        self.assertFalse({"Key", "On start", "Lasts"} & texts)  # not the names an earlier version had
        self.assertIn("key", row.key.toolTip().lower())
        self.assertIn("does", row.entry.toolTip())
        self.assertIn("Retry: Opt+.", row.entry.toolTip())  # the keys of each are in the tooltip, not in the list
        self.assertIn("lasts", row.time.toolTip().lower())

    def test_count_has_the_icon_of_a_speaker_because_it_speaks(self):
        self.assertFalse(self.window.keyboard.count_check.icon().isNull())
        self.assertEqual(self.window.keyboard.count_check.text(), "Count")

    def test_the_steps_heading_has_its_name_at_the_left_and_the_add_button_at_the_right_end(self):
        window = self.window

        window.tabs.setCurrentIndex(1)
        self.pump(0.4)

        name = [label for label in window.findChildren(self.module.QLabel) if label.text() == "Steps"][0]
        add = window.keyboard.add_button
        right_end = add.mapTo(window, add.rect().topRight()).x()

        self.assertEqual(add.text(), "+ Add")
        self.assertLess(name.mapTo(window, name.rect().topRight()).x(), add.mapTo(window, add.rect().topLeft()).x())
        self.assertGreater(window.width() - right_end, 0)
        self.assertLessEqual(window.width() - right_end, self.module.MARGIN_SIDE + 20)  # as far right as the content goes
        self.assertLess(abs(self.top_of(window, add) + add.height() // 2 - (self.top_of(window, name) + name.height() // 2)), 6)  # and in the line of the name
        self.assertLess(self.bottom_of(window, add), self.top_of(window, window.keyboard.step_rows[0]))  # over the list and not under it

    def test_the_sounds_of_the_keyboard_tab_have_the_word_extensions_before_them_as_on_the_click_tab(self):
        from PySide6.QtWidgets import QLabel

        window = self.window

        window.tabs.setCurrentIndex(1)
        self.pump(0.4)

        word = [label for label in window.tabs.widget(1).findChildren(QLabel) if label.text() == "Extensions"]

        self.assertEqual(len(word), 1)
        self.assertEqual([label.text() for label in window.tabs.widget(0).findChildren(QLabel) if label.text() == "Extensions"], ["Extensions"])  # the Click tab has it too

        word = word[0]

        self.assertLess(self.centre_of(window, word) + word.width() // 2, self.centre_of(window, window.keyboard.count_check) - window.keyboard.count_check.width() // 2 + 2)  # before the sounds
        self.assertLess(abs(self.top_of(window, word) + word.height() // 2 - (self.top_of(window, window.keyboard.count_check) + window.keyboard.count_check.height() // 2)), 6)  # on their line
        self.assertLess(self.bottom_of(window, window.keyboard.spot_chips[-1]), self.top_of(window, word))  # under the Clicks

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
        self.assertEqual([button.height() for button in (window.start_button, window.keyboard.button, window.save_button)], [32, 32, 32])

        window.keyboard.button.click()  # Start Auto becomes Cancel: the same button, the same height
        self.pump(0.3)

        self.assertEqual((window.keyboard.button.text(), window.keyboard.button.height()), ("Cancel (ESC)", 32))

        window.keyboard.button.click()
        self.pump(0.2)

        self.assertEqual(window.keyboard.button.height(), 32)

    def test_the_smaller_buttons_are_left_as_they_were(self):
        window = self.window

        self.assertLess(window.keyboard.add_button.sizeHint().height(), 32)
        self.assertLess(window.keyboard.step_rows[0].remove.sizeHint().height(), 32)

    def test_both_start_buttons_say_start_auto(self):
        window = self.window

        self.assertEqual((window.start_button.text(), window.keyboard.button.text()), ("Start Auto", "Start Auto"))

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

    def test_the_start_button_of_the_keyboard_tab_is_blue_and_red_in_the_same_way(self):
        window = self.window

        window.tabs.setCurrentIndex(1)
        self.pump(0.4)

        self.assertEqual(self.background_of(window, window.keyboard.button), (0, 123, 255))

        window.keyboard.button.click()
        self.pump(0.3)

        self.assertEqual(self.background_of(window, window.keyboard.button), (220, 53, 69))

        window.keyboard.button.click()
        self.pump(0.2)

        self.assertEqual(self.background_of(window, window.keyboard.button), (0, 123, 255))
        self.assertIn("#007bff", window.keyboard.button.styleSheet())

    def test_a_start_button_that_cannot_be_pressed_is_a_paler_blue_and_still_says_so(self):
        window = self.window

        self.assertFalse(window.start_button.isEnabled())  # no position saved yet
        self.assertEqual(window.start_button.text(), "Start Auto")

        pale = self.background_of(window, window.start_button)

        self.assertEqual(pale, (128, 189, 255))  # #80bdff: blue, but not the one of a button that works
        self.assertNotEqual(pale, (0, 123, 255))

    # ----- the step under way

    def marked(self, window):
        """The positions of the steps whose key is orange, top to bottom."""
        return [position for position, step_row in enumerate(window.keyboard.step_rows) if self.orange_pixels(window, step_row.key) > 5]

    def start_three_steps(self):
        window = self.window

        window.tabs.setCurrentIndex(1)
        window.keyboard.set_rows([("1", None, "00:00"), ("2", None, "00:00"), ("3", None, "00:00")])
        self.pump(0.4)

        return window

    def test_the_key_of_the_step_on_top_is_orange_before_anything_runs_and_only_that_one(self):
        window = self.start_three_steps()

        self.assertFalse(window.keyboard.button.text() == "Cancel (ESC)")  # nothing runs
        self.assertEqual(self.marked(window), [0])  # it is the step that would run first

    def test_the_orange_is_on_the_step_on_top_when_the_list_is_changed_before_a_run(self):
        window = self.start_three_steps()

        window.keyboard.add_step()
        self.pump(0.3)

        self.assertEqual(self.marked(window), [0])  # a step added at the end: the top is still the one

        window.keyboard.remove_step(window.keyboard.step_rows[0])  # the one on top taken out
        self.pump(0.3)

        self.assertEqual(window.keyboard.step_rows[0].key.text(), "2")
        self.assertEqual(self.marked(window), [0])  # and the new top has it

        window.keyboard.set_rows([("x", None, "00:00"), ("y", None, "00:00")])
        self.pump(0.3)

        self.assertEqual(self.marked(window), [0])

    def test_a_step_moved_to_the_top_by_its_grip_has_the_orange_there(self):
        window = self.start_three_steps()

        first = window.keyboard.step_rows[0]

        self.grip_to(window, window.keyboard.step_rows[2], first.mapToGlobal(first.rect().center()).y() - 5)  # the third step to the top

        self.assertEqual(window.keyboard.step_rows[0].key.text(), "3")
        self.assertEqual(self.marked(window), [0])  # the orange is on the one on top, not on the one that was

        for step_row in window.keyboard.step_rows[1:]:
            self.assertEqual(self.orange_pixels(window, step_row.key), 0)

    def test_the_key_of_the_first_step_is_orange_as_the_keys_start_and_nothing_else_of_the_row(self):
        window = self.start_three_steps()

        window.keyboard.button.click()
        self.pump(0.3)

        self.assertEqual(self.marked(window), [0])  # while the list cannot be edited: it is orange when it is off too
        self.assertFalse(window.keyboard.step_rows[0].key.isEnabled())

        for widget in (window.keyboard.step_rows[0].entry, window.keyboard.step_rows[0].time, window.keyboard.step_rows[0].remove, window.keyboard.step_rows[0].handle):
            self.assertEqual(self.orange_pixels(window, widget), 0)

        window.keyboard.button.click()

    def test_the_orange_moves_to_the_step_that_moves_on_when_its_time_is_up_and_from_the_last_to_the_first_again_and_again(self):
        window = self.start_three_steps()

        window.keyboard.button.click()
        self.pump(1.3)  # the engine's own first second, then it looks at the keys

        seen = []

        for _ in range(7):  # Done is what the time of a step ends with, here by hand: the real engine, its thread and its word to the window
            self.hold_shortcut_by_hand(0)
            self.assertTrue(self.wait_for(lambda: len(self.marked(window)) == 1, 3))
            seen.append(self.marked(window)[0])

        self.assertEqual(seen, [1, 2, 0, 1, 2, 0, 1])  # forever: the last is followed by the first

        window.keyboard.button.click()

    def test_the_key_of_the_step_under_way_stays_orange_when_its_text_is_changed(self):
        window = self.start_three_steps()

        window.keyboard.button.click()
        self.pump(0.3)
        window.keyboard.step_rows[0].key.setText("z")
        self.pump(0.1)

        self.assertEqual(self.marked(window), [0])  # it is the step that moves on, whatever key it presses

        window.keyboard.button.click()

    def test_refresh_while_the_keys_run_puts_the_orange_back_on_the_first_step(self):
        window = self.start_three_steps()

        window.keyboard.button.click()
        self.pump(1.3)
        self.hold_shortcut_by_hand(0)
        self.hold_shortcut_by_hand(0)

        self.assertTrue(self.wait_for(lambda: self.marked(window) == [2], 3))

        window.keyboard.reset_button.click()

        self.assertTrue(self.wait_for(lambda: self.marked(window) == [0], 3))

        window.keyboard.button.click()

    def test_when_the_keys_stop_the_orange_stays_where_the_run_was_and_a_late_word_of_the_engine_does_not_move_it(self):
        window = self.start_three_steps()

        window.keyboard.button.click()
        self.pump(1.3)
        self.hold_shortcut_by_hand(0)

        self.assertTrue(self.wait_for(lambda: self.marked(window) == [1], 3))  # the second step is under way

        window.keyboard.button.click()  # Cancel
        self.pump(0.2)

        self.assertEqual(self.marked(window), [1])  # it stays: the next run begins there
        self.assertEqual(window.keyboard.current_step, 1)

        window.step_shown.emit(2)  # the engine said so just before it was stopped, and it arrives now
        self.pump(0.2)

        self.assertEqual(self.marked(window), [1])

    def test_escape_stops_the_run_and_leaves_the_orange_where_it_was(self):
        window = self.start_three_steps()

        window.keyboard.button.click()
        self.pump(1.3)
        self.hold_shortcut_by_hand(0)
        self.hold_shortcut_by_hand(0)

        self.assertTrue(self.wait_for(lambda: self.marked(window) == [2], 3))

        self.escape["down"] = True
        self.assertTrue(self.wait_for(lambda: window.cancel is None, 3))
        self.escape["down"] = False

        self.assertEqual(self.marked(window), [2])
        self.assertEqual(window.keyboard.button.text(), "Start Auto")

    def test_the_next_run_begins_at_the_step_of_the_orange_key_and_counts_its_time_from_zero_again(self):
        window = self.window

        window.tabs.setCurrentIndex(1)
        window.keyboard.set_rows([("1", None, "00:02"), ("2", None, "00:02"), ("3", None, "00:02")])
        window.keyboard.press_delays = "0.2"
        window.keyboard.then_delays = "0.2"
        self.pump(0.4)

        window.keyboard.button.click()
        self.pump(1.3)
        self.hold_shortcut_by_hand(0)

        self.assertTrue(self.wait_for(lambda: self.marked(window) == [1], 3))

        window.keyboard.button.click()  # Cancel with the second step under way, and a time of two seconds that has begun
        self.pump(0.3)

        self.assertEqual(self.marked(window), [1])

        self.pressed.clear()

        window.keyboard.button.click()  # Start Auto again
        started = time.monotonic()

        self.assertEqual(self.marked(window), [1])  # the orange has not moved
        self.assertTrue(self.wait_for(lambda: bool(self.pressed), 3))
        self.assertEqual(self.pressed[0], KEY_CODES["2"])  # the first key is that of the second step, not of the first

        self.assertTrue(self.wait_for(lambda: self.marked(window) == [2], 6))  # its time is up: Done, and the third step is under way

        waited = time.monotonic() - started

        self.assertGreater(waited, 2.5)  # a second of the engine, and the two seconds of the step counted from the start again, not what was left
        self.assertLess(waited, 5.0)

        window.keyboard.button.click()

    def test_the_step_the_run_stopped_on_is_kept_for_the_next_window(self):
        window = self.start_three_steps()

        window.keyboard.button.click()
        self.pump(1.3)
        self.hold_shortcut_by_hand(0)
        self.hold_shortcut_by_hand(0)

        self.assertTrue(self.wait_for(lambda: self.marked(window) == [2], 3))

        window.keyboard.button.click()
        self.pump(0.2)

        with open(self.state_file) as file:
            self.assertEqual(json.load(file)["keys"]["current_step"], 2)

        again = self.make_window()

        self.assertEqual(again.keyboard.current_step, 2)
        self.assertEqual(self.marked(again), [2])

    def test_a_kept_step_that_is_no_longer_there_or_makes_no_sense_is_the_first(self):
        for kept in (7, -1, "2", 1.5, None, True):
            with open(self.state_file, "w") as file:
                json.dump({"version": 1, "keys": {"steps": [{"key": "a", "entry": None, "time": "00:00"}, {"key": "b", "entry": None, "time": "00:00"}], "current_step": kept}}, file)

            window = self.make_window()

            window.tabs.setCurrentIndex(1)  # (to see the keys)
            self.pump(0.3)

            self.assertEqual(window.keyboard.current_step, 0, kept)
            self.assertEqual(self.marked(window), [0], kept)

    def test_pressing_start_auto_and_cancel_do_not_move_the_orange(self):
        window = self.start_three_steps()

        window.keyboard.current_step = 2
        window.keyboard.apply_marks()
        window.keyboard.button.click()
        self.pump(0.4)

        self.assertEqual(self.marked(window), [2])  # begun where it was
        self.assertEqual(window.keyboard.cycle.index, 2)

        window.keyboard.button.click()
        self.pump(0.2)

        self.assertEqual(self.marked(window), [2])

    # ----- the arrows of refreshing in the titles

    def test_there_is_no_refresh_button_any_more_and_start_auto_has_the_whole_width_of_its_row(self):
        from PySide6.QtWidgets import QPushButton

        window = self.window

        window.tabs.setCurrentIndex(1)
        self.pump(0.4)

        self.assertFalse(hasattr(window, "refresh_button"))
        self.assertNotIn("Refresh", [button.text() for button in window.findChildren(QPushButton)])
        self.assertGreater(window.keyboard.button.width(), window.tabs.widget(1).width() - 40)

    def test_the_arrows_are_beside_shortcut_and_time_and_only_there(self):
        from PySide6.QtWidgets import QToolButton

        window = self.window

        window.tabs.setCurrentIndex(1)
        self.pump(0.4)

        shortcut, _action, time_title = window.keyboard.step_headings

        self.assertEqual(window.keyboard.reset_button.text(), "\u21bb")
        self.assertEqual(window.keyboard.zero_button.text(), "\u21bb")
        self.assertLess(self.centre_of(window, shortcut), self.centre_of(window, window.keyboard.reset_button))  # after the word
        self.assertLess(abs(self.top_of(window, window.keyboard.reset_button) + window.keyboard.reset_button.height() // 2 - (self.top_of(window, shortcut) + shortcut.height() // 2)), 6)
        self.assertLess(self.centre_of(window, time_title), self.centre_of(window, window.keyboard.zero_button))
        self.assertEqual({button for button in window.findChildren(QToolButton) if button.text() == "\u21bb"}, {window.keyboard.reset_button, window.keyboard.zero_button, window.pointer.reset_button})  # no other arrow anywhere: two on the Keyboard tab and one, beside Step, on the Pointer tab

    def test_the_arrow_at_shortcut_puts_everything_back_to_the_first_step_and_the_count_and_the_time_from_the_start(self):
        window = self.start_three_steps()

        window.keyboard.current_step = 2
        window.keyboard.apply_marks()
        window.keyboard.spoken.pressed(3)

        window.keyboard.reset_button.click()

        self.assertEqual(self.marked(window), [0])
        self.assertEqual(window.keyboard.current_step, 0)
        self.assertEqual(window.keyboard.spoken.snapshot()["count"], 0)  # the count from one again

        with open(self.state_file) as file:
            self.assertEqual(json.load(file)["keys"]["current_step"], 0)  # and it is kept at once

    def test_while_the_keys_run_the_arrow_at_shortcut_starts_over_from_the_first_step_and_its_time_from_zero(self):
        window = self.window

        window.tabs.setCurrentIndex(1)
        window.keyboard.set_rows([("1", None, "00:00"), ("2", None, "00:00"), ("3", None, "00:00")])
        window.keyboard.press_delays = "0.2"
        window.keyboard.then_delays = "0.2"
        self.pump(0.4)

        window.keyboard.button.click()
        self.pump(1.3)
        self.hold_shortcut_by_hand(0)
        self.hold_shortcut_by_hand(0)

        self.assertTrue(self.wait_for(lambda: self.marked(window) == [2], 3))
        self.assertTrue(window.keyboard.reset_button.isEnabled())  # it works while the keys run

        before = len(self.pressed)

        window.keyboard.reset_button.click()

        self.assertTrue(self.wait_for(lambda: self.marked(window) == [0], 3))
        self.assertTrue(self.wait_for(lambda: len(self.pressed) > before, 3))
        self.assertEqual(self.pressed[before], KEY_CODES["1"])  # the round begins again with the first step's key

        window.keyboard.button.click()

    def test_the_arrow_at_time_puts_every_time_to_00_00_and_nothing_else(self):
        window = self.window

        window.tabs.setCurrentIndex(1)
        window.keyboard.set_rows([("a", 1, "03:00"), ("b", 2, "04:30"), ("c", None, "00:10")])
        self.pump(0.3)

        window.keyboard.zero_button.click()

        self.assertEqual([step_row.values() for step_row in window.keyboard.step_rows], [("a", 1, "00:00"), ("b", 2, "00:00"), ("c", None, "00:00")])  # no question asked

        window.save_state()

        with open(self.state_file) as file:
            self.assertEqual([step["time"] for step in json.load(file)["keys"]["steps"]], ["00:00"] * 3)

    def test_the_arrow_at_time_is_off_while_the_keys_run_as_the_times_are(self):
        window = self.start_three_steps()

        window.keyboard.button.click()
        self.pump(0.3)

        self.assertFalse(window.keyboard.zero_button.isEnabled())

        window.keyboard.zero_button.click()  # (a click on a button that is off does nothing)

        window.keyboard.button.click()
        self.pump(0.2)

        self.assertTrue(window.keyboard.zero_button.isEnabled())

    def test_a_step_moved_by_its_grip_or_taken_out_puts_everything_back_to_the_first_step_and_a_step_added_does_not(self):
        window = self.start_three_steps()

        window.keyboard.current_step = 2
        window.keyboard.apply_marks()
        window.keyboard.spoken.pressed(3)

        window.keyboard.add_step()  # at the end: the others are where they were

        self.assertEqual((window.keyboard.current_step, self.marked(window)), (2, [2]))

        first = window.keyboard.step_rows[0]

        self.grip_to(window, window.keyboard.step_rows[2], first.mapToGlobal(first.rect().center()).y() - 5)  # the third step to the top

        self.assertEqual((window.keyboard.current_step, self.marked(window)), (0, [0]))  # the list is another: from the first
        self.assertEqual(window.keyboard.spoken.snapshot()["count"], 0)

        window.keyboard.current_step = 1
        window.keyboard.apply_marks()
        window.keyboard.remove_step(window.keyboard.step_rows[3])

        self.assertEqual((window.keyboard.current_step, self.marked(window)), (0, [0]))

    def test_what_is_kept_is_written_within_half_a_second_of_a_change_and_not_when_nothing_changed(self):
        window = self.window

        self.assertEqual(self.module.STATE_SAVE_MS, 500)

        window.tabs.setCurrentIndex(1)
        window.keyboard.step_rows[0].key.setText("q")

        self.assertTrue(self.wait_for(lambda: os.path.exists(self.state_file), 2))  # by itself: nothing called save_state

        with open(self.state_file) as file:
            self.assertEqual(json.load(file)["keys"]["steps"][0]["key"], "q")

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
        self.assertEqual(self.window.keyboard.shortcut_names(), self.module.SHORTCUT_NAMES)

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
        box = window.keyboard.shortcut_boxes[0]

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
        box = window.keyboard.shortcut_boxes[0]

        box.click()
        self.press(box, Qt.Key_K, Qt.AltModifier | Qt.ShiftModifier, self.code("k"), "k")

        self.assertEqual(window.keyboard.shortcut_bindings[0], self.module.Binding(frozenset({"alt", "shift"}), "k"))
        self.assertFalse(box.recording)
        self.assertEqual(box.text(), "Opt+Shift+K")
        self.assertEqual(window.keyboard.shortcut_names(), ["Opt+Shift+K", "Opt+.", "Opt+,"])
        self.assertEqual(window.keyboard.shortcut_boxes[1].text(), "Opt+.")  # the others are as they were

    def test_everything_that_names_the_keys_follows_a_change_of_them(self):
        from PySide6.QtCore import Qt

        window = self.window
        box = window.keyboard.shortcut_boxes[0]

        box.click()
        self.press(box, Qt.Key_J, Qt.AltModifier, self.code("j"), "j")

        self.assertEqual(window.keyboard.spot_chips[0].toolTip(), "Opt+J: Clicks its spot, then goes on to the next step (press to change where)")
        self.assertIn("Opt+J", window.keyboard.shortcut_boxes[0].toolTip() + window.keyboard.step_rows[0].time.toolTip())  # the tooltip of the time: what runs when it is up
        self.assertIn("(Opt+J)", window.keyboard.step_rows[0].time.toolTip())  # what runs when the time is up: it is not an entry of a step

        window.keyboard.add_step()  # a step made after it knows them too

        self.assertIn("(Opt+J)", window.keyboard.step_rows[-1].time.toolTip())

        window.keyboard.open_spot(0)

        self.assertEqual(window.keyboard.spot_popover.title.text(), "Opt+J")

    def test_keys_with_no_modifier_are_refused_and_the_box_goes_on_waiting(self):
        from PySide6.QtCore import Qt

        window = self.window
        box = window.keyboard.shortcut_boxes[1]

        box.click()
        self.press(box, Qt.Key_K, 0, self.code("k"), "k")  # a key alone would fire as the person types anywhere

        self.assertTrue(box.recording)
        self.assertEqual(window.keyboard.shortcut_bindings[1], self.module.DEFAULT_BINDINGS[1])
        self.assertEqual(box.text(), "Press keys...")

    def test_keys_that_are_a_shortcut_already_are_refused_and_the_old_ones_stay(self):
        from PySide6.QtCore import Qt

        window = self.window
        box = window.keyboard.shortcut_boxes[0]

        box.click()
        self.press(box, Qt.Key_Period, Qt.AltModifier, self.code("."), ".")  # Opt+. is "Retry"

        self.assertTrue(box.recording)
        self.assertEqual(window.keyboard.shortcut_bindings, list(self.module.DEFAULT_BINDINGS))

        self.press(box, Qt.Key_L, Qt.AltModifier, self.code("l"), "l")  # and others do

        self.assertEqual(window.keyboard.shortcut_bindings[0].key, "l")

    def test_a_key_no_shortcut_may_use_is_refused(self):
        from PySide6.QtCore import Qt

        window = self.window
        box = window.keyboard.shortcut_boxes[0]

        box.click()
        self.press(box, Qt.Key_Space, Qt.AltModifier, 49, " ")  # space

        self.assertTrue(box.recording)
        self.assertEqual(window.keyboard.shortcut_bindings[0], self.module.DEFAULT_BINDINGS[0])

        self.press(box, Qt.Key_F1, Qt.AltModifier, 122, "")

        self.assertTrue(box.recording)

    def test_escape_gives_up_and_the_box_says_its_old_keys(self):
        from PySide6.QtCore import Qt

        window = self.window
        box = window.keyboard.shortcut_boxes[2]

        box.click()
        self.press(box, Qt.Key_Escape, 0, 53)

        self.assertFalse(box.recording)
        self.assertEqual(box.text(), "Opt+,")
        self.assertEqual(window.keyboard.shortcut_bindings, list(self.module.DEFAULT_BINDINGS))

    def test_a_click_elsewhere_gives_up(self):
        from PySide6.QtCore import QEvent, Qt
        from PySide6.QtGui import QFocusEvent
        from PySide6.QtWidgets import QApplication

        box = self.window.keyboard.shortcut_boxes[1]

        box.click()
        QApplication.sendEvent(box, QFocusEvent(QEvent.FocusOut, Qt.MouseFocusReason))

        self.assertFalse(box.recording)
        self.assertEqual(box.text(), "Opt+.")

    def test_a_modifier_alone_is_shown_and_waited_on(self):
        from PySide6.QtCore import Qt

        box = self.window.keyboard.shortcut_boxes[0]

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
        box = window.keyboard.shortcut_boxes[1]

        box.click()
        self.press(box, Qt.Key_Q, Qt.AltModifier, self.code("q"), "q")
        window.save_state()

        with open(self.state_file) as file:
            kept = json.load(file)["keys"]["shortcuts"]

        self.assertEqual(kept[1], {"mods": ["alt"], "key": "q"})

        again = self.make_window()

        self.assertEqual(again.keyboard.shortcut_names(), ["Opt+/", "Opt+Q", "Opt+,"])
        self.assertEqual([box.text() for box in again.keyboard.shortcut_boxes], ["Opt+/", "Opt+Q", "Opt+,"])

    def test_a_file_with_no_shortcuts_or_nonsense_in_their_place_has_the_three_of_a_first_run(self):
        for shortcuts in (None, "alt+/", [{"mods": [], "key": "/"}] * 3, [{"mods": ["alt"], "key": "/"}] * 3):  # none, no list, no modifier, all the same
            keyboard = {"steps": [{"key": "1", "entry": None, "time": "00:00"}]}

            if shortcuts is not None:
                keyboard["shortcuts"] = shortcuts

            with open(self.state_file, "w") as file:
                json.dump({"version": 1, "keys": keyboard}, file)

            self.assertEqual(self.make_window().keyboard.shortcut_names(), ["Opt+/", "Opt+.", "Opt+,"], shortcuts)

    def test_the_engine_is_given_the_keys_the_person_chose(self):
        from PySide6.QtCore import Qt

        window = self.window
        box = window.keyboard.shortcut_boxes[0]

        box.click()
        self.press(box, Qt.Key_K, Qt.ControlModifier | Qt.ShiftModifier, self.code("k"), "k")  # (a Mac's Command and Shift)

        mine = list(window.keyboard.shortcut_bindings)

        window.keyboard.set_rows([("a", None, "00:00")])
        window.keyboard.button.click()
        self.pump(1.4)

        self.assertTrue(self.looked_at)
        self.assertTrue(all(asked == mine for asked in self.looked_at))

        window.keyboard.button.click()

    def test_the_boxes_of_the_keys_are_off_while_the_keys_run_and_a_waiting_one_stops_waiting(self):
        window = self.window
        box = window.keyboard.shortcut_boxes[0]

        box.click()

        self.assertTrue(box.recording)

        window.set_inputs_enabled(False)

        self.assertFalse(box.recording)
        self.assertFalse(any(shortcut_box.isEnabled() for shortcut_box in window.keyboard.shortcut_boxes))

        window.set_inputs_enabled(True)

        self.assertTrue(all(shortcut_box.isEnabled() for shortcut_box in window.keyboard.shortcut_boxes))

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

    def test_each_row_offers_none_and_the_two_entries_that_click_and_not_next_step(self):
        row = self.window.keyboard.step_rows[0]

        self.assertEqual([row.entry.itemText(index) for index in range(row.entry.count())], ["none", "Retry", "Practice"])  # by what each does, not by its keys, and not "Done": that is what the time ends with

    def test_what_is_typed_and_saved_is_there_in_the_next_window(self):
        window = self.window

        window.tabs.setCurrentIndex(1)
        window.keyboard.set_rows([("a", 1, "01:30"), ("space", None, "00:00"), ("2", 2, "00:07")])
        window.keyboard.shortcut_positions[0] = (11, 22)
        window.keyboard.count_check.setChecked(True)
        window.mode_control.setCurrentIndex(1)  # Always; its change brings that mode's default time
        window.time_field.setText("250")
        window.position = (5, 6)
        window.click_check.setChecked(True)
        window.save_state()

        with open(self.state_file) as file:
            state = json.load(file)

        self.assertEqual(state["keys"]["positions"][0], [11, 22])
        self.assertEqual(state["keys"]["steps"], [{"key": "a", "entry": 1, "time": "01:30"}, {"key": "space", "entry": None, "time": "00:00"},
                                                  {"key": "2", "entry": 2, "time": "00:07"}])
        self.assertNotIn("step", state["keys"])  # a run always starts at the step on top, so there is no step to keep
        self.assertNotIn("phase_timers", state["keys"])
        self.assertNotIn("press", state["keys"])
        self.assertNotIn("then", state["keys"])  # the other key is the right arrow and is not kept

        again = self.make_window()

        self.assertEqual(again.tabs.currentIndex(), 1)
        self.assertEqual([step_row.values() for step_row in again.keyboard.step_rows], [("a", 1, "01:30"), ("space", None, "00:00"), ("2", 2, "00:07")])
        self.assertEqual(again.keyboard.shortcut_positions[0], (11, 22))
        self.assertTrue(again.keyboard.count_check.isChecked())
        self.assertEqual(again.mode_control.currentIndex(), 1)
        self.assertEqual(again.time_field.text(), "250")  # not the default of the mode
        self.assertEqual(again.position, (5, 6))
        self.assertTrue(again.click_check.isChecked())

    def test_a_step_a_file_has_starting_with_next_step_keeps_its_key_and_time_and_starts_with_none(self):
        with open(self.state_file, "w") as file:
            json.dump({"version": 1, "keys": {"steps": [{"key": "a", "entry": 0, "time": "01:30"}, {"key": "b", "entry": 1, "time": "00:10"}]}}, file)

        window = self.make_window()

        self.assertEqual([step_row.values() for step_row in window.keyboard.step_rows], [("a", None, "01:30"), ("b", 1, "00:10")])
        self.assertEqual(window.keyboard.step_rows[0].entry.currentText(), "none")

    def test_a_file_of_the_first_version_comes_back_as_four_steps(self):
        with open(self.state_file, "w") as file:
            json.dump({"version": 1, "keys": {"press": "3", "phase_timers": ["00:10", "00:05", "00:00", "00:20"], "press_delays": "0.4, 0.6"}}, file)  # (its delays are not read)

        window = self.make_window()

        self.assertEqual([step_row.values() for step_row in window.keyboard.step_rows],
                         [("1", 2, "00:10"), ("2", 1, "00:05"), ("3", 1, "00:00"), ("4", 1, "00:20")])
        self.assertEqual(window.keyboard.press_delays, "1.2, 1.4")

    def test_a_state_file_with_nonsense_in_it_starts_as_a_first_run(self):
        with open(self.state_file, "w") as file:
            json.dump({"version": 1, "keys": {"steps": [{"key": 9}], "step": 99, "positions": "no"}, "click": {"time": "x"}}, file)

        window = self.make_window()

        self.assertEqual([step_row.values() for step_row in window.keyboard.step_rows], [("1", None, "00:00"), ("2", None, "00:00")])
        self.assertEqual(window.time_field.text(), "00:00:10")
        self.assertEqual(window.keyboard.shortcut_positions, [None, None, None])

    # ----- the runs, driven through the system of the Mac with its calls recorded

    def right_arrow(self):
        return qt_app.parse_key(qt_app.DEFAULT_THEN)  # the code of the other key of every step (parse_key gives codes)

    def run_keys(self, seconds, rows=None):
        window = self.window

        window.keyboard.press_delays = "0.2"
        window.keyboard.then_delays = "0.3"
        window.keyboard.set_rows(rows or self.ROWS)

        window.keyboard.shortcut_positions = [SPOT, (250, 200), ENTRY_SPOT]
        window.keyboard.button.click()
        self.pump(seconds)

    def test_escape_leaves_the_saving_of_a_position_with_nothing_saved(self):
        window = self.window

        window.keyboard.open_spot(1)
        window.keyboard.spot_popover.pick.click()
        self.pump(0.2)

        self.assertTrue(window.capturing)

        self.escape["down"] = True
        self.pump(0.2)
        self.escape["down"] = False
        self.pointer.update(x=float(SPOT[0]), y=float(SPOT[1]), down=True)  # a click after it is nobody's
        self.pump(0.2)

        self.assertFalse(window.capturing)
        self.assertEqual(window.keyboard.shortcut_positions, [None, None, None])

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

    def test_the_keys_run_the_steps_and_the_list_moves_on_by_itself(self):
        window = self.window

        self.run_keys(4.0)  # the engine's own delay of 1 s, then "1" and the right arrow; step 1 is left 2 s after the first look, and step 2 presses "2"

        self.assertEqual(self.pressed[:2], [KEY_CODES["1"], self.right_arrow()])
        self.assertIn((*ENTRY_SPOT, 1, 0), self.clicked)  # the entry of step 1, Opt+, : a second after it began, with no modifier on the click
        self.assertIn(KEY_CODES["2"], self.pressed)  # Opt+/ went on to step 2 at about 3 s from Start
        self.assertEqual(window.keyboard.button.text(), "Cancel (ESC)")
        self.assertFalse(window.keyboard.step_rows[0].key.isEnabled())  # the list is not edited while it runs
        self.assertFalse(window.keyboard.add_button.isEnabled())

        window.keyboard.button.click()

        self.assertEqual(window.keyboard.button.text(), "Start Auto")
        self.assertTrue(window.keyboard.step_rows[0].key.isEnabled())
        self.assertTrue(window.keyboard.add_button.isEnabled())

    def test_refresh_while_the_keys_run_goes_back_to_the_first_step(self):
        window = self.window

        self.run_keys(4.2, rows=self.ROWS)  # step 2 is under way by now: its key, 2, is what is pressed

        self.assertIn(KEY_CODES["2"], self.pressed)

        before = len(self.pressed)

        window.keyboard.reset_button.click()
        self.pump(1.5)

        self.assertEqual(self.pressed[before:][:1], [KEY_CODES["1"]])  # the round begins again with the key of the first step

        window.keyboard.button.click()

    def test_the_other_key_of_an_old_settings_file_is_not_read_and_the_right_arrow_is_pressed(self):
        with open(self.state_file, "w") as file:
            json.dump({"version": 1, "keys": {"then": "tab", "then_delays": "0.3"}}, file)

        self.window = self.make_window()

        self.window.keyboard.then_delays = "0.3"  # (shortened for the test; the file's "0.3" is not what is used)
        self.window.keyboard.set_rows([("1", None, "00:00")])
        self.window.keyboard.press_delays = "0.2"
        self.window.keyboard.button.click()
        self.pump(1.8)

        self.assertEqual(self.pressed[:2], [KEY_CODES["1"], self.right_arrow()])  # not Tab

        self.window.keyboard.button.click()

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
        self.assertFalse(window.keyboard.camera_check.isVisible())

    def test_the_names_of_the_shortcuts_are_option_on_a_mac_and_alt_on_windows(self):
        self.assertEqual(qt_app.SHORTCUT_NAMES, ["Opt+/", "Opt+.", "Opt+,"])  # this is a Mac; the names are made once, from the system the module is loaded on
        self.assertEqual(["Alt+" + name[4:] for name in qt_app.SHORTCUT_NAMES], ["Alt+/", "Alt+.", "Alt+,"])


if __name__ == "__main__":
    unittest.main()
