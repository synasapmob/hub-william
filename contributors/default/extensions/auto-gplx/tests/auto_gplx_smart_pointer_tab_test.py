"""Tests for the Smart Pointer tab of Auto GPLX (qt_app.py): one box of Times, the actions Done and Practice, and a run that reads the question on the screen and
clicks its right answer from the bank of questions, then Done and Practice, over and over.

They run the real engine in its thread with the clicks of macOS recorded, the answers found where the test says they are and the question the window says (see
auto_gplx_window_harness.py), on a Mac drawn off screen, and are skipped where there is none.
"""

from pathlib import Path
import json
import sys
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))

from auto_gplx_window_harness import AVAILABLE, MacWindowCase  # noqa: E402

if AVAILABLE:
    import qt_app
    from PySide6.QtWidgets import QTabBar

A, B, C = (300, 200), (400, 250), (500, 300)  # where the answers 1, 2 and 3 are on the screen
DONE, PRACTICE = (11, 12), (31, 32)  # where the two actions click
KNOWN = ["Quiz", "Which colour is the sky?", "1-Red", "2-Green", "3-Blue"]  # a question of the bank of the tests (auto_gplx_window_harness.py): the right answer is 3
UNKNOWN = ["Quiz", "What does this sign mean?", "1-Stop", "2-Go", "3-Wait"]  # one that the bank does not know
FAST = "0.2"  # the delay of a click in these runs, in place of the 1.2 and 1.4 s of the app


