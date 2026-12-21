"""Tests for the Pointer tab of Auto GPLX (qt_app.py): one box of Times, the actions Done and Practice, and a run that reads the question on the screen and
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
class PointerTabTest(MacWindowCase):
    module = qt_app if AVAILABLE else None

    def setUp(self):
        super().setUp()

        self.tab = self.window.pointer
        self.answers.update({1: A, 2: B, 3: C})
        self.window.tabs.setCurrentIndex(1)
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

    def test_it_is_the_second_tab_with_times_done_and_practice_and_count_and_camera_and_nothing_to_add(self):
        tab = self.tab

        self.assertEqual(self.window.tabs.tabText(1), "Pointer")
        self.assertEqual(len(tab.step_rows), 1)
        self.assertEqual(tab.step_rows[0].times.text(), "10")
        self.assertIsNone(tab.add_button)
        self.assertEqual([box.text() for box in tab.role_boxes if not box.isHidden()], ["Done", "Practice"])  # Retry has no use in a round
        self.assertEqual((tab.count_check.text(), tab.camera_check.text()), ("Count", "Camera"))
        self.assertTrue(tab.button.isEnabled())

    def test_only_click_and_pointer_remain_without_a_beta_badge(self):
        tabs = self.window.tabs
        self.assertEqual([tabs.tabText(i) for i in range(tabs.count())], ["Click", "Pointer"])
        self.assertIsNone(tabs.tabBar().tabButton(1, QTabBar.RightSide))
        self.assertEqual(tabs.tabToolTip(1), "")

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
            tab = self.make_window().pointer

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

    def test_previous_smart_settings_migrate_and_manual_settings_are_discarded(self):
        with open(self.state_file, "w") as file:
            json.dump({"version": 1, "tab": 2, "pointer": {"steps": [{"option": "4", "times": "99"}]},
                       "smart_pointer": {"steps": [{"times": "35"}], "positions": [[11, 12], None, [31, 32]]}}, file)

        reopened = self.make_window()
        self.assertEqual(reopened.pointer.step_rows[0].times.text(), "35")
        self.assertEqual(reopened.pointer.shortcut_positions, [DONE, None, PRACTICE])
        self.assertEqual(reopened.tabs.currentIndex(), 1)
        reopened.save_state()

        with open(self.state_file) as file:
            saved = json.load(file)

        self.assertEqual(saved["version"], 2)
        self.assertNotIn("smart_pointer", saved)
        self.assertEqual(saved["pointer"]["steps"], [{"times": "35"}])

    def test_manual_only_settings_start_with_default_automatic_round(self):
        with open(self.state_file, "w") as file:
            json.dump({"version": 1, "pointer": {"steps": [{"option": "4", "times": "99"}]}}, file)

        self.assertEqual(self.make_window().pointer.step_rows[0].times.text(), "10")

    def test_what_is_typed_is_there_in_the_next_window_and_a_times_that_makes_no_sense_is_the_first_run_one(self):
        window = self.window

        self.tab.step_rows[0].times.setText("35")
        self.tab.shortcut_positions[0], self.tab.shortcut_positions[2] = DONE, PRACTICE
        self.tab.count_check.setChecked(True)
        window.save_state()

        with open(self.state_file) as file:
            kept = json.load(file)

        self.assertEqual(kept["pointer"]["steps"], [{"times": "35"}])
        self.assertEqual(kept["pointer"]["positions"], [[11, 12], None, [31, 32]])
        self.assertNotIn("intelligent", kept["pointer"])  # nothing of it in the Pointer tab

        reopened = self.make_window()
        again = reopened.pointer

        self.assertEqual(reopened.tabs.currentIndex(), 1)  # the tab in view is this one
        self.assertEqual(again.step_rows[0].times.text(), "35")
        self.assertEqual(again.shortcut_positions, [DONE, None, PRACTICE])
        self.assertTrue(again.count_check.isChecked())

        for nonsense in (5, "x", {"steps": 3}, {"steps": [{"times": "zz"}]}, {"steps": [7]}):
            with open(self.state_file, "w") as file:
                json.dump({"version": 2, "pointer": nonsense}, file)

            self.assertEqual(self.make_window().pointer.step_rows[0].times.text(), "10", nonsense)


if __name__ == "__main__":
    unittest.main()
