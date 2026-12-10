"""Tests for the Pointer tab of Auto GPLX (qt_app.py): its steps click a position over and over, for the places that do not take keys.

The tab is built from the same parts as the Keyboard tab (the list, the actions, the extensions, the orange step, what is kept), so those are
tested here for what is its own: the columns of its rows, its positions, its own actions and state, and the run of the real engine in its thread with the
clicks of macOS recorded (see window_harness.py). They run on a Mac, drawn off screen, and are skipped where there is none.
"""

from pathlib import Path
import json
import sys
import time
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))

from window_harness import AVAILABLE, MacWindowCase  # noqa: E402

if AVAILABLE:
    import qt_app
    from PySide6.QtWidgets import QLabel, QLineEdit, QPushButton
    from key_sequence import Binding, KEY_CODES

A, B, C = (300, 200), (400, 250), (500, 300)  # where the steps of a list click
DONE, RETRY, PRACTICE = (11, 12), (21, 22), (31, 32)  # where the three actions click
FAST = "0.2"  # the delay of a click in these runs, in place of the 1.2 and 1.4 s of the app


@unittest.skipUnless(AVAILABLE, "needs a Mac with PyObjC and PySide6")
class PointerTabTest(MacWindowCase):
    module = qt_app if AVAILABLE else None

    def setUp(self):
        super().setUp()

        self.tab = self.window.pointer

        self.window.tabs.setCurrentIndex(2)
        self.pump(0.3)

    def rows(self, *rows):
        """Put a list in the tab, and go fast."""
        self.tab.set_rows(rows)

        self.tab.press_delays = FAST

        self.pump(0.3)

    def marked(self):
        """The numbers (1 is the first) of the steps that are orange."""
        return [number for number, step_row in enumerate(self.tab.step_rows, 1) if self.orange_pixels(self.window, step_row.number) > 5]

    def start(self):
        self.tab.button.click()
        self.pump(0.2)

    def stop(self):
        if self.window.cancel is not None:
            self.tab.button.click()
            self.pump(0.2)

    def clicks_at(self, spot):
        return [click for click in self.clicked if click[:2] == spot]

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

    # ----- the tab

    def test_there_are_three_tabs_click_keyboard_and_pointer_in_that_order(self):
        tabs = self.window.tabs

        self.assertEqual([tabs.tabText(index) for index in range(tabs.count())], ["Click", "Keyboard", "Pointer"])
        self.assertIs(tabs.widget(2), self.tab)

    def test_the_heading_says_pointers_with_add_at_the_other_end_where_the_keyboard_tab_has_it(self):
        window = self.window
        heading = [label for label in self.tab.findChildren(QLabel) if label.text() == "Pointers"]

        self.assertEqual(len(heading), 1)
        self.assertEqual(self.tab.add_button.text(), "+ Add")
        self.assertLess(self.centre_of(window, heading[0]), self.centre_of(window, self.tab.add_button))

        right = self.centre_of(window, self.tab.add_button) + self.tab.add_button.width() // 2

        window.tabs.setCurrentIndex(1)
        self.pump(0.3)

        self.assertEqual(self.centre_of(window, window.keyboard.add_button) + window.keyboard.add_button.width() // 2, right)

    def test_the_titles_are_step_action_position_and_times_each_over_its_box(self):
        window = self.window
        first = self.tab.step_rows[0]
        boxes = [first.number, first.entry, first.where, first.cell]

        self.assertEqual([title.text() for title in self.tab.step_headings], ["Step", "Action", "Position", "Times"])

        for title, box in zip(self.tab.step_headings, boxes):
            left = title.mapTo(window, title.rect().topLeft()).x()

            self.assertEqual(left, box.mapTo(window, box.rect().topLeft()).x(), title.text())  # the word begins where its box does

        for title_box, box in zip(self.tab.step_title_boxes, boxes):
            self.assertEqual(title_box.width(), box.width(), title_box)  # and the title is as wide as the box it is over

    def test_the_arrow_is_beside_step_and_there_is_none_for_the_times_nor_anywhere_else_in_the_tab(self):
        window = self.window
        step = self.tab.step_headings[0]

        self.assertLess(self.centre_of(window, step), self.centre_of(window, self.tab.reset_button))
        self.assertLess(abs(self.top_of(window, self.tab.reset_button) + self.tab.reset_button.height() // 2 - (self.top_of(window, step) + step.height() // 2)), 6)
        self.assertIsNone(self.tab.zero_button)  # the times are not put back to anything: the clicks made are counted again by the arrow at Step

        from PySide6.QtWidgets import QToolButton

        self.assertEqual({button for button in self.tab.findChildren(QToolButton) if button.text() == "↻"}, {self.tab.reset_button})

    def test_a_row_has_its_number_action_position_times_and_x_in_that_order_on_one_line_and_apart(self):
        window = self.window
        row = self.tab.step_rows[0]
        boxes = [row.number, row.entry, row.where, row.cell, row.remove]
        lefts = [box.mapTo(window, box.rect().topLeft()).x() for box in boxes]
        rights = [left + box.width() for left, box in zip(lefts, boxes)]
        middles = [self.top_of(window, box) + box.height() // 2 for box in boxes]

        self.assertEqual(lefts, sorted(lefts))
        self.assertTrue(all(later - earlier >= 3 for earlier, later in zip(rights, lefts[1:])), (lefts, rights))
        self.assertLessEqual(max(middles) - min(middles), 2)
        self.assertEqual(row.remove.text(), "x")  # the last box of the row

    def test_the_steps_are_not_moved_so_the_rows_have_no_grip_and_the_keyboard_tab_still_has_it(self):
        from qt_app import DragHandle

        self.rows((A, None, "0"), (B, None, "0"), (C, None, "0"))

        self.assertEqual(self.tab.findChildren(DragHandle), [])  # no grip, no icon of a menu, anywhere in the tab
        self.assertTrue(all(row.handle is None and not row.movable for row in self.tab.step_rows))
        self.assertTrue(all(isinstance(row.handle, DragHandle) and row.movable for row in self.window.keyboard.step_rows))  # (the Keyboard tab is as it was)

    def test_a_row_is_no_wider_than_the_tab_and_the_longest_position_fits_its_box(self):
        row = self.tab.step_rows[0]

        row.set_position((-1920, -1080))

        self.assertLessEqual(row.sizeHint().width(), self.tab.layout().contentsRect().width())
        self.assertLess(row.where.fontMetrics().horizontalAdvance(row.where.text()) + 16, row.where.width())

    def test_the_number_is_only_read_and_never_typed(self):
        row = self.tab.step_rows[0]

        self.assertIsInstance(row.number, QLabel)
        self.assertNotIsInstance(row.number, QLineEdit)
        self.assertNotIn(row.number, row.inputs())

    # ----- the list

    def test_it_begins_with_two_steps_that_have_no_position_and_start_says_what_is_missing(self):
        self.assertEqual([row.values() for row in self.tab.step_rows], [(None, None, "0"), (None, None, "0")])
        self.assertEqual([row.number.text() for row in self.tab.step_rows], ["1", "2"])
        self.assertEqual([row.where.text() for row in self.tab.step_rows], ["X=0, Y=0"] * 2)  # the numbers are there, as with the actions
        self.assertFalse(self.tab.button.isEnabled())
        self.assertEqual(self.tab.button.toolTip(), "Step 1 position: press its Position and set where it clicks")

    def test_start_is_there_when_every_step_has_a_position_and_a_time_that_is_right(self):
        self.tab.step_rows[0].set_position(A)

        self.assertFalse(self.tab.button.isEnabled())
        self.assertTrue(self.tab.button.toolTip().startswith("Step 2 position"))

        self.tab.step_rows[1].set_position(B)

        self.assertTrue(self.tab.button.isEnabled())

        self.tab.step_rows[1].times.setText("1000")

        self.assertFalse(self.tab.button.isEnabled())
        self.assertTrue(self.tab.button.toolTip().startswith("Step 2 times:"))

        self.tab.step_rows[1].times.setText("999")

        self.assertTrue(self.tab.button.isEnabled())

    def test_the_keyboard_tab_is_not_stopped_by_what_is_missing_here(self):
        self.assertFalse(self.tab.button.isEnabled())
        self.assertTrue(self.window.keyboard.button.isEnabled())

    def test_add_puts_a_step_with_no_position_at_the_end_and_the_numbers_follow_the_places(self):
        self.rows((A, None, "0"), (B, 1, "5"))
        self.tab.add_button.click()
        self.pump(0.2)

        self.assertEqual([row.values() for row in self.tab.step_rows], [(A, None, "0"), (B, 1, "5"), (None, None, "0")])
        self.assertEqual([row.number.text() for row in self.tab.step_rows], ["1", "2", "3"])

    def test_taking_a_step_out_renumbers_and_the_last_one_cannot_be_taken(self):
        self.rows((A, None, "0"), (B, None, "0"), (C, None, "0"))
        self.tab.remove_step(self.tab.step_rows[0])
        self.pump(0.2)

        self.assertEqual([(row.number.text(), row.position) for row in self.tab.step_rows], [("1", B), ("2", C)])

        self.tab.remove_step(self.tab.step_rows[0])
        self.tab.remove_step(self.tab.step_rows[0])  # the last one stays

        self.assertEqual(len(self.tab.step_rows), 1)
        self.assertFalse(self.tab.step_rows[0].remove.isEnabled())

    def test_no_more_steps_than_the_limit(self):
        for _ in range(qt_app.MAX_STEPS + 3):
            self.tab.add_step()

        self.assertEqual(len(self.tab.step_rows), qt_app.MAX_STEPS)
        self.assertFalse(self.tab.add_button.isEnabled())

    def test_the_action_of_a_step_is_none_retry_or_practice_and_never_done(self):
        combo = self.tab.step_rows[0].entry

        self.assertEqual([combo.itemText(index) for index in range(combo.count())], ["none", "Retry", "Practice"])

    # ----- positions

    def test_the_box_of_position_opens_the_popover_for_that_step_with_nobody_to_say_it_is_used_by(self):
        self.rows((A, None, "0"), (None, None, "0"))
        self.tab.step_rows[1].where.click()
        self.pump(0.2)

        popover = self.tab.spot_popover

        self.assertTrue(popover.isVisible())
        self.assertEqual(popover.title.text(), "Step 2")
        self.assertEqual((popover.x_field.text(), popover.y_field.text()), ("", ""))
        self.assertTrue(popover.users.isHidden())

        popover.close()
        self.tab.step_rows[0].where.click()
        self.pump(0.2)

        self.assertEqual((popover.title.text(), popover.x_field.text(), popover.y_field.text()), ("Step 1", "300", "200"))

    def test_what_is_typed_in_the_popover_is_the_position_of_that_step_and_nothing_else(self):
        self.rows((A, None, "0"), (B, None, "0"))
        self.tab.step_rows[1].where.click()

        popover = self.tab.spot_popover

        for edit, text in ((popover.x_field, "640"), (popover.y_field, "360")):
            edit.setText(text)
            edit.textEdited.emit(text)

        self.assertEqual([row.position for row in self.tab.step_rows], [A, (640, 360)])
        self.assertEqual(self.tab.step_rows[1].where.text(), "X=640, Y=360")
        self.assertEqual(self.tab.shortcut_positions, [None, None, None])  # not an action

    def test_clear_leaves_a_step_with_no_position_and_start_is_off_again(self):
        self.rows((A, None, "0"), (B, None, "0"))
        self.assertTrue(self.tab.button.isEnabled())

        self.tab.step_rows[0].where.click()
        self.tab.spot_popover.clear.click()

        self.assertIsNone(self.tab.step_rows[0].position)
        self.assertEqual(self.tab.step_rows[0].where.text(), "X=0, Y=0")
        self.assertFalse(self.tab.button.isEnabled())

    def test_pick_on_screen_saves_where_the_next_click_is_for_that_step(self):
        window = self.window

        self.rows((A, None, "0"), (B, None, "0"))
        self.tab.step_rows[1].where.click()
        self.tab.spot_popover.pick.click()

        self.assertTrue(window.capturing)

        self.pointer.update(x=777.0, y=555.0, down=False)
        window.poll_capture()
        self.pointer["down"] = True
        window.poll_capture()

        self.assertFalse(window.capturing)
        self.assertEqual([row.position for row in self.tab.step_rows], [A, (777, 555)])
        self.assertEqual(self.tab.step_rows[1].where.text(), "X=777, Y=555")

    def test_picking_for_an_action_of_this_tab_saves_it_for_this_tab_only(self):
        window = self.window

        self.tab.spot_chips[1].click()
        self.tab.spot_popover.pick.click()
        self.pointer.update(x=40.0, y=50.0, down=False)
        window.poll_capture()
        self.pointer["down"] = True
        window.poll_capture()

        self.assertEqual(self.tab.shortcut_positions, [None, (40, 50), None])
        self.assertEqual(window.keyboard.shortcut_positions, [None, None, None])

    # ----- the actions

    def test_the_actions_are_the_three_of_the_keyboard_tab_with_the_same_columns(self):
        self.assertEqual([title.text() for title in self.tab.click_headings], ["Action", "Shortcut", "Position"])
        self.assertEqual([box.text() for box in self.tab.role_boxes], ["Done", "Retry", "Practice"])
        self.assertEqual([box.text() for box in self.tab.shortcut_boxes], ["Opt+/", "Opt+.", "Opt+,"])
        self.assertEqual([chip.text() for chip in self.tab.spot_chips], ["X=0, Y=0"] * 3)
        self.assertEqual([label.text() for label in self.tab.findChildren(QLabel) if label.text() == "Actions"], ["Actions"])

    def test_the_actions_are_its_own_and_not_the_keyboard_tabs(self):
        window = self.window

        self.tab.shortcut_positions[1] = RETRY
        self.tab.shortcut_recorded(2, Binding(frozenset({"ctrl", "alt"}), "k"))
        self.tab.refresh_spots()

        self.assertEqual(self.tab.shortcut_boxes[2].text(), "Ctrl+Opt+K")
        self.assertEqual(window.keyboard.shortcut_boxes[2].text(), "Opt+,")
        self.assertEqual(window.keyboard.shortcut_positions, [None, None, None])
        self.assertEqual(window.keyboard.spot_chips[1].text(), "X=0, Y=0")

    def test_a_step_that_starts_with_an_action_that_has_no_position_is_warned_about(self):
        self.rows((A, 1, "0"), (B, 1, "0"))

        self.assertEqual(self.tab.spot_warnings[1].text(), "⚠ steps 1 and 2 use it")
        self.assertFalse(self.tab.spot_warnings[1].isHidden())
        self.assertTrue(window_warning_is_not_on_keyboard(self.window))

    def test_the_popover_of_an_action_says_who_uses_it(self):
        self.rows((A, 1, "0"), (B, None, "0"))
        self.tab.open_spot(1)

        self.assertEqual(self.tab.spot_popover.users.text(), "Used by: step 1 (on start)")
        self.assertFalse(self.tab.spot_popover.users.isHidden())

    # ----- the extensions

    def test_the_extensions_are_count_and_camera_and_count_is_of_clicks(self):
        self.assertEqual(self.tab.count_check.text(), "Count")
        self.assertEqual(self.tab.count_check.toolTip(), "Say aloud how many times it has clicked")
        self.assertEqual(self.window.keyboard.count_check.toolTip(), "Say aloud how many times the right arrow has been pressed")
        self.assertEqual(self.tab.camera_check.text(), "Camera")

    def test_camera_is_one_setting_on_every_tab(self):
        window = self.window

        self.tab.camera_check.setChecked(False)

        self.assertFalse(window.camera_check.isChecked())
        self.assertFalse(window.keyboard.camera_check.isChecked())
        self.assertFalse(window.camera_kept)

        window.keyboard.camera_check.setChecked(True)

        self.assertTrue(self.tab.camera_check.isChecked())

    # ----- the run

    def test_the_run_clicks_the_position_of_the_step_again_and_again_with_the_right_arrow_between(self):
        self.rows((A, None, "0"), (B, None, "0"))
        self.start()

        self.assertTrue(self.wait_for(lambda: len(self.clicks_at(A)) >= 3, 6))

        self.stop()

        self.assertTrue(self.pressed)  # the right arrow, and no other key
        self.assertEqual(set(self.pressed), {KEY_CODES["right"]})
        self.assertEqual({click[:2] for click in self.clicked}, {A})  # only the first step, which has no time to end
        self.assertTrue(all(click[2:] == (1, 0) for click in self.clicked))  # one click, with no modifier key

        gaps = [later - earlier for earlier, later in zip(self.click_times, self.click_times[1:])]

        self.assertTrue(all(0.3 < gap < 0.8 for gap in gaps), gaps)  # two delays of 0.2 s apart: the arrow is between

    def test_the_delays_of_the_app_are_1_3_1_6_and_1_9_seconds_for_everything_here_and_the_keyboard_tab_keeps_its_own(self):
        self.assertEqual(self.tab.press_delays, "1.3, 1.6, 1.9")
        self.assertEqual(self.window.keyboard.press_delays, "1.2, 1.4")

    def test_the_app_hides_while_it_runs_and_comes_back_and_the_system_is_told_it_is_busy(self):
        self.rows((A, None, "0"), (B, None, "0"))
        self.start()

        self.assertEqual(self.hidden, ["hide"])
        self.assertEqual(self.awake, [("keep", "Clicking positions")])

        self.stop()

        self.assertEqual(self.hidden, ["hide", "show"])
        self.assertEqual(self.awake[-1], "let")

    def test_when_the_clicks_of_a_step_are_made_the_next_step_clicks_its_own_position(self):
        self.rows((A, None, "2"), (B, None, "0"))
        self.start()

        self.assertTrue(self.wait_for(lambda: bool(self.clicks_at(B)), 6))
        self.assertEqual(len(self.clicks_at(A)), 2)  # as many as it was asked, and no more, before the next step began

        self.assertEqual(self.marked(), [2])

        self.stop()

    def test_the_right_arrow_is_pressed_after_each_click_of_the_position_a_delay_later_and_the_next_click_a_delay_after_it(self):
        self.rows((A, None, "0"), (B, None, "0"))
        self.start()

        self.assertTrue(self.wait_for(lambda: len(self.clicked) >= 3 and len(self.pressed) >= 2, 8))
        self.stop()

        events = sorted([(time_, "click") for time_ in self.click_times] + [(time_, "key") for time_ in self.press_times])
        kinds = [kind for _time, kind in events]

        self.assertEqual(kinds[:4], ["click", "key", "click", "key"])  # strictly one after the other: click, arrow, click, arrow...
        self.assertEqual(set(self.pressed), {KEY_CODES["right"]})

        gaps = [later[0] - earlier[0] for earlier, later in zip(events, events[1:])]

        self.assertTrue(all(gap >= 0.15 for gap in gaps), gaps)  # each counted from the one before: never closer than a delay (0.2 s here)

    def test_the_action_is_clicked_first_a_second_after_start_and_the_position_is_counted_only_after_it(self):
        self.tab.shortcut_positions[:] = [DONE, RETRY, PRACTICE]
        self.rows((A, 2, "0"), (B, None, "0"))

        started = time.monotonic()

        self.start()

        self.assertTrue(self.wait_for(lambda: len(self.clicked) >= 3, 6))
        self.stop()

        self.assertEqual([click[:2] for click in self.clicked[:3]], [PRACTICE, A, A])  # Practice first, and only then the position, again and again
        self.assertGreater(self.click_times[0] - started, 0.95)  # a second after Start (the one the app waits to step aside: the delay of 0.2 s is part of it)
        self.assertLess(self.click_times[0] - started, 1.2)  # and not that second and the delay
        self.assertGreaterEqual(self.click_times[1] - self.click_times[0], 0.15)  # the delay of the position is counted from the action: nothing is counted before it
        self.assertGreaterEqual(self.click_times[2] - self.click_times[1], 0.15)

    def test_when_the_clicks_are_made_and_the_arrow_pressed_done_is_clicked_a_delay_later_and_then_the_next_step_waits_a_delay_for_its_action(self):
        self.tab.shortcut_positions[:] = [DONE, RETRY, PRACTICE]
        self.rows((A, None, "1"), (B, 1, "0"))
        self.start()

        self.assertTrue(self.wait_for(lambda: bool(self.clicks_at(RETRY)), 9))
        self.stop()

        done = [time_ for click, time_ in zip(self.clicked, self.click_times) if click[:2] == DONE]
        retry = [time_ for click, time_ in zip(self.clicked, self.click_times) if click[:2] == RETRY]
        positions_of_a = [time_ for click, time_ in zip(self.clicked, self.click_times) if click[:2] == A]

        last_arrow = max(time_ for time_ in self.press_times if time_ < done[0])

        self.assertEqual(len(done), 1)
        self.assertGreaterEqual(last_arrow - positions_of_a[-1], 0.15)  # the arrow of the last click, a delay after it
        self.assertGreaterEqual(done[0] - last_arrow, 0.15)  # and Done a delay after the arrow, with nothing between
        self.assertGreaterEqual(retry[0] - done[0], 0.15)  # and a delay to the action of the next step
        self.assertEqual([click[:2] for click in self.clicked if click[:2] in (A, B)][-1], A)  # (the position of the next step is only counted after Retry)

    def test_the_tooltips_say_the_delays_here_and_the_keyboard_tab_says_none(self):
        self.assertIn("1.3, 1.6 or 1.9 s later, picked at random, Done runs", self.tab.step_rows[0].times.toolTip())
        self.assertIn("1.3, 1.6 or 1.9 s after this step begins", self.tab.step_rows[0].entry.toolTip())
        self.assertNotIn("later", self.window.keyboard.step_rows[0].time.toolTip())

    def test_after_the_last_step_it_is_the_first_again(self):
        self.rows((A, None, "0"), (B, None, "0"))
        self.start()
        self.pump(1.2)
        self.hold_shortcut_by_hand(0)

        self.assertTrue(self.wait_for(lambda: bool(self.clicks_at(B)), 4))

        self.hold_shortcut_by_hand(0)
        self.clicked.clear()

        self.assertTrue(self.wait_for(lambda: bool(self.clicks_at(A)), 4))
        self.assertEqual(self.marked(), [1])

        self.stop()

    def test_the_action_of_a_step_clicks_the_position_of_that_action_of_this_tab_a_second_after_it_begins(self):
        self.tab.shortcut_positions[:] = [DONE, RETRY, PRACTICE]
        self.window.keyboard.shortcut_positions[:] = [(1, 1), (2, 2), (3, 3)]  # (what the other tab has is not what this one clicks)
        self.rows((A, 1, "0"), (B, None, "0"))
        self.start()

        self.assertTrue(self.wait_for(lambda: bool(self.clicks_at(RETRY)), 4))
        self.stop()

        self.assertEqual(len(self.clicks_at(RETRY)), 1)
        self.assertEqual([click for click in self.clicked if click[:2] in ((1, 1), (2, 2), (3, 3))], [])

    def test_a_shortcut_held_by_hand_clicks_the_action_of_this_tab(self):
        self.tab.shortcut_positions[:] = [DONE, RETRY, PRACTICE]
        self.window.keyboard.shortcut_positions[:] = [(1, 1), (2, 2), (3, 3)]
        self.rows((A, None, "0"), (B, None, "0"))
        self.start()
        self.pump(1.2)
        self.hold_shortcut_by_hand(2)  # Practice

        self.assertTrue(self.clicks_at(PRACTICE))
        self.assertEqual(self.marked(), [1])  # it did not move on: only Done does

        self.hold_shortcut_by_hand(0)

        self.assertTrue(self.wait_for(lambda: self.marked() == [2], 3))
        self.assertTrue(self.clicks_at(DONE))
        self.assertEqual([click for click in self.clicked if click[:2] in ((1, 1), (2, 2), (3, 3))], [])

        self.stop()

    def test_the_engine_looks_for_the_shortcuts_of_this_tab(self):
        self.tab.shortcut_recorded(1, Binding(frozenset({"ctrl", "shift"}), "j"))
        self.rows((A, None, "0"), (B, None, "0"))
        self.start()
        self.pump(1.3)
        self.stop()

        self.assertTrue(self.looked_at)
        self.assertEqual(self.looked_at[-1], self.tab.shortcut_bindings)
        self.assertNotEqual(self.looked_at[-1], self.window.keyboard.shortcut_bindings)

    def test_the_count_is_of_clicks_and_said_when_the_extension_is_on(self):
        self.rows((A, None, "0"), (B, None, "0"))
        self.tab.count_check.setChecked(True)
        self.start()

        self.assertTrue(self.wait_for(lambda: any(isinstance(heard, tuple) for heard in self.sounds.heard), 6))
        self.stop()

        said = [heard[1] for heard in self.sounds.heard if isinstance(heard, tuple)]

        self.assertIn(said[0], ("two", "three", "four", "five"))  # the count is said after two to five clicks

    def test_nothing_is_said_when_the_extension_is_off(self):
        self.rows((A, None, "0"), (B, None, "0"))
        self.start()
        self.pump(1.8)
        self.stop()

        self.assertEqual([heard for heard in self.sounds.heard if isinstance(heard, tuple)], [])

    def test_while_it_runs_the_inputs_are_off_the_button_is_cancel_and_the_other_tabs_cannot_start(self):
        window = self.window

        window.position = (5, 5)  # (the Click tab can start, so that it is its being off during the run that is looked at)
        window.refresh_start()

        self.assertTrue(window.start_button.isEnabled())

        self.rows((A, 1, "5"), (B, None, "0"))
        self.start()

        self.assertEqual(self.tab.button.text(), "Cancel (ESC)")
        self.assertTrue(self.tab.button.isEnabled())

        for row in self.tab.step_rows:
            self.assertFalse(any(widget.isEnabled() for widget in (row.entry, row.where, row.times, row.remove)))

        self.assertFalse(any(widget.isEnabled() for widget in (self.tab.add_button, self.tab.count_check, *self.tab.spot_chips, *self.tab.shortcut_boxes)))
        self.assertTrue(self.tab.reset_button.isEnabled())  # it works while the run goes on
        self.assertFalse(window.tabs.tabBar().isEnabled())
        self.assertFalse(window.keyboard.button.isEnabled())
        self.assertFalse(window.start_button.isEnabled())

        window.keyboard.start_clicked()  # (they cannot be pressed, and if they were they would neither start nor stop anything)
        window.start_clicked()

        self.assertIs(window.running, self.tab)
        self.assertIsNone(window.keyboard.cycle)
        self.assertEqual(self.tab.button.text(), "Cancel (ESC)")
        self.assertIsNotNone(window.cancel)
        self.assertFalse(window.cancel.is_set())

        self.stop()

        self.assertTrue(window.tabs.tabBar().isEnabled())
        self.assertEqual(self.tab.button.text(), "Start Auto")
        self.assertTrue(window.keyboard.button.isEnabled())
        self.assertTrue(window.start_button.isEnabled())

        for row in self.tab.step_rows:
            self.assertTrue(all(widget.isEnabled() for widget in (row.entry, row.where, row.times, row.remove)))

    def test_the_keyboard_tab_cannot_be_cancelled_by_this_one_nor_the_other_way_round(self):
        window = self.window

        self.rows((A, None, "0"), (B, None, "0"))
        window.keyboard.press_delays = FAST
        window.keyboard.then_delays = FAST
        window.tabs.setCurrentIndex(1)
        window.keyboard.button.click()
        self.pump(0.3)

        self.assertIs(window.running, window.keyboard)

        self.tab.start_clicked()  # nothing: it is another tab that runs

        self.assertIs(window.running, window.keyboard)
        self.assertIsNone(self.tab.cycle)
        self.assertFalse(self.tab.button.isEnabled())
        self.assertFalse(window.cancel.is_set())

        window.keyboard.button.click()
        self.pump(0.2)

        self.assertIsNone(window.running)

    def test_escape_stops_the_run(self):
        self.rows((A, None, "0"), (B, None, "0"))
        self.start()
        self.pump(0.3)

        self.escape["down"] = True

        self.assertTrue(self.wait_for(lambda: self.window.cancel is None, 3))

        self.escape["down"] = False

        self.assertEqual(self.tab.button.text(), "Start Auto")

    # ----- the step under way

    def test_the_number_of_the_step_on_top_is_orange_before_anything_runs_and_only_that_one(self):
        self.rows((A, None, "0"), (B, None, "0"), (C, None, "0"))

        self.assertEqual(self.marked(), [1])

    def test_the_orange_is_only_the_number_and_nothing_else_of_the_row(self):
        self.rows((A, None, "0"), (B, None, "0"))
        self.start()

        row = self.tab.step_rows[0]

        for widget in (row.entry, row.where, row.times, row.remove):
            self.assertEqual(self.orange_pixels(self.window, widget), 0)

        self.assertEqual(self.marked(), [1])  # also while the list cannot be edited

        self.stop()

    def test_the_orange_moves_with_done_and_goes_round_and_round(self):
        self.rows((A, None, "0"), (B, None, "0"), (C, None, "0"))
        self.start()
        self.pump(1.2)

        seen = []

        for _ in range(4):
            self.hold_shortcut_by_hand(0)
            self.assertTrue(self.wait_for(lambda: len(self.marked()) == 1, 3))
            seen.append(self.marked()[0])

        self.assertEqual(seen, [2, 3, 1, 2])

        self.stop()

    def test_when_it_stops_the_orange_stays_where_it_was_and_the_next_run_begins_there(self):
        self.rows((A, None, "0"), (B, None, "0"), (C, None, "0"))
        self.start()
        self.pump(1.2)
        self.hold_shortcut_by_hand(0)
        self.assertTrue(self.wait_for(lambda: self.marked() == [2], 3))
        self.stop()

        self.assertEqual(self.marked(), [2])
        self.assertEqual(self.tab.current_step, 1)

        self.clicked.clear()
        self.start()

        self.assertTrue(self.wait_for(lambda: bool(self.clicked), 4))
        self.assertEqual(self.clicked[0][:2], B)  # the second step, where it stopped

        self.stop()

    def test_a_move_the_engine_made_and_whose_word_had_not_come_is_where_the_next_run_begins(self):
        self.rows((A, None, "0"), (B, None, "0"), (C, None, "0"))
        self.start()
        self.pump(0.3)

        self.tab.cycle.advance()  # the engine moved on, and the window has not been told yet (the word is on its way)
        self.stop()

        self.assertEqual(self.tab.current_step, 1)
        self.assertEqual(self.marked(), [2])

        self.window.step_shown.emit(2)  # and it arrives after the stop: late, not taken
        self.pump(0.2)

        self.assertEqual(self.marked(), [2])

    def test_the_arrow_at_step_goes_back_to_the_first_step_also_while_it_runs(self):
        self.rows((A, None, "0"), (B, None, "0"), (C, None, "0"))
        self.start()
        self.pump(1.2)
        self.hold_shortcut_by_hand(0)
        self.assertTrue(self.wait_for(lambda: self.marked() == [2], 3))

        self.tab.reset_button.click()

        self.assertTrue(self.wait_for(lambda: self.marked() == [1], 3))

        self.stop()

        self.assertEqual(self.tab.current_step, 0)

    def test_the_arrow_at_step_when_nothing_runs_puts_the_orange_on_the_first_and_saves_it(self):
        self.rows((A, None, "0"), (B, None, "0"))
        self.tab.current_step = 1
        self.tab.apply_marks()

        self.assertEqual(self.marked(), [2])

        self.tab.reset_button.click()

        self.assertEqual(self.marked(), [1])
        self.assertEqual(self.tab.current_step, 0)

    def test_taking_out_a_step_starts_everything_over_from_the_first(self):
        self.rows((A, None, "0"), (B, None, "0"), (C, None, "0"))
        self.tab.current_step = 2
        self.tab.apply_marks()

        self.tab.remove_step(self.tab.step_rows[1])

        self.assertEqual(self.tab.current_step, 0)
        self.assertEqual(self.marked(), [1])

    def test_adding_a_step_changes_nothing_of_where_the_run_is(self):
        self.rows((A, None, "0"), (B, None, "0"))
        self.tab.current_step = 1
        self.tab.add_button.click()

        self.assertEqual(self.tab.current_step, 1)

    def test_the_run_of_this_tab_does_not_move_the_step_of_the_keyboard_tab(self):
        self.window.keyboard.current_step = 1
        self.rows((A, None, "0"), (B, None, "0"))
        self.start()
        self.pump(1.2)
        self.hold_shortcut_by_hand(0)
        self.pump(0.3)
        self.stop()

        self.assertEqual(self.window.keyboard.current_step, 1)
        self.assertIsNone(self.window.keyboard.cycle)

    # ----- the clicks made, before the number to make

    def test_each_row_says_the_clicks_made_in_the_box_before_the_number_to_make_and_the_first_is_not_typed(self):
        window = self.window
        self.rows((A, None, "100"), (B, 1, "7"))

        for row, wanted in zip(self.tab.step_rows, ("100", "7")):
            self.assertEqual(row.made.text(), "0 /")
            self.assertEqual(row.times.text(), wanted)
            self.assertIsInstance(row.made, QLabel)
            self.assertNotIsInstance(row.made, QLineEdit)
            self.assertIs(row.made.parent(), row.times)  # in the same box as the number to make
            self.assertIs(row.cell, row.times)
            self.assertNotIn(row.made, row.inputs())

            self.assertGreaterEqual(row.times.textMargins().left(), row.made.width())  # what is typed begins after it
            self.assertLessEqual(abs(row.made.y() + row.made.height() // 2 - row.times.height() // 2), 2)  # and it is level with it

    def test_the_clicks_made_begin_at_the_same_place_in_every_row_whatever_the_number_and_near_where_the_title_times_does(self):
        window = self.window
        self.rows((A, None, "100"), (B, None, "100"), (C, None, "100"))

        for row, made in zip(self.tab.step_rows, (0, 37, 100)):
            row.set_made(made)

        title = self.tab.step_headings[3]
        title_left = title.mapTo(window, title.rect().topLeft()).x()
        lefts = [row.made.mapTo(window, row.made.rect().topLeft()).x() for row in self.tab.step_rows]

        self.assertEqual(len(set(lefts)), 1, lefts)  # the same place in every row: 0 /, 37 / and 100 / all begin there
        self.assertLessEqual(lefts[0] - title_left, 8)  # a little in from the edge of the box, as the text of any field is
        self.assertGreaterEqual(lefts[0] - title_left, 3)  # and not on its frame
        self.assertTrue(self.tab.step_rows[0].made.testAttribute(qt_app.Qt.WA_TransparentForMouseEvents))  # a click on it is a click on the box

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

    def test_the_number_the_slash_and_the_number_typed_are_the_same_distance_apart_in_every_row(self):
        self.rows((A, None, "100"), (B, None, "250"), (C, None, "999"))

        for row, made in zip(self.tab.step_rows, (0, 37, 100)):
            row.set_made(made)

        for row in self.tab.step_rows:
            found = self.groups(row.times)

            self.assertEqual(len(found), 3, (row.made.text(), found))  # the number made, the slash, the number to make

            first_gap, second_gap = found[1][0] - found[0][1], found[2][0] - found[1][1]

            self.assertLessEqual(found[2][1], row.times.width() - 3 - 2, (row.made.text(), found))  # the number to make is whole in its box, not cut by the edge
            self.assertGreaterEqual(found[2][1] - found[2][0], row.times.fontMetrics().horizontalAdvance(row.times.text()) - 4, (row.made.text(), found))  # all of its digits are there: none is hidden behind the silver part
            self.assertGreaterEqual(min(first_gap, second_gap), 3, (row.made.text(), found))  # (a space, and not touching)
            self.assertLessEqual(abs(first_gap - second_gap), 2, (row.made.text(), first_gap, second_gap))  # and the one gap is the other, give or take a pixel of the glyphs

    def test_the_clicks_made_are_in_silver_like_the_titles_and_what_is_typed_is_not(self):
        self.rows((A, None, "100"), (B, None, "100"))

        row = self.tab.step_rows[0]
        silver, dark = self.ink(row.made)

        self.assertGreater(silver, 5)  # the colour of the titles
        self.assertEqual(dark, 0)  # not the colour of what is typed

        self.assertGreater(self.ink(row.times)[1], 5)  # (and the box of the number to make does have dark text)
        self.assertEqual(self.ink(self.tab.step_headings[0])[1], 0)  # (the titles are the same silver)

    def test_the_clicks_made_count_up_in_the_row_of_the_step_under_way_while_it_runs_and_the_next_step_counts_from_zero(self):
        self.rows((A, None, "3"), (B, None, "0"))
        self.start()

        self.assertTrue(self.wait_for(lambda: self.tab.step_rows[0].made.text() == "3 /", 6))
        self.assertTrue(self.wait_for(lambda: self.tab.step_rows[1].made.text() not in ("0 /",), 8))  # the next step has begun and counts
        self.assertEqual(self.tab.step_rows[0].made.text(), "3 /")  # what the first made stays in its row

        self.stop()

    def test_the_tab_looks_at_the_progress_only_while_it_runs(self):
        self.rows((A, None, "0"), (B, None, "0"))

        self.assertFalse(self.tab.progress_timer.isActive())

        self.start()

        self.assertTrue(self.tab.progress_timer.isActive())

        self.stop()

        self.assertFalse(self.tab.progress_timer.isActive())
        self.assertIsNone(self.tab.phases)

    def test_the_count_stays_in_the_row_after_cancel_and_is_not_kept_in_the_settings(self):
        self.rows((A, None, "0"), (B, None, "0"))
        self.start()

        self.assertTrue(self.wait_for(lambda: self.tab.step_rows[0].made.text() not in ("0 /",), 6))
        self.stop()

        made = self.tab.step_rows[0].made.text()

        self.assertNotEqual(made, "0 /")
        self.pump(0.5)
        self.assertEqual(self.tab.step_rows[0].made.text(), made)  # it stays: nothing counts any more

        self.window.save_state()

        with open(self.state_file) as file:
            kept = json.load(file)

        self.assertNotIn("made", json.dumps(kept["pointer"]))
        self.assertEqual(self.make_window().pointer.step_rows[0].made.text(), "0 /")  # a window opened again begins at 0

    def test_start_counts_the_step_it_begins_at_from_zero_again(self):
        self.rows((A, None, "0"), (B, None, "0"))
        self.tab.current_step = 1
        self.tab.apply_marks()
        self.tab.step_rows[1].set_made(9)
        self.start()

        self.assertEqual(self.tab.step_rows[1].made.text(), "0 /")

        self.stop()

    def test_the_arrow_at_step_puts_the_count_of_every_step_back_to_zero_also_while_it_runs(self):
        self.rows((A, None, "0"), (B, None, "0"))

        for row in self.tab.step_rows:
            row.set_made(40)

        self.tab.reset_button.click()

        self.assertEqual([row.made.text() for row in self.tab.step_rows], ["0 /", "0 /"])

        self.start()
        self.assertTrue(self.wait_for(lambda: self.tab.step_rows[0].made.text() not in ("0 /",), 6))

        self.tab.step_rows[1].set_made(5)
        self.tab.reset_button.click()

        self.assertEqual(self.tab.step_rows[1].made.text(), "0 /")
        self.assertTrue(self.wait_for(lambda: self.tab.step_rows[0].made.text() == "0 /", 3))  # and the first step counts again, from there

        self.stop()

    def test_taking_out_a_step_puts_the_counts_back_to_zero(self):
        self.rows((A, None, "5"), (B, None, "5"), (C, None, "5"))

        for row in self.tab.step_rows:
            row.set_made(3)

        self.tab.remove_step(self.tab.step_rows[1])

        self.assertEqual([row.made.text() for row in self.tab.step_rows], ["0 /", "0 /"])

    def test_a_step_added_changes_no_count(self):
        self.rows((A, None, "5"), (B, None, "5"))
        self.tab.step_rows[0].set_made(3)
        self.tab.add_button.click()

        self.assertEqual([row.made.text() for row in self.tab.step_rows], ["3 /", "0 /", "0 /"])

    def test_the_clicks_made_stay_silver_while_it_runs_though_the_box_is_off(self):
        self.rows((A, None, "100"), (B, None, "100"))
        self.start()

        row = self.tab.step_rows[0]

        self.assertFalse(row.times.isEnabled())  # the box is off while it runs, with what is in it
        self.assertGreater(self.ink(row.made)[0], 5)
        self.assertEqual(self.ink(row.made)[1], 0)

        self.stop()

    def test_a_file_of_the_first_version_with_a_time_in_its_steps_keeps_their_position_and_action_and_has_no_limit(self):
        with open(self.state_file, "w") as file:
            json.dump({"version": 1, "tab": 2, "pointer": {"steps": [{"position": [10, 20], "entry": 1, "time": "01:30"}, {"position": [30, 40], "entry": None, "time": "00:00"}]}}, file)

        again = self.make_window()

        self.assertEqual([row.values() for row in again.pointer.step_rows], [((10, 20), 1, "0"), ((30, 40), None, "0")])
        self.assertTrue(again.pointer.button.isEnabled())

    # ----- what is kept

    def test_what_is_kept_is_in_a_part_of_its_own_beside_the_one_of_the_keyboard(self):
        window = self.window

        self.tab.shortcut_positions[:] = [DONE, RETRY, None]
        self.rows((A, 1, "5"), (None, 2, "100"))
        self.tab.current_step = 1
        self.tab.count_check.setChecked(True)
        self.tab.spoken.pressed(1)
        window.keyboard.set_rows([("x", None, "00:00"), ("y", None, "00:00")])
        window.save_state()

        with open(self.state_file) as file:
            kept = json.load(file)

        self.assertEqual(kept["pointer"]["steps"], [{"position": [300, 200], "entry": 1, "times": "5"}, {"position": None, "entry": 2, "times": "100"}])
        self.assertEqual(kept["pointer"]["positions"], [[11, 12], [21, 22], None])
        self.assertEqual(kept["pointer"]["current_step"], 1)
        self.assertTrue(kept["pointer"]["count"])
        self.assertEqual(kept["pointer"]["counted"], {"number": 1, "count": 1, "until_say": kept["pointer"]["counted"]["until_say"]})
        self.assertEqual([step["key"] for step in kept["keys"]["steps"]], ["x", "y"])  # the keyboard has its own
        self.assertNotIn("counted", kept["keys"])

    def test_it_is_all_there_in_the_next_window(self):
        window = self.window

        self.tab.shortcut_positions[:] = [DONE, RETRY, None]
        self.tab.shortcut_recorded(2, Binding(frozenset({"ctrl"}), "k"))
        self.rows((A, 1, "5"), (None, 2, "100"), (C, None, "0"))
        self.tab.current_step = 2
        self.tab.count_check.setChecked(True)
        self.tab.spoken.pressed(2)
        snapshot = self.tab.spoken.snapshot()
        window.save_state()

        again = self.make_window()
        pointer = again.pointer

        self.assertEqual([row.values() for row in pointer.step_rows], [(A, 1, "5"), (None, 2, "100"), (C, None, "0")])
        self.assertEqual(pointer.shortcut_positions, [DONE, RETRY, None])
        self.assertEqual(pointer.shortcut_boxes[2].text(), "Ctrl+K")
        self.assertEqual(pointer.current_step, 2)
        self.assertTrue(pointer.count_check.isChecked())
        self.assertTrue(pointer.count_on)
        self.assertEqual(pointer.spoken.snapshot(), snapshot)
        self.assertEqual([row.number.text() for row in pointer.step_rows], ["1", "2", "3"])
        self.assertEqual(again.keyboard.shortcut_boxes[2].text(), "Opt+,")  # the keyboard did not get any of it

        again.tabs.setCurrentIndex(2)
        self.pump(0.3)

        self.assertEqual([number for number, row in enumerate(pointer.step_rows, 1) if self.orange_pixels(again, row.number) > 5], [3])

    def test_the_tab_in_view_is_kept_and_it_can_be_the_pointer(self):
        self.window.save_state()

        again = self.make_window()

        self.assertEqual(again.tabs.currentIndex(), 2)
        self.assertEqual(again.tabs.tabText(again.tabs.currentIndex()), "Pointer")

    def test_a_file_of_an_older_version_has_no_pointer_part_and_the_tab_is_as_on_a_first_run(self):
        with open(self.state_file, "w") as file:
            json.dump({"version": 1, "keys": {"steps": [{"key": "a", "entry": None, "time": "00:00"}]}, "tab": 1}, file)

        again = self.make_window()

        self.assertEqual([row.values() for row in again.pointer.step_rows], [(None, None, "0"), (None, None, "0")])
        self.assertEqual(again.pointer.current_step, 0)
        self.assertEqual(again.pointer.shortcut_positions, [None, None, None])
        self.assertEqual([row.key.text() for row in again.keyboard.step_rows], ["a"])

    def test_nonsense_in_its_part_is_what_a_first_run_has(self):
        for pointer in (5, "x", [], {"steps": 3}, {"steps": [{"position": "no", "entry": 9, "times": "zz"}], "current_step": "2", "positions": 4, "shortcuts": "no", "counted": 7}):
            with open(self.state_file, "w") as file:
                json.dump({"version": 1, "pointer": pointer}, file)

            again = self.make_window()

            self.assertEqual([row.values() for row in again.pointer.step_rows], [(None, None, "0"), (None, None, "0")], pointer)
            self.assertEqual(again.pointer.current_step, 0, pointer)
            self.assertEqual(again.pointer.shortcut_positions, [None, None, None], pointer)
            self.assertEqual([box.text() for box in again.pointer.shortcut_boxes], ["Opt+/", "Opt+.", "Opt+,"], pointer)

    def test_the_step_a_run_stopped_on_is_kept_for_the_next_window(self):
        self.rows((A, None, "0"), (B, None, "0"), (C, None, "0"))
        self.start()
        self.pump(1.2)
        self.hold_shortcut_by_hand(0)
        self.hold_shortcut_by_hand(0)
        self.assertTrue(self.wait_for(lambda: self.marked() == [3], 3))
        self.stop()

        with open(self.state_file) as file:
            self.assertEqual(json.load(file)["pointer"]["current_step"], 2)

        self.assertEqual(self.make_window().pointer.current_step, 2)

    def test_a_kept_step_that_is_gone_is_the_first(self):
        for kept in (7, -1, "2", 1.5, None, True):
            with open(self.state_file, "w") as file:
                json.dump({"version": 1, "pointer": {"steps": [{"position": [1, 2], "entry": None, "times": "0"}], "current_step": kept}}, file)

            self.assertEqual(self.make_window().pointer.current_step, 0, kept)

    # ----- the look

    def test_each_tab_is_as_tall_as_it_wants_and_the_pointer_has_its_buttons_at_the_foot(self):
        window = self.window

        self.assertEqual(self.tab.button.height(), qt_app.BUTTON_HEIGHT)
        self.assertGreater(self.tab.button.width(), self.tab.layout().contentsRect().width() - 4)  # as wide as the tab

        foot = self.top_of(window, self.tab.button) + self.tab.button.height()

        window.tabs.setCurrentIndex(0)
        self.pump(0.3)

        self.assertLess(window.height(), foot + 120)  # nothing is left over below the buttons of the tab in view

    def test_the_start_button_is_blue_and_cancel_is_red_as_on_the_other_tabs(self):
        self.rows((A, None, "0"), (B, None, "0"))

        self.assertEqual(self.tab.button.styleSheet(), qt_app.START_STYLE)

        self.start()

        self.assertEqual(self.tab.button.styleSheet(), qt_app.CANCEL_STYLE)

        self.stop()

        self.assertEqual(self.tab.button.styleSheet(), qt_app.START_STYLE)

    def test_the_sections_are_a_section_gap_apart(self):
        window = self.window
        spots_heading = [label for label in self.tab.findChildren(QLabel) if label.text() == "Actions"][0]
        extensions = [label for label in self.tab.findChildren(QLabel) if label.text() == "Extensions"][0]

        self.assertGreaterEqual(self.top_of(window, spots_heading) - self.bottom_of(window, self.tab.step_rows[-1]), qt_app.SECTION_GAP)
        self.assertGreaterEqual(self.top_of(window, extensions) - self.bottom_of(window, self.tab.spot_chips[-1]), qt_app.SECTION_GAP)


def window_warning_is_not_on_keyboard(window):
    """The warnings of the actions that a step needs are shown by the tab whose steps need them."""
    return all(warning.isHidden() for warning in window.keyboard.spot_warnings)


if __name__ == "__main__":
    unittest.main()