@unittest.skipUnless(AVAILABLE, "needs a Mac with PyObjC and PySide6")
class SmartPointerTabTest(MacWindowCase):
    module = qt_app if AVAILABLE else None

    def setUp(self):
        super().setUp()

        self.tab = self.window.smart
        self.answers.update({1: A, 2: B, 3: C})
        self.window.tabs.setCurrentIndex(2)
        self.pump(0.3)

    def go_fast(self, times):
        self.tab.step_rows[0].times.setText(times)

        self.tab.press_delays = FAST

        self.pump(0.3)

    def start(self):
        self.tab.button.click()
        self.pump(0.2)

    def stop(self):
        if self.window.cancel is not None:
            self.tab.button.click()
            self.pump(0.2)

    def clicked_at(self):
        return [click[:2] for click in self.clicked]

    def clicks_at(self, spot):
        return [click for click in self.clicked if click[:2] == spot]

    # ----- the tab

    def test_it_is_the_third_tab_with_times_done_and_practice_and_count_and_camera_and_nothing_to_add(self):
        tab = self.tab

        self.assertEqual(self.window.tabs.tabText(2), "Smart Pointer")
        self.assertEqual(len(tab.step_rows), 1)
        self.assertEqual(tab.step_rows[0].times.text(), "10")
        self.assertIsNone(tab.add_button)
        self.assertEqual([box.text() for box in tab.role_boxes if not box.isHidden()], ["Done", "Practice"])  # Retry has no use in a round
        self.assertEqual((tab.count_check.text(), tab.camera_check.text()), ("Count", "Camera"))
        self.assertTrue(tab.button.isEnabled())

    def test_the_tab_says_beta_on_itself_and_the_other_tabs_do_not(self):
        bar = self.window.tabs.tabBar()
        badge = bar.tabButton(2, QTabBar.RightSide)

        self.assertEqual(badge.text(), "Beta")
        self.assertTrue(badge.isVisible())
        self.assertTrue(bar.tabRect(2).contains(badge.geometry()))  # on the tab, beside its name
        self.assertEqual(self.window.tabs.tabText(2), "Smart Pointer")  # the name is still the name
        self.assertIn("still being tested", self.window.tabs.tabToolTip(2))
        self.assertEqual([bar.tabButton(index, QTabBar.RightSide) for index in (0, 1)], [None, None])

    def test_times_and_its_box_are_on_one_line_and_a_spot_that_is_not_set_is_not_warned_about(self):
        tab, window, box = self.tab, self.window, self.tab.step_rows[0].times
        middle = lambda widget: (self.top_of(window, widget) + self.bottom_of(window, widget)) // 2

        self.assertEqual(tab.times_label.text(), "Times")
        self.assertLess(self.centre_of(window, tab.times_label), self.centre_of(window, box))  # the name, then its box
        self.assertLessEqual(abs(middle(tab.times_label) - middle(box)), 3)  # on the same line
        self.assertEqual(tab.shortcut_positions[2], None)  # Practice has no spot yet
        self.assertTrue(all(warning.isHidden() for warning in tab.spot_warnings))  # and nothing is said of it

    def test_start_is_off_with_the_reason_when_the_copy_has_no_bank_of_questions_or_the_times_are_wrong(self):
        self.tab.step_rows[0].times.setText("x")
        self.pump(0.1)

        self.assertFalse(self.tab.button.isEnabled())
        self.assertTrue(self.tab.button.toolTip().startswith("Times: "))

        with mock.patch.dict("os.environ", {"AUTO_GPLX_QUESTIONS": self.bank_file + ".missing"}):
            tab = self.make_window().smart

        self.assertFalse(tab.button.isEnabled())
        self.assertEqual(tab.button.toolTip(), "This copy has no bank of questions")
        self.assertFalse(tab.bank_note.isHidden())

    def test_the_arrow_beside_times_puts_the_count_back_to_zero_also_while_it_runs(self):
        tab, window, row = self.tab, self.window, self.tab.step_rows[0]

        self.assertLess(self.centre_of(window, tab.times_label), self.centre_of(window, tab.reset_button))  # the name, the arrow, then the box
        self.assertLess(self.centre_of(window, tab.reset_button), self.centre_of(window, row.times))

        row.set_made(7)
        tab.reset_button.click()

        self.assertEqual(row.made.text(), "0 /")

        self.texts[:] = KNOWN
        self.go_fast("0")
        self.start()

        self.assertTrue(self.wait_for(lambda: row.made.text() != "0 /", 8))
        self.assertTrue(tab.reset_button.isEnabled())  # it works while the run goes on

        tab.reset_button.click()

        self.assertEqual(row.made.text(), "0 /")
        self.assertTrue(self.wait_for(lambda: row.made.text() != "0 /", 8))  # and it counts again from there

        self.stop()

    # ----- the run

    def test_a_round_is_practice_then_the_answers_then_done_then_practice_again(self):
        self.tab.shortcut_positions[0], self.tab.shortcut_positions[2] = DONE, PRACTICE
        self.texts[:] = KNOWN
        self.go_fast("2")
        self.start()

        self.assertTrue(self.wait_for(lambda: len(self.clicked) >= 7, 12))

        self.stop()

        self.assertEqual(self.clicked_at()[:7], [PRACTICE, C, C, DONE, PRACTICE, C, C])  # the right answer of the question, which is the third

    def test_a_question_that_is_not_in_the_bank_gets_the_first_answer(self):
        self.texts[:] = UNKNOWN
        self.go_fast("0")
        self.start()

        self.assertTrue(self.wait_for(lambda: len(self.clicks_at(A)) >= 2, 8))

        self.stop()

        self.assertEqual({spot for spot in self.clicked_at()}, {A})

    # ----- what is kept

    def test_what_is_typed_is_there_in_the_next_window_and_a_times_that_makes_no_sense_is_the_first_run_one(self):
        window = self.window

        self.tab.step_rows[0].times.setText("35")
        self.tab.shortcut_positions[0], self.tab.shortcut_positions[2] = DONE, PRACTICE
        self.tab.count_check.setChecked(True)
        window.save_state()

        with open(self.state_file) as file:
            kept = json.load(file)

        self.assertEqual(kept["smart_pointer"]["steps"], [{"times": "35"}])
        self.assertEqual(kept["smart_pointer"]["positions"], [[11, 12], None, [31, 32]])
        self.assertNotIn("intelligent", kept["pointer"])  # nothing of it in the Pointer tab

        reopened = self.make_window()
        again = reopened.smart

        self.assertEqual(reopened.tabs.currentIndex(), 2)  # the tab in view is this one
        self.assertEqual(again.step_rows[0].times.text(), "35")
        self.assertEqual(again.shortcut_positions, [DONE, None, PRACTICE])
        self.assertTrue(again.count_check.isChecked())

        for nonsense in (5, "x", {"steps": 3}, {"steps": [{"times": "zz"}]}, {"steps": [7]}):
            with open(self.state_file, "w") as file:
                json.dump({"version": 1, "smart_pointer": nonsense}, file)

            self.assertEqual(self.make_window().smart.step_rows[0].times.text(), "10", nonsense)


if __name__ == "__main__":
    unittest.main()
