"""Tests for the Keyboard tab of Auto GPLX (qt_app.py) where it is what the Pointer tab is: a step presses its key as many times as it is asked (the Times of
its row, `0 / 100`, which counts up by itself), the right arrow after each press, every wait one of 1.3, 1.6 or 1.9 seconds, one thing after the other, no grip.

What the two tabs share is in test_pointer_tab.py through the Pointer tab; this is the Keyboard tab's own: its key, its Times box and its run through the real
engine in its thread, with the keys and clicks of macOS recorded (see window_harness.py). They run on a Mac, drawn off screen, and are skipped where there is none.
"""

from pathlib import Path
import json
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))

from window_harness import AVAILABLE, MacWindowCase  # noqa: E402

if AVAILABLE:
    import qt_app
    from PySide6.QtWidgets import QLabel, QPushButton, QToolButton
    from key_sequence import KEY_CODES

    RIGHT = KEY_CODES["right"]

DONE, RETRY, PRACTICE = (11, 12), (21, 22), (31, 32)  # where the three actions click
FAST = "0.2"  # the delay in these runs, in place of 1.3, 1.6 and 1.9 s


@unittest.skipUnless(AVAILABLE, "needs a Mac with PyObjC and PySide6")
class KeyboardTabTest(MacWindowCase):
    def setUp(self):
        super().setUp()

        self.tab = self.window.keyboard

        self.window.tabs.setCurrentIndex(1)
        self.pump(0.3)

    def rows(self, *rows):
        self.tab.set_rows(rows)

        self.tab.press_delays = FAST
        self.tab.shortcut_positions[:] = [DONE, RETRY, PRACTICE]

        self.pump(0.3)

    def marked(self):
        """The places (0 is the first) of the steps whose key is orange."""
        return [place for place, step_row in enumerate(self.tab.step_rows) if self.orange_pixels(self.window, step_row.key) > 5]

    def start(self):
        self.tab.button.click()
        self.pump(0.2)

    def stop(self):
        if self.window.cancel is not None:
            self.tab.button.click()
            self.pump(0.2)

    def events(self):
        """[(when, what)] of everything the run did: ("click", spot) or ("key", code), in order."""
        found = [(time_, ("click", (click[0], click[1]))) for click, time_ in zip(self.clicked, self.click_times)]
        found += [(time_, ("key", code)) for code, time_ in zip(self.pressed, self.press_times)]

        return sorted(found, key=lambda item: item[0])

    # ----- the rows

    def test_a_row_has_its_key_action_times_and_x_in_that_order_on_one_line_apart_and_nothing_after_the_x(self):
        window = self.window
        row = self.tab.step_rows[0]
        boxes = [row.key, row.entry, row.times, row.remove]
        lefts = [box.mapTo(window, box.rect().topLeft()).x() for box in boxes]
        rights = [left + box.width() for left, box in zip(lefts, boxes)]
        middles = [self.top_of(window, box) + box.height() // 2 for box in boxes]

        self.assertEqual(lefts, sorted(lefts))
        self.assertTrue(all(later - earlier >= 3 for earlier, later in zip(rights, lefts[1:])), (lefts, rights))
        self.assertLessEqual(max(middles) - min(middles), 2)
        self.assertLessEqual(row.sizeHint().width(), self.tab.layout().contentsRect().width())
        self.assertFalse(hasattr(row, "time"))  # no time: a number of times
        self.assertFalse(hasattr(row, "handle"))  # and no grip

    def test_there_is_no_grip_anywhere_in_the_tab_and_the_steps_cannot_be_moved(self):
        self.rows(("1", None, "0"), ("2", None, "0"), ("3", None, "0"))

        self.assertEqual([button for button in self.tab.findChildren(QPushButton) if button.text() == "≡"], [])
        self.assertFalse(hasattr(self.tab, "move_step"))

    def test_the_titles_are_shortcut_action_and_times_each_as_wide_as_its_box_with_the_one_arrow_beside_shortcut(self):
        window = self.window
        row = self.tab.step_rows[0]

        self.assertEqual([title.text() for title in self.tab.step_headings], ["Shortcut", "Action", "Times"])

        for title_box, box in zip(self.tab.step_title_boxes, (row.key, row.entry, row.times)):
            self.assertEqual(title_box.mapTo(window, title_box.rect().topLeft()).x(), box.mapTo(window, box.rect().topLeft()).x())
            self.assertEqual(title_box.width(), box.width())

        self.assertEqual({button for button in self.tab.findChildren(QToolButton) if button.text() == "↻"}, {self.tab.reset_button})  # none for the times

    def test_the_times_box_says_the_presses_made_in_silver_before_the_number_to_make_in_the_same_distance_apart_in_every_row(self):
        self.rows(("1", None, "100"), ("2", None, "250"), ("3", None, "999"))

        for row, made in zip(self.tab.step_rows, (0, 37, 100)):
            row.set_made(made)

        for row in self.tab.step_rows:
            self.assertIs(row.made.parent(), row.times)

            silver, dark = self.ink(row.made)

            self.assertGreater(silver, 5)
            self.assertEqual(dark, 0)

            found = self.groups(row.times)

            self.assertEqual(len(found), 3, (row.made.text(), found))

            first_gap, second_gap = found[1][0] - found[0][1], found[2][0] - found[1][1]

            self.assertGreaterEqual(min(first_gap, second_gap), 3, (row.made.text(), found))
            self.assertLessEqual(abs(first_gap - second_gap), 2, (row.made.text(), first_gap, second_gap))

    def test_a_new_step_asks_for_no_number_and_its_key_is_the_next_number_then_a_letter(self):
        self.rows(("1", None, "0"))
        self.tab.add_step()

        self.assertEqual(self.tab.step_rows[-1].values(), ("2", None, "0"))

    # ----- the run: the key, the right arrow, one after the other

    def test_the_key_is_pressed_then_the_right_arrow_then_the_key_and_so_on_one_after_the_other_a_delay_apart(self):
        self.rows(("a", None, "0"), ("b", None, "0"))
        self.start()

        self.assertTrue(self.wait_for(lambda: len(self.pressed) >= 5, 8))
        self.stop()

        keys = [what[1] for _time, what in self.events() if what[0] == "key"]

        self.assertEqual(keys[:5], [KEY_CODES["a"], RIGHT, KEY_CODES["a"], RIGHT, KEY_CODES["a"]])  # strictly one after the other: key, arrow, key, arrow...
        self.assertEqual(self.clicked, [])  # no action: nothing is clicked

        gaps = [later - earlier for earlier, later in zip(self.press_times, self.press_times[1:])]

        self.assertTrue(all(gap >= 0.15 for gap in gaps), gaps)  # each counted from the one before: never closer than the delay (0.2 s here)

    def test_the_action_is_clicked_first_a_second_after_start_and_the_key_comes_only_after_it(self):
        self.rows(("a", 2, "0"), ("b", None, "0"))

        started = __import__("time").monotonic()

        self.start()

        self.assertTrue(self.wait_for(lambda: len(self.pressed) >= 2, 6))
        self.stop()

        first = self.events()[0]

        self.assertEqual(first[1], ("click", PRACTICE))  # Practice first
        self.assertGreater(first[0] - started, 0.95)  # a second after Start (the one the app waits to step aside: the delay of 0.2 s is part of it)
        self.assertLess(first[0] - started, 1.2)
        self.assertGreater(self.press_times[0] - first[0], 0.15)  # and the key a delay after it, not before

    def test_a_step_makes_the_presses_it_is_asked_then_the_arrow_of_the_last_then_done_a_delay_later_and_the_next_step_begins(self):
        self.rows(("a", None, "2"), ("b", None, "0"))
        self.start()

        self.assertTrue(self.wait_for(lambda: KEY_CODES["b"] in self.pressed, 8))
        self.stop()

        keys = [what[1] for _time, what in self.events() if what[0] == "key"]
        first_b = keys.index(KEY_CODES["b"])

        self.assertEqual(keys[:first_b], [KEY_CODES["a"], RIGHT, KEY_CODES["a"], RIGHT])  # two presses, each with its arrow, the last too
        self.assertEqual(self.clicked.count((*DONE, 1, 0)), 1)  # Done, once, with no modifier on the click

        done = [time_ for click, time_ in zip(self.clicked, self.click_times) if click[:2] == DONE][0]
        last_arrow = [time_ for time_ in self.press_times if time_ < done][-1]

        self.assertGreaterEqual(done - last_arrow, 0.15)  # a delay after the arrow, with nothing between
        self.assertGreaterEqual(self.press_times[first_b] - done, 0.15)  # and the next step a delay after Done
        self.assertEqual(self.marked(), [1])  # and the orange is on the next step

    def test_the_presses_made_count_up_in_the_row_while_it_runs_and_stay_when_it_stops_and_start_counts_the_step_again_from_zero(self):
        self.rows(("a", None, "3"), ("b", None, "0"))
        self.start()

        self.assertTrue(self.wait_for(lambda: self.tab.step_rows[0].made.text() == "3 /", 8))
        self.assertTrue(self.wait_for(lambda: self.tab.step_rows[1].made.text() != "0 /", 8))  # the next step counts from zero
        self.assertEqual(self.tab.step_rows[0].made.text(), "3 /")  # the first keeps what it made

        self.stop()

        kept = self.tab.step_rows[1].made.text()

        self.assertNotEqual(kept, "0 /")
        self.pump(0.5)
        self.assertEqual(self.tab.step_rows[1].made.text(), kept)  # nothing counts any more

        self.start()

        self.assertEqual(self.tab.step_rows[1].made.text(), "0 /")  # the step it begins at counts again from zero

        self.stop()

    def test_the_arrow_at_shortcut_puts_every_count_back_to_zero_and_goes_to_the_first_step_also_while_it_runs(self):
        self.rows(("a", None, "0"), ("b", None, "0"))
        self.start()

        self.assertTrue(self.wait_for(lambda: self.tab.step_rows[0].made.text() not in ("0 /",), 6))

        self.tab.step_rows[1].set_made(5)
        self.tab.reset_button.click()

        self.assertEqual(self.tab.step_rows[1].made.text(), "0 /")
        self.assertTrue(self.wait_for(lambda: self.tab.step_rows[0].made.text() == "0 /" and self.marked() == [0], 3))

        self.stop()

    def test_every_wait_is_one_of_the_delays_and_by_default_those_are_1_3_1_6_and_1_9(self):
        self.assertEqual(self.tab.press_delays, "1.3, 1.6, 1.9")

        self.rows(("a", None, "0"))

        self.assertEqual(self.tab.press_delays, FAST)  # (shortened for these runs)

    def test_count_says_how_many_presses_of_the_key_after_two_to_five_of_them(self):
        self.rows(("a", None, "0"), ("b", None, "0"))
        self.tab.count_check.setChecked(True)
        self.start()

        self.assertTrue(self.wait_for(lambda: any(isinstance(heard, tuple) for heard in self.sounds.heard), 8))
        self.stop()

        said = [heard[1] for heard in self.sounds.heard if isinstance(heard, tuple)]

        self.assertIn(said[0], ("two", "three", "four", "five"))

    def test_the_arrows_pressed_are_not_clicks_of_the_count_of_the_step(self):
        self.rows(("a", None, "2"), ("b", None, "0"))
        self.start()

        self.assertTrue(self.wait_for(lambda: self.tab.step_rows[0].made.text() == "2 /", 8))
        self.pump(0.3)
        self.stop()

        self.assertEqual(self.pressed.count(KEY_CODES["a"]), 2)  # asked for two: two of the key, and the arrows are other presses

    def test_a_shortcut_held_by_hand_clicks_its_action_and_done_moves_on_with_no_wait(self):
        self.rows(("a", None, "0"), ("b", None, "0"))
        self.start()
        self.pump(1.2)
        self.hold_shortcut_by_hand(2)  # Practice

        self.assertIn(PRACTICE, [click[:2] for click in self.clicked])
        self.assertEqual(self.marked(), [0])

        self.hold_shortcut_by_hand(0)  # Done

        self.assertTrue(self.wait_for(lambda: self.marked() == [1], 3))

        self.stop()

    # ----- what is kept

    def test_the_number_of_times_of_every_step_is_kept_and_comes_back_and_the_count_made_is_not(self):
        self.rows(("a", 1, "130"), ("space", None, "0"), ("2", 2, "7"))
        self.tab.step_rows[0].set_made(9)
        self.window.save_state()

        with open(self.state_file) as file:
            kept = json.load(file)

        self.assertEqual(kept["keys"]["steps"], [{"key": "a", "entry": 1, "times": "130"}, {"key": "space", "entry": None, "times": "0"}, {"key": "2", "entry": 2, "times": "7"}])
        self.assertNotIn("made", json.dumps(kept))

        again = self.make_window()

        self.assertEqual([row.values() for row in again.keyboard.step_rows], [("a", 1, "130"), ("space", None, "0"), ("2", 2, "7")])
        self.assertEqual(again.keyboard.step_rows[0].made.text(), "0 /")

    def test_a_file_of_a_version_with_a_time_for_each_step_keeps_their_keys_and_actions_and_has_no_limit(self):
        with open(self.state_file, "w") as file:
            json.dump({"version": 1, "tab": 1, "keys": {"steps": [{"key": "a", "entry": 1, "time": "01:30"}, {"key": "b", "entry": None, "time": "00:00"}]}}, file)

        again = self.make_window()

        self.assertEqual([row.values() for row in again.keyboard.step_rows], [("a", 1, "0"), ("b", None, "0")])
        self.assertTrue(again.keyboard.button.isEnabled())


if __name__ == "__main__":
    unittest.main()
