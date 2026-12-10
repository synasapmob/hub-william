"""Tests for the Keyboard tab of Auto GPLX: the parts that need no macOS (key_sequence.py)."""

from pathlib import Path
import random
import sys
import unittest
from unittest import mock

SOURCE = Path(__file__).resolve().parents[3] / "public" / "auto-gplx"

sys.path.insert(0, str(SOURCE))

import key_sequence as keys  # noqa: E402


class ParseKeyTest(unittest.TestCase):
    def test_the_number_row_has_its_key_codes(self):
        self.assertEqual([keys.parse_key(number) for number in "1234"], [18, 19, 20, 21])
        self.assertEqual(keys.parse_key("0"), 29)
        self.assertEqual(keys.parse_key("9"), 25)

    def test_the_default_second_key_is_the_right_arrow(self):
        self.assertEqual(keys.parse_key(keys.DEFAULT_THEN), 124)

    def test_arrows_go_by_several_spellings_in_any_case(self):
        for spelling in ("right", "Right", "arrow-right", "Arrow Right", "arrowright", "ARROW_RIGHT", "  right  "):
            self.assertEqual(keys.parse_key(spelling), 124, spelling)

        self.assertEqual(keys.parse_key("arrow-left"), 123)
        self.assertEqual(keys.parse_key("down"), 125)
        self.assertEqual(keys.parse_key("arrow-up"), 126)

    def test_space_return_and_tab_are_keys(self):
        self.assertEqual(keys.parse_key("space"), 49)
        self.assertEqual(keys.parse_key("return"), 36)
        self.assertEqual(keys.parse_key("Enter"), 36)
        self.assertEqual(keys.parse_key("tab"), 48)

    def test_the_letters_are_keys_too_in_any_case(self):
        self.assertEqual([keys.parse_key(letter) for letter in "asdz"], [0, 1, 2, 6])
        self.assertEqual(keys.parse_key("A"), 0)
        self.assertEqual(keys.parse_key("  m "), 46)
        self.assertEqual(sorted(name for name in keys.KEY_CODES if name.isalpha() and len(name) == 1), list("abcdefghijklmnopqrstuvwxyz"))

    def test_anything_else_is_refused_with_what_to_use(self):
        for text in ("", "  ", "12", "10", "ab", "ctrl", "arrow", "-1", "\u00e9"):
            with self.assertRaises(ValueError, msg=repr(text)) as raised:
                keys.parse_key(text)

            self.assertIn("arrow", str(raised.exception))

    def test_no_two_names_share_a_key_code(self):
        codes = list(keys.KEY_CODES.values())

        self.assertEqual(len(codes), len(set(codes)))


class ParseDelaysTest(unittest.TestCase):
    def test_the_defaults_are_the_delays_asked_for(self):
        self.assertEqual(keys.parse_delays(keys.DEFAULT_PRESS_DELAYS), [1.2, 1.4])
        self.assertEqual(keys.parse_delays(keys.DEFAULT_THEN_DELAYS), [1.2, 1.4])

    def test_commas_semicolons_and_spaces_all_separate(self):
        self.assertEqual(keys.parse_delays("1,2,3"), [1.0, 2.0, 3.0])
        self.assertEqual(keys.parse_delays("1 2  3"), [1.0, 2.0, 3.0])
        self.assertEqual(keys.parse_delays("1; 2 ,3"), [1.0, 2.0, 3.0])
        self.assertEqual(keys.parse_delays("  1.5  "), [1.5])

    def test_any_count_from_one_up_to_the_limit_is_fine(self):
        self.assertEqual(keys.parse_delays("2"), [2.0])
        self.assertEqual(len(keys.parse_delays(", ".join(["1"] * keys.MAX_DELAYS))), keys.MAX_DELAYS)

    def test_a_list_that_is_empty_or_too_long_is_refused(self):
        for text in ("", "   ", ",,", ", ".join(["1"] * (keys.MAX_DELAYS + 1))):
            with self.assertRaises(ValueError, msg=repr(text)):
                keys.parse_delays(text)

    def test_text_zero_negative_and_out_of_range_numbers_are_refused(self):
        for text in ("one", "1, two", "0", "0.05", "-1", "1, -2", "3601", "nan", "inf", "1.2.3"):
            with self.assertRaises(ValueError, msg=repr(text)) as raised:
                keys.parse_delays(text)

            self.assertIn("seconds", str(raised.exception))

    def test_the_limits_themselves_are_allowed(self):
        self.assertEqual(keys.parse_delays(f"{keys.MIN_DELAY}, {keys.MAX_DELAY}"), [keys.MIN_DELAY, float(keys.MAX_DELAY)])


class PickDelayTest(unittest.TestCase):
    def test_a_delay_comes_from_the_list(self):
        delays = [1.2, 1.5, 1.7]
        rng = random.Random(7)

        self.assertTrue(all(keys.pick_delay(delays, rng) in delays for _ in range(200)))

    def test_every_delay_in_the_list_comes_up(self):
        delays = [0.5, 0.8, 1.0]
        rng = random.Random(7)

        self.assertEqual({keys.pick_delay(delays, rng) for _ in range(200)}, set(delays))

    def test_a_list_of_one_always_gives_that_one(self):
        self.assertEqual({keys.pick_delay([2.0]) for _ in range(20)}, {2.0})


class ParseEntryTest(unittest.TestCase):
    def test_none_is_no_entry(self):
        for text in ("", "  ", "none", "None", "NONE", "-"):
            self.assertIsNone(keys.parse_entry(text), repr(text))

    def test_the_two_entries_go_by_their_shortcuts_with_opt_or_alt_or_option(self):
        for text in ("Opt+.", "opt+.", "Alt+.", "alt+.", "Option+.", " Opt+. "):
            self.assertEqual(keys.parse_entry(text), 1, text)

        for text in ("Opt+,", "Alt+,", "option+,"):
            self.assertEqual(keys.parse_entry(text), 2, text)

    def test_anything_else_is_refused_with_what_to_use_and_so_is_opt_slash_since_a_step_does_not_start_with_it(self):
        for text in ("x", "1", "Opt", "Opt+x", "Ctrl+.", "Opt+/", "alt+/"):
            with self.assertRaises(ValueError, msg=text) as raised:
                keys.parse_entry(text)

            self.assertIn("none", str(raised.exception))

    def test_the_choices_are_none_and_the_two_shortcuts_that_click_and_not_the_one_that_moves_on(self):
        self.assertEqual(keys.ENTRY_CHOICES, (None, 1, 2))
        self.assertNotIn(keys.ADVANCE, keys.ENTRY_CHOICES)  # it fires when the time is up, whatever the step
        self.assertEqual(sorted(index for index in keys.ENTRY_CHOICES if index is not None), [1, 2])

    def test_the_shortcut_that_moves_on_is_the_first_and_the_only_one_that_does(self):
        self.assertTrue(keys.SHORTCUTS[0][2])
        self.assertEqual(keys.ADVANCE, 0)
        self.assertEqual([moves for _name, _code, moves in keys.SHORTCUTS], [True, False, False])


class ParseStepTest(unittest.TestCase):
    def test_a_row_becomes_a_step(self):
        self.assertEqual(keys.parse_step("1", "Alt+.", "00:10"), keys.Step(18, 1, 10))
        self.assertEqual(keys.parse_step("a", "none", "1:30"), keys.Step(0, None, 90))
        self.assertEqual(keys.parse_step("arrow-right", "Opt+,", ""), keys.Step(124, 2, 0))

    def test_a_step_has_its_three_parts_by_name(self):
        step = keys.parse_step("2", "Opt+.", "00:05")

        self.assertEqual((step.code, step.entry, step.seconds), (19, 1, 5))

    def test_each_part_says_what_is_wrong_with_it(self):
        with self.assertRaises(ValueError) as key:
            keys.parse_step("ab", "none", "00:05")

        with self.assertRaises(ValueError) as entry:
            keys.parse_step("1", "Ctrl+.", "00:05")

        with self.assertRaises(ValueError) as clock:
            keys.parse_step("1", "none", "00:75")

        self.assertIn("arrow", str(key.exception))
        self.assertIn("none", str(entry.exception))
        self.assertIn("minutes and seconds", str(clock.exception))


def three_steps():
    return [keys.Step(18, None, 0), keys.Step(19, 1, 0), keys.Step(20, 2, 0)]  # the keys 1, 2 and 3


class KeyCycleTest(unittest.TestCase):
    def cycle(self, index=0, steps=None, rng=None):
        return keys.KeyCycle(steps or three_steps(), [1.2, 1.5, 1.7], 124, [0.5, 0.8, 1.0], index, rng or random.Random(3))

    def test_the_key_of_the_step_comes_first_and_then_the_other_key_and_round_again(self):
        cycle = self.cycle(1)
        codes = []

        for _ in range(5):
            code, _delay = cycle.upcoming()
            codes.append(code)
            cycle.pressed()

        self.assertEqual(codes, [19, 124, 19, 124, 19])

    def test_each_key_waits_a_delay_from_its_own_list(self):
        cycle = self.cycle()

        for _ in range(100):
            code, delay = cycle.upcoming()

            self.assertIn(delay, [1.2, 1.5, 1.7] if code == 18 else [0.5, 0.8, 1.0])

            cycle.pressed()

    def test_the_delay_of_one_key_is_not_part_of_the_next(self):
        cycle = keys.KeyCycle(three_steps(), [1.0], 124, [2.0])

        self.assertEqual(cycle.upcoming(), (18, 1.0))

        cycle.pressed()

        self.assertEqual(cycle.upcoming(), (124, 2.0))  # 2 seconds after the key of the step, not 3

    def test_advance_goes_down_the_list_and_the_first_follows_the_last(self):
        cycle = self.cycle(0)

        self.assertEqual([cycle.advance() for _ in range(7)], [1, 2, 0, 1, 2, 0, 1])

    def test_advance_starts_the_round_again_with_the_key_of_the_step(self):
        cycle = self.cycle(0)

        cycle.pressed()  # the other key is next ...

        self.assertEqual(cycle.upcoming()[0], 124)

        cycle.advance()  # ... until Opt+/

        self.assertEqual(cycle.upcoming()[0], 19)

    def test_the_list_may_be_of_any_length_from_one_to_the_limit(self):
        for length in (1, 2, 5, keys.MAX_STEPS):
            steps = [keys.Step(18, None, 0)] * length
            cycle = keys.KeyCycle(steps, [1.0], 124, [1.0])

            self.assertEqual([cycle.advance() for _ in range(length + 1)], [(n + 1) % length for n in range(length + 1)])

    def test_every_move_is_counted_so_a_step_that_follows_itself_is_told_from_the_one_before(self):
        cycle = keys.KeyCycle([keys.Step(18, None, 5)], [1.0], 124, [1.0])
        seen = [cycle.generation]

        for _ in range(3):
            cycle.advance()
            seen.append(cycle.generation)

        self.assertEqual(seen, [0, 1, 2, 3])
        self.assertEqual(cycle.index, 0)  # the same step each time

    def test_reset_goes_back_to_the_first_step_and_starts_the_round_again(self):
        cycle = self.cycle(2)

        cycle.pressed()

        self.assertEqual(cycle.reset(), 0)
        self.assertEqual(cycle.index, 0)
        self.assertFalse(cycle.then_next)
        self.assertEqual(cycle.generation, 1)

    def test_it_starts_where_it_is_told_and_at_the_first_step_when_that_is_not_in_the_list(self):
        self.assertEqual(self.cycle(2).index, 2)
        self.assertEqual(self.cycle(7).index, 0)
        self.assertEqual(self.cycle(-1).index, 0)

    def test_a_list_with_no_step_is_refused(self):
        with self.assertRaises(ValueError):
            keys.KeyCycle([], [1.0], 124, [1.0])

    def test_the_other_key_can_be_any_key(self):
        cycle = keys.KeyCycle(three_steps(), [1.0], keys.parse_key("space"), [1.0], 2)

        cycle.pressed()

        self.assertEqual(cycle.upcoming()[0], 49)

    def test_the_key_of_a_step_can_be_a_letter(self):
        cycle = keys.KeyCycle([keys.parse_step("a", "none", "00:05")], [1.0], 124, [1.0])

        self.assertEqual(cycle.upcoming()[0], keys.KEY_CODES["a"])


class ShortcutsTest(unittest.TestCase):
    def test_there_are_three_shortcuts_on_three_different_keys(self):
        self.assertEqual([name for name, _code, _next in keys.SHORTCUTS], ["Opt+/", "Opt+.", "Opt+,"])
        self.assertEqual([code for _name, code, _next in keys.SHORTCUTS], [44, 47, 43])  # slash, period, comma

    def test_only_the_first_moves_to_the_next_number(self):
        self.assertEqual([next_number for _name, _code, next_number in keys.SHORTCUTS], [True, False, False])

    def test_a_shortcut_fires_once_when_it_goes_down(self):
        self.assertEqual(keys.fired([True, False, False], [False, False, False]), [0])
        self.assertEqual(keys.fired([False, False, True], [False, False, False]), [2])

    def test_a_shortcut_that_is_held_does_not_fire_again(self):
        self.assertEqual(keys.fired([True, False, False], [True, False, False]), [])

    def test_letting_go_fires_nothing(self):
        self.assertEqual(keys.fired([False, False, False], [True, False, False]), [])

    def test_two_shortcuts_that_go_down_together_both_fire(self):
        self.assertEqual(keys.fired([True, True, False], [False, False, False]), [0, 1])

    def test_one_that_stays_down_and_one_that_goes_down(self):
        self.assertEqual(keys.fired([True, True, False], [True, False, False]), [1])


class NumberWordsTest(unittest.TestCase):
    def test_small_numbers_are_said_as_one_word(self):
        self.assertEqual([keys.number_words(n) for n in (1, 2, 3, 4, 10, 13, 19)],
                         ["one", "two", "three", "four", "ten", "thirteen", "nineteen"])

    def test_tens_take_a_hyphen_before_the_ones(self):
        self.assertEqual([keys.number_words(n) for n in (20, 21, 45, 90, 99)],
                         ["twenty", "twenty-one", "forty-five", "ninety", "ninety-nine"])

    def test_hundreds_and_thousands(self):
        self.assertEqual(keys.number_words(100), "one hundred")
        self.assertEqual(keys.number_words(101), "one hundred one")
        self.assertEqual(keys.number_words(120), "one hundred twenty")
        self.assertEqual(keys.number_words(999), "nine hundred ninety-nine")
        self.assertEqual(keys.number_words(1000), "one thousand")
        self.assertEqual(keys.number_words(1001), "one thousand one")
        self.assertEqual(keys.number_words(2345), "two thousand three hundred forty-five")
        self.assertEqual(keys.number_words(12000), "twelve thousand")
        self.assertEqual(keys.number_words(999999), "nine hundred ninety-nine thousand nine hundred ninety-nine")

    def test_zero_is_said_too(self):
        self.assertEqual(keys.number_words(0), "zero")

    def test_numbers_out_of_range_keep_their_digits(self):
        self.assertEqual(keys.number_words(1_000_000), "1000000")
        self.assertEqual(keys.number_words(-3), "-3")

    def test_every_number_up_to_a_thousand_has_clean_words(self):
        for number in range(1000):
            words = keys.number_words(number)

            self.assertRegex(words, r"^[a-z]+([ -][a-z]+)*$", number)
            self.assertNotIn("_", words)
            self.assertNotIn("zero", words if number else "")


class KeyCyclePressedTest(unittest.TestCase):
    def test_pressed_says_whether_it_was_the_other_key(self):
        cycle = keys.KeyCycle(three_steps(), [1.0], 124, [1.0])

        self.assertEqual([cycle.pressed() for _ in range(6)], [False, True, False, True, False, True])

    def test_advance_goes_back_to_the_key_of_the_step(self):
        cycle = keys.KeyCycle(three_steps(), [1.0], 124, [1.0])

        cycle.pressed()
        cycle.advance()

        self.assertFalse(cycle.then_next)


class PointerCycleTest(unittest.TestCase):
    def steps(self):
        return [keys.Step((10, 20), None, 0), keys.Step((30, 40), 1, 5), keys.Step((50, 60), 2, 0)]

    def cycle(self, index=0, delays=(1.2, 1.4), rng=None):
        return keys.PointerCycle(self.steps(), list(delays), index, rng or random.Random(3))

    def test_the_position_of_the_step_is_what_is_clicked_again_and_again(self):
        cycle = self.cycle(1)
        spots = []

        for _ in range(4):
            spot, _delay = cycle.upcoming()
            spots.append(spot)

            cycle.pressed()

        self.assertEqual(spots, [(30, 40)] * 4)  # no other key in between: the same spot each time

    def test_each_click_waits_one_of_the_delays_chosen_at_random(self):
        cycle = self.cycle(delays=(1.2, 1.4))
        seen = set()

        for _ in range(100):
            _spot, delay = cycle.upcoming()
            seen.add(delay)

            cycle.pressed()

        self.assertEqual(seen, {1.2, 1.4})

    def test_every_click_counts_which_the_other_key_of_the_keyboard_does_only_every_second_time(self):
        cycle = self.cycle()

        self.assertEqual([cycle.pressed() for _ in range(4)], [True] * 4)

    def test_it_goes_down_the_list_and_the_first_follows_the_last_and_each_move_is_told_apart(self):
        cycle = self.cycle(1)

        self.assertEqual([cycle.advance(), cycle.advance(), cycle.advance()], [2, 0, 1])
        self.assertEqual(cycle.generation, 3)
        self.assertEqual(cycle.upcoming()[0], (30, 40))

    def test_reset_goes_back_to_the_first_step(self):
        cycle = self.cycle(2)

        self.assertEqual(cycle.reset(), 0)
        self.assertEqual(cycle.upcoming()[0], (10, 20))

    def test_it_begins_at_the_step_it_is_given_or_the_first_when_there_is_none_like_that(self):
        self.assertEqual(self.cycle(2).index, 2)
        self.assertEqual(self.cycle(7).index, 0)
        self.assertEqual(self.cycle(-1).index, 0)

    def test_a_list_with_no_step_is_refused(self):
        with self.assertRaises(ValueError):
            keys.PointerCycle([], [1.2])

    def test_delay_is_one_of_the_list_at_random_each_time(self):
        cycle = keys.PointerCycle([keys.PointerStep((1, 2), None, 0)], [1.3, 1.6, 1.9], 0, random.Random(3))
        seen = [cycle.delay() for _ in range(200)]

        self.assertEqual(set(seen), {1.3, 1.6, 1.9})


class ParseTimesTest(unittest.TestCase):
    def test_a_whole_number_of_clicks_is_taken_and_empty_or_zero_is_no_limit(self):
        self.assertEqual([keys.parse_times(text) for text in ("100", " 7 ", "0", "", "  ", "999", "007")], [100, 7, 0, 0, 0, 999, 7])

    def test_anything_else_is_refused_with_what_to_do(self):
        for text in ("1000", "-1", "1.5", "1e2", "abc", "10 clicks", "1,5"):
            with self.assertRaises(ValueError, msg=text) as raised:
                keys.parse_times(text)

            self.assertEqual(str(raised.exception), keys.TIMES_HELP)

    def test_the_most_is_what_three_digits_hold(self):
        self.assertEqual(keys.MAX_TIMES, 999)
        self.assertEqual(keys.parse_times(str(keys.MAX_TIMES)), 999)


class PointerRowsTest(unittest.TestCase):
    def test_a_saved_list_comes_back_as_it_was(self):
        rows = [((640, 360), None, "10"), (None, 1, "300"), ((1920.5, -20), 2, "0")]

        self.assertEqual(keys.pointer_rows_from_state({"steps": keys.state_from_pointer_rows(rows)}), rows)

    def test_the_rows_kept_are_plain_data(self):
        self.assertEqual(keys.state_from_pointer_rows([((1, 2), 1, "5"), (None, None, "0")]),
                         [{"position": [1, 2], "entry": 1, "times": "5"}, {"position": None, "entry": None, "times": "0"}])

    def test_with_nothing_saved_it_is_the_first_run_list_of_two_steps_with_no_position(self):
        for state in ({}, None, "x", {"steps": []}, {"steps": "no"}, {"steps": [{"times": "zz"}]}, {"steps": [{"time": "zz"}]}, {"pointer": 1}):
            self.assertEqual(keys.pointer_rows_from_state(state), list(keys.DEFAULT_POINTER_ROWS), state)

        self.assertEqual(keys.DEFAULT_POINTER_ROWS, ((None, None, "0"), (None, None, "0")))

    def test_a_row_that_makes_no_sense_is_left_out_and_the_rest_stay(self):
        saved = [{"position": [1, 2], "entry": None, "times": "10"}, {"position": [1, 2], "entry": 3, "times": "10"},
                 {"position": [1, 2], "entry": 1, "times": "1000"}, {"position": [1, 2], "entry": 1, "times": 1.5}, {"position": [1, 2], "entry": 1, "times": True},
                 {"position": [1, 2], "entry": 1, "times": "x"}, {"position": [1, 2], "entry": 1}, "x",
                 {"position": [3, 4], "entry": 2, "times": "20"}]

        self.assertEqual(keys.pointer_rows_from_state({"steps": saved}), [((1, 2), None, "10"), ((3, 4), 2, "20")])

    def test_a_number_written_by_hand_in_the_file_is_taken_as_its_text(self):
        self.assertEqual(keys.valid_pointer_row({"position": [1, 2], "entry": None, "times": 25}), ((1, 2), None, "25"))
        self.assertEqual(keys.valid_pointer_row({"position": [1, 2], "entry": None, "times": 0}), ((1, 2), None, "0"))
        self.assertIsNone(keys.valid_pointer_row({"position": [1, 2], "entry": None, "times": -3}))
        self.assertIsNone(keys.valid_pointer_row({"position": [1, 2], "entry": None, "times": 1000}))

    def test_a_row_of_the_first_version_with_a_time_keeps_its_position_and_action_and_has_no_limit(self):
        self.assertEqual(keys.valid_pointer_row({"position": [5, 6], "entry": 2, "time": "01:30"}), ((5, 6), 2, "0"))
        self.assertEqual(keys.valid_pointer_row({"position": None, "entry": None, "time": "00:00"}), (None, None, "0"))
        self.assertIsNone(keys.valid_pointer_row({"position": [5, 6], "entry": 2, "time": "00:99"}))  # (a time that was wrong is a row that was wrong)

    def test_a_position_that_makes_no_sense_is_no_position_but_the_row_stays(self):
        for position in ("1,2", [1], [1, 2, 3], [True, 2], [float("nan"), 2], ["1", 2], None, 5):
            row = keys.valid_pointer_row({"position": position, "entry": None, "times": "5"})

            self.assertEqual(row, (None, None, "5"), position)

    def test_an_entry_that_moves_on_is_not_accepted_and_nor_is_a_flag(self):
        for entry in (0, 3, -1, True, "Alt+.", 1.0, 4):
            self.assertIsNone(keys.valid_pointer_row({"position": [1, 2], "entry": entry, "times": "5"}), entry)

    def test_no_more_rows_than_the_limit_are_taken(self):
        saved = [{"position": [1, 2], "entry": None, "times": "5"}] * (keys.MAX_STEPS + 5)

        self.assertEqual(len(keys.pointer_rows_from_state({"steps": saved})), keys.MAX_STEPS)


class PointerPhasesTest(unittest.TestCase):
    ACTION, POSITION, ARROW, DONE = keys.PointerPhases.ACTION, keys.PointerPhases.POSITION, keys.PointerPhases.ARROW, keys.PointerPhases.DONE

    def phases(self, steps, delay=1.0, index=0, waited=100.0):
        """A cycle whose only delay is `delay`, and its phases. `waited` is much by default, so the first step has its action at once."""
        cycle = keys.PointerCycle(steps, [delay], index)

        return cycle, keys.PointerPhases(cycle, waited=waited)

    def click_through(self, phases, what, now):
        """What is said is what is due at `now`, and it is done and over then."""
        self.assertEqual(phases.due(now), what)

        phases.completed(what, now)

    def test_a_step_with_an_action_has_it_done_a_delay_after_it_begins_and_nothing_else_before(self):
        cycle, phases = self.phases([keys.PointerStep((1, 2), 1, 0), keys.PointerStep((3, 4), None, 0)], delay=1.5)

        phases.first = False  # (a step that is not the first of a run)

        self.assertIsNone(phases.due(10.0))  # the step begins now
        self.assertIsNone(phases.due(11.4))
        self.assertEqual(phases.due(11.5), self.ACTION)

    def test_the_wait_before_the_action_of_the_first_step_is_counted_from_start_and_the_second_the_app_waited_is_part_of_it(self):
        cycle, phases = self.phases([keys.PointerStep((1, 2), 1, 0)], delay=1.6, waited=1.0)

        self.assertIsNone(phases.due(5.0))  # the engine begins here, a second after Start: 0.6 of the 1.6 is left
        self.assertIsNone(phases.due(5.55))
        self.assertEqual(phases.due(5.61), self.ACTION)

    def test_a_delay_the_app_has_already_waited_leaves_the_first_action_at_once(self):
        cycle, phases = self.phases([keys.PointerStep((1, 2), 1, 0)], delay=1.3, waited=1.0)
        cycle.step_delays = [0.5]  # shorter than the second it waited

        self.assertEqual(phases.due(5.0), self.ACTION)

    def test_the_position_is_counted_from_the_end_of_the_action_and_the_arrow_from_the_end_of_the_click_and_so_on_one_by_one(self):
        cycle, phases = self.phases([keys.PointerStep((1, 2), 2, 0)], delay=1.3)

        self.assertEqual(phases.due(5.0), self.ACTION)
        self.assertEqual(phases.due(5.5), self.ACTION)  # the same is said until it is told it has been done

        phases.completed(self.ACTION, 5.6)

        self.assertIsNone(phases.due(6.8))  # 1.3 s after 5.6, and not after 5.0
        self.assertEqual(phases.due(6.9), self.POSITION)

        phases.completed(self.POSITION, 6.95)

        self.assertIsNone(phases.due(8.2))
        self.assertEqual(phases.due(8.25), self.ARROW)  # the right arrow, a delay after the click

        phases.completed(self.ARROW, 8.3)

        self.assertIsNone(phases.due(9.5))
        self.assertEqual(phases.due(9.61), self.POSITION)  # and the next click a delay after the arrow (8.3 + 1.3)

    def test_a_step_with_no_action_counts_the_position_from_its_beginning(self):
        cycle, phases = self.phases([keys.PointerStep((1, 2), None, 0)], delay=1.3)

        self.assertIsNone(phases.due(5.0))
        self.assertIsNone(phases.due(6.2))
        self.assertEqual(phases.due(6.3), self.POSITION)

    def test_when_the_clicks_asked_for_are_made_the_arrow_of_the_last_comes_and_then_done_each_a_delay_after_the_one_before(self):
        cycle, phases = self.phases([keys.PointerStep((1, 2), None, 3)])

        self.assertIsNone(phases.due(0.0))  # begins at 0

        for now, what in ((1.0, self.POSITION), (2.0, self.ARROW), (3.0, self.POSITION), (4.0, self.ARROW), (5.0, self.POSITION)):
            self.assertIsNone(phases.due(now - 0.1))
            self.click_through(phases, what, now)

        self.assertIsNone(phases.due(5.9))
        self.click_through(phases, self.ARROW, 6.0)  # the arrow of the third click is pressed too

        self.assertIsNone(phases.due(6.9))  # and Done is a delay after it, and not before
        self.assertEqual(phases.due(7.0), self.DONE)
        self.assertEqual(phases.due(9.0), self.DONE)  # said until it is told it was done

    def test_a_step_of_one_click_is_the_action_the_click_the_arrow_and_done_each_a_delay_after_the_one_before(self):
        cycle, phases = self.phases([keys.PointerStep((1, 2), 1, 1)])

        phases.first = False

        self.assertIsNone(phases.due(0.0))
        self.assertIsNone(phases.due(0.9))
        self.click_through(phases, self.ACTION, 1.0)
        self.assertIsNone(phases.due(1.9))
        self.click_through(phases, self.POSITION, 2.0)
        self.assertIsNone(phases.due(2.9))
        self.click_through(phases, self.ARROW, 3.0)
        self.assertIsNone(phases.due(3.9))
        self.assertEqual(phases.due(4.0), self.DONE)

    def test_the_action_and_the_arrow_are_not_clicks_of_the_count(self):
        cycle, phases = self.phases([keys.PointerStep((1, 2), 1, 2)])

        self.click_through(phases, self.ACTION, 0.0)

        self.assertEqual(phases.progress, (0, 0))

        self.click_through(phases, self.POSITION, 1.0)

        self.assertEqual(phases.progress, (0, 1))
        self.assertIsNone(phases.due(1.5))

        self.click_through(phases, self.ARROW, 2.0)

        self.assertEqual(phases.progress, (0, 1))  # (the arrow is not a click of the position)

        self.click_through(phases, self.POSITION, 3.0)

        self.assertEqual(phases.progress, (0, 2))

        self.click_through(phases, self.ARROW, 4.0)

        self.assertEqual(phases.due(5.0), self.DONE)

    def test_the_progress_is_the_step_and_the_clicks_it_has_made_and_it_stays_after_done_until_the_next_step_begins(self):
        cycle, phases = self.phases([keys.PointerStep((1, 2), None, 2), keys.PointerStep((3, 4), None, 5)])

        self.assertEqual(phases.progress, (0, 0))

        phases.due(0.0)
        self.click_through(phases, self.POSITION, 1.0)
        self.click_through(phases, self.ARROW, 2.0)
        self.click_through(phases, self.POSITION, 3.0)
        self.click_through(phases, self.ARROW, 4.0)

        self.assertEqual(phases.progress, (0, 2))
        self.assertEqual(phases.due(5.0), self.DONE)

        cycle.advance()  # what clicking Done does
        phases.completed(self.DONE, 5.0)

        self.assertEqual(phases.progress, (0, 2))  # the step that is over keeps what it made...

        phases.due(5.1)  # ...until the next one begins

        self.assertEqual(phases.progress, (1, 0))

    def test_a_number_of_zero_never_ends_the_step_by_itself(self):
        cycle, phases = self.phases([keys.PointerStep((1, 2), None, 0)])

        phases.due(0.0)

        for now in range(1, 400, 2):
            self.click_through(phases, self.POSITION, float(now))
            self.click_through(phases, self.ARROW, float(now + 1))

        self.assertEqual(phases.progress, (0, 200))

    def test_done_by_hand_or_by_the_count_begins_the_next_step_with_a_delay_before_its_action(self):
        cycle, phases = self.phases([keys.PointerStep((1, 2), None, 1), keys.PointerStep((3, 4), 1, 0)])

        phases.first = False
        phases.due(0.0)
        self.click_through(phases, self.POSITION, 1.0)
        self.click_through(phases, self.ARROW, 2.0)

        self.assertEqual(phases.due(3.0), self.DONE)

        cycle.advance()  # what clicking Done does
        phases.completed(self.DONE, 3.0)

        self.assertIsNone(phases.due(3.5))  # the next step begins here
        self.assertIsNone(phases.due(4.4))
        self.assertEqual(phases.due(4.5), self.ACTION)  # a delay after the begin that was seen at 3.5

    def test_restart_begins_the_step_again_with_its_clicks_counted_from_zero(self):
        cycle, phases = self.phases([keys.PointerStep((1, 2), None, 2)])

        phases.first = False
        phases.due(0.0)
        self.click_through(phases, self.POSITION, 1.0)

        self.assertEqual(phases.progress, (0, 1))

        phases.restart()
        cycle.reset()  # what the engine does with it

        phases.due(100.0)  # begins again at 100

        self.assertEqual(phases.progress, (0, 0))

        self.click_through(phases, self.POSITION, 101.0)
        self.click_through(phases, self.ARROW, 102.0)
        self.click_through(phases, self.POSITION, 103.0)  # the second of two: the one made before the restart is not counted
        self.click_through(phases, self.ARROW, 104.0)

        self.assertEqual(phases.due(105.0), self.DONE)

    def test_every_wait_is_one_of_the_delays_picked_again_each_time_before_the_action_between_the_clicks_and_the_arrows_and_before_done(self):
        cycle = keys.PointerCycle([keys.PointerStep((1, 2), 1, 5)], [1.0, 2.0, 3.0], 0, random.Random(7))
        phases = keys.PointerPhases(cycle)

        phases.first = False

        now, last, seen = 0.0, 0.0, []

        while len(seen) < 12:
            now = round(now + 0.01, 2)
            what = phases.due(now)

            if what:
                seen.append((what, round(now - last, 2)))
                phases.completed(what, now)

                last = now

        self.assertEqual([what for what, _wait in seen], [self.ACTION] + [self.POSITION, self.ARROW] * 5 + [self.DONE])  # in that order, and one at a time

        for what, wait in seen:
            self.assertTrue(any(0 <= wait - delay <= 0.011 for delay in (1.0, 2.0, 3.0)), (what, wait))  # each of the three is waited, to the poll

        self.assertGreaterEqual(len({round(wait) for _what, wait in seen}), 2, seen)  # and it is picked again each time, not once

    def test_the_default_delays_of_the_tab_are_1_3_1_6_and_1_9_seconds_and_the_keys_keep_theirs(self):
        self.assertEqual(keys.parse_delays(keys.POINTER_DELAYS), [1.3, 1.6, 1.9])
        self.assertEqual(keys.parse_delays(keys.DEFAULT_PRESS_DELAYS), [1.2, 1.4])

    def test_the_other_key_of_the_cycle_is_the_right_arrow(self):
        cycle = keys.PointerCycle([keys.PointerStep((1, 2), None, 0)], [1.0])

        self.assertEqual(cycle.then_code, keys.KEY_CODES["right"])


class SpokenCountTest(unittest.TestCase):
    def presses(self, spoken, count, number=1):
        return [spoken.pressed(number) for _ in range(count)]

    def test_saying_every_press_says_one_two_three(self):
        self.assertEqual(self.presses(keys.SpokenCount([1]), 5), [1, 2, 3, 4, 5])

    def test_one_fixed_number_says_every_that_many_presses(self):
        self.assertEqual(self.presses(keys.SpokenCount([3]), 9), [None, None, 3, None, None, 6, None, None, 9])

    def test_what_is_said_is_the_true_count_not_the_number_of_times_it_was_said(self):
        said = [value for value in self.presses(keys.SpokenCount([2]), 8) if value]

        self.assertEqual(said, [2, 4, 6, 8])

    def test_the_gaps_between_the_times_it_is_said_come_from_the_list(self):
        spoken = keys.SpokenCount(keys.SAY_EVERY, random.Random(5))
        said = [value for value in self.presses(spoken, 400) if value]
        gaps = [b - a for a, b in zip([0] + said, said)]

        self.assertEqual(set(gaps), {2, 3, 4, 5})  # only those, and all four over a long run
        self.assertIn(said[0], (2, 3, 4, 5))  # the first time is after 2, 3, 4 or 5 presses too

    def test_the_same_number_goes_on_counting_across_runs(self):
        spoken = keys.SpokenCount([1])

        self.assertEqual(self.presses(spoken, 3), [1, 2, 3])
        # the keys are cancelled and started again with the same number: nothing touches the count
        self.assertEqual(self.presses(spoken, 2), [4, 5])

    def test_a_change_of_the_number_counts_from_one_again(self):
        spoken = keys.SpokenCount([1])

        self.assertEqual(self.presses(spoken, 3, number=1), [1, 2, 3])
        self.assertEqual(self.presses(spoken, 3, number=2), [1, 2, 3])  # the next number: from one
        self.assertEqual(self.presses(spoken, 2, number=2), [4, 5])  # and on, while it stays

    def test_it_does_not_matter_how_the_number_came_to_change(self):
        """Typed into the field or moved on by Opt+/: the count only ever sees the new number."""
        spoken = keys.SpokenCount([1])

        self.presses(spoken, 4, number=4)

        self.assertEqual(self.presses(spoken, 2, number=1), [1, 2])  # 4 is followed by 1, and that is a change too

    def test_a_number_that_comes_back_counts_from_one_again(self):
        spoken = keys.SpokenCount([1])

        self.presses(spoken, 5, number=1)
        self.presses(spoken, 2, number=2)

        self.assertEqual(self.presses(spoken, 2, number=1), [1, 2])

    def test_the_first_press_ever_counts_from_one(self):
        self.assertEqual(self.presses(keys.SpokenCount([1]), 2, number=3), [1, 2])

    def test_a_change_of_number_picks_a_fresh_gap(self):
        spoken = keys.SpokenCount([3])

        self.presses(spoken, 2, number=1)  # one press short of being said

        self.assertEqual(self.presses(spoken, 3, number=2), [None, None, 3])

    def test_nothing_but_a_change_of_number_resets_it(self):
        spoken = keys.SpokenCount([1])

        self.presses(spoken, 3)

        self.assertFalse(hasattr(spoken, "reset"))  # one place decides: the number that changed
        self.assertEqual(self.presses(spoken, 1), [4])


class SayEveryTest(unittest.TestCase):
    def test_the_count_is_said_after_two_to_five_presses(self):
        self.assertEqual(keys.SAY_EVERY, (2, 3, 4, 5))

    def test_what_is_said_is_always_exactly_the_number_of_presses_so_far(self):
        spoken = keys.SpokenCount(keys.SAY_EVERY, random.Random(11))

        for presses in range(1, 501):
            count = spoken.pressed(1)

            if count is not None:
                self.assertEqual(count, presses)  # the 10th press is said as ten, never as eleven

    def test_the_words_said_are_the_words_of_that_number(self):
        spoken = keys.SpokenCount(keys.SAY_EVERY, random.Random(3))

        for presses in range(1, 200):
            count = spoken.pressed(1)

            if count is not None:
                self.assertEqual(keys.number_words(count), keys.number_words(presses))

        self.assertEqual(keys.number_words(10), "ten")
        self.assertEqual(keys.number_words(11), "eleven")


class NoShadowingTest(unittest.TestCase):
    """The windows and systems import names from their own modules and define many of their own: one must never hide the other."""

    def test_nothing_defined_in_a_module_hides_a_name_it_imports(self):
        import ast

        for name in ("qt_app.py", "mac_system.py"):
            tree = ast.parse((SOURCE / name).read_text(encoding="utf-8"))
            imported, defined = {}, {}

            for node in tree.body:
                if isinstance(node, ast.ImportFrom):
                    for alias in node.names:
                        imported[alias.asname or alias.name] = node.module
                elif isinstance(node, (ast.FunctionDef, ast.ClassDef)):
                    defined[node.name] = node.lineno
                elif isinstance(node, ast.Assign):
                    for target in node.targets:
                        for part in ast.walk(target):
                            if isinstance(part, ast.Name):
                                defined[part.id] = node.lineno

            hidden = {item: (imported[item], defined[item]) for item in imported if item in defined}

            self.assertEqual(hidden, {}, f"defined again in {name}, so the import is not what runs: {{name: (module, line)}}")


class ParseClockTest(unittest.TestCase):
    def test_minutes_and_seconds(self):
        self.assertEqual(keys.parse_clock("00:03"), 3)
        self.assertEqual(keys.parse_clock("00:59"), 59)
        self.assertEqual(keys.parse_clock("01:00"), 60)
        self.assertEqual(keys.parse_clock("1:30"), 90)
        self.assertEqual(keys.parse_clock("0:5"), 5)
        self.assertEqual(keys.parse_clock("99:59"), 99 * 60 + 59)

    def test_plain_seconds_are_fine_too(self):
        self.assertEqual(keys.parse_clock("3"), 3)
        self.assertEqual(keys.parse_clock("45"), 45)
        self.assertEqual(keys.parse_clock("90"), 90)

    def test_empty_and_zero_mean_off(self):
        for text in ("", "   ", "00:00", "0:0", "0", "00"):
            self.assertEqual(keys.parse_clock(text), 0, repr(text))

    def test_spaces_around_do_no_harm(self):
        self.assertEqual(keys.parse_clock("  00:03  "), 3)

    def test_anything_else_is_refused(self):
        for text in ("00:60", "00:75", "1:2:3", "abc", "00:3.5", "3.5", "-1", "-00:03", ":", "::", "00:", ":03", "100:00",
                     "00:003", "١٢", "²", "00 :03", "00;03", "1h"):
            with self.assertRaises(ValueError, msg=repr(text)) as raised:
                keys.parse_clock(text)

            self.assertIn("minutes and seconds", str(raised.exception))

    def test_the_default_is_off(self):
        self.assertEqual(keys.parse_clock(keys.DEFAULT_TIMER), 0)


def steps_of(seconds, entries=(2, 1, 1, 1)):
    """Steps with the keys 1, 2, 3...: the time of each, and the shortcut each fires when it begins (the old fixed ones by default)."""
    return [keys.Step(18 + number, entry, wait) for number, (wait, entry) in enumerate(zip(seconds, entries))]


class PhasesTest(unittest.TestCase):
    def play(self, seconds, until, step=0.1, start=0, by_hand=(), entries=(2, 1, 1, 1)):
        """Look every `step` seconds, as the loop does, for `until` seconds. The list goes on by itself when Opt+/ fires, and
        `by_hand` lists the times Opt+/ is pressed by hand. Returns [(time, shortcut index), ...]."""
        steps = steps_of(seconds, entries)
        cycle = keys.KeyCycle(steps, [1.0], 124, [1.0], start)
        phases = keys.Phases(steps)
        fired = []
        now = 0.0
        by_hand = list(by_hand)

        while now <= until + 1e-9:
            if by_hand and now >= by_hand[0]:
                by_hand.pop(0)
                fired.append((round(now, 1), keys.ADVANCE))
                cycle.advance()

            while True:  # the loop looks again at once after Opt+/ moved on
                got = phases.due(cycle.index, cycle.generation, now)

                for index in got:
                    fired.append((round(now, 1), index))

                    if index == keys.ADVANCE:
                        cycle.advance()

                if keys.ADVANCE not in got:
                    break

            now = round(now + step, 3)

        return fired

    def test_which_shortcut_is_which(self):
        names = [name for name, _code, _next in keys.SHORTCUTS]

        self.assertEqual([names[index] for index in keys.ENTRY_CHOICES if index is not None], ["Opt+.", "Opt+,"])
        self.assertEqual(names[keys.ADVANCE], "Opt+/")

    def test_the_entry_waits_a_second_and_opt_slash_comes_when_the_time_is_up(self):
        self.assertEqual(self.play([3, 3, 3, 3], until=4.0, start=0, step=1.0), [(1.0, 2), (3.0, 0), (4.0, 1)])

    def test_the_entry_does_not_come_at_once(self):
        steps = steps_of([5])
        phases = keys.Phases(steps)

        self.assertEqual(phases.due(0, 0, 0.0), [])
        self.assertEqual(phases.due(0, 0, 0.99), [])
        self.assertEqual(phases.due(0, 0, 1.0), [2])

    def test_each_step_has_its_own_time_and_its_own_entry(self):
        # times 3, 2, 4, 5 and entries Opt+, / Opt+. / none / Opt+.: each phase begins when the one before is left
        fired = self.play([3, 2, 4, 5], until=20.0, start=0, step=1.0, entries=(2, 1, None, 1))

        self.assertEqual(fired, [
            (1.0, 2), (3.0, 0),    # step 1 began at 0: its entry a second later, Opt+/ after its 3 s
            (4.0, 1), (5.0, 0),    # step 2 began at 3: its own entry, and 2 s
            (9.0, 0),              # step 3 began at 5 and has no entry: Opt+/ after its 4 s
            (10.0, 1), (14.0, 0),  # step 4 began at 9: entry, and 5 s
            (15.0, 2), (17.0, 0),  # back to step 1, which began at 14: the same as the first time
            (18.0, 1), (19.0, 0),  # step 2 again, from 17
        ])

    def test_after_the_last_step_it_goes_back_to_the_first_and_the_round_goes_on(self):
        fired = self.play([3, 3, 3], until=30.0, start=0, step=1.0, entries=(2, 1, 1))
        entries = [index for _time, index in fired if index != keys.ADVANCE]

        self.assertEqual(entries[:7], [2, 1, 1, 2, 1, 1, 2])

    def test_the_time_of_a_step_counts_from_when_its_phase_began(self):
        fired = self.play([5, 7, 9, 11], until=13.0, start=0, step=1.0)
        advances = [time for time, index in fired if index == keys.ADVANCE]

        self.assertEqual(advances, [5.0, 12.0])  # 5, then 7 after that: 12, not 5 + 7 + the seconds of the entry

    def test_the_entry_fires_once_per_phase_not_again_while_it_lasts(self):
        self.assertEqual(self.play([60, 60, 60, 60], until=50.0, start=1, step=1.0), [(1.0, 1)])

    def test_a_step_with_no_time_is_never_left_by_itself_but_still_has_its_entry(self):
        self.assertEqual(self.play([0, 3, 3, 3], until=60.0, start=0, step=1.0), [(1.0, 2)])

    def test_a_step_with_no_time_in_the_middle_stops_the_round_there(self):
        fired = self.play([2, 0, 2, 2], until=30.0, start=0, step=1.0)

        self.assertEqual(fired, [(1.0, 2), (2.0, 0), (3.0, 1)])  # on step 2 it stays

    def test_with_every_time_at_zero_and_no_entry_nothing_fires_by_itself(self):
        self.assertEqual(self.play([0, 0, 0, 0], until=60.0, start=0, step=1.0, entries=(None, None, None, None)), [])

    def test_a_step_that_has_an_entry_fires_it_even_when_no_time_is_set(self):
        self.assertEqual(self.play([0, 0, 0, 0], until=60.0, start=2, step=1.0), [(1.0, 1)])  # the entry is what the person asked for

    def test_a_step_with_no_entry_fires_none(self):
        fired = self.play([4, 4], until=9.0, start=0, step=1.0, entries=(None, None))

        self.assertEqual(fired, [(4.0, 0), (8.0, 0)])

    def test_opt_slash_by_hand_begins_the_next_phase_and_its_time_starts_again(self):
        # step 1 has 10 s; Opt+/ by hand at 4 begins step 2, which is left 10 s after that, at 14, not at 10
        fired = self.play([10, 10, 10, 10], until=14.5, start=0, step=0.5, by_hand=[4.0])

        self.assertEqual(fired, [(1.0, 2), (4.0, 0), (5.0, 1), (14.0, 0)])

    def test_a_phase_left_before_its_entry_never_fires_it(self):
        # Opt+/ by hand at 0.5, within the second the entry of step 1 waits: only step 2 has its entry fired
        fired = self.play([10, 10, 10, 10], until=3.0, start=0, step=0.5, by_hand=[0.5])

        self.assertEqual(fired, [(0.5, 0), (1.5, 1)])

    def test_the_step_the_run_starts_at_is_the_first_phase(self):
        phases = keys.Phases(steps_of([5, 5, 5, 5]))

        self.assertEqual(phases.due(2, 0, 0.0), [])
        self.assertEqual(phases.due(2, 0, 1.0), [1])  # the third step: Opt+.

    def test_a_time_of_one_second_fires_the_entry_and_then_the_advance_together_in_that_order(self):
        phases = keys.Phases(steps_of([1, 1, 1, 1]))

        self.assertEqual(phases.due(0, 0, 0.0), [])
        self.assertEqual(phases.due(0, 0, 1.0), [2, keys.ADVANCE])

    def test_a_late_look_fires_once_and_does_not_rush_the_next_phase(self):
        phases = keys.Phases(steps_of([3, 3, 3, 3]))

        phases.due(0, 0, 0.0)

        self.assertEqual(phases.due(0, 0, 100.0), [2, keys.ADVANCE])  # the machine slept
        self.assertEqual(phases.due(0, 0, 100.0), [])  # once
        self.assertEqual(phases.due(1, 1, 100.0), [])  # step 2 begins from now
        self.assertEqual(phases.due(1, 1, 100.9), [])
        self.assertEqual(phases.due(1, 1, 101.0), [1])
        self.assertEqual(phases.due(1, 1, 102.9), [])
        self.assertEqual(phases.due(1, 1, 103.0), [keys.ADVANCE])

    def test_asking_again_at_the_same_moment_gives_nothing_more(self):
        phases = keys.Phases(steps_of([5, 5, 5, 5]))

        self.assertEqual(phases.due(0, 0, 1.0), [])
        self.assertEqual(phases.due(0, 0, 2.0), [2])
        self.assertEqual(phases.due(0, 0, 2.0), [])

    def test_a_new_run_begins_with_its_entry_again(self):
        first = keys.Phases(steps_of([30, 30, 30, 30]))

        first.due(1, 0, 0.0)
        first.due(1, 0, 1.0)

        second = keys.Phases(steps_of([30, 30, 30, 30]))

        self.assertEqual(second.due(1, 0, 50.0), [])
        self.assertEqual(second.due(1, 0, 51.0), [1])

    def test_a_list_of_one_step_begins_its_phase_again_each_time_it_is_left(self):
        steps = [keys.Step(18, 1, 3)]
        cycle = keys.KeyCycle(steps, [1.0], 124, [1.0])
        phases = keys.Phases(steps)
        fired = []

        for tick in range(0, 12):
            now = float(tick)

            while True:
                got = phases.due(cycle.index, cycle.generation, now)

                for index in got:
                    fired.append((now, index))

                    if index == keys.ADVANCE:
                        cycle.advance()

                if keys.ADVANCE not in got:
                    break

        self.assertEqual(fired, [(1.0, 1), (3.0, 0), (4.0, 1), (6.0, 0), (7.0, 1), (9.0, 0), (10.0, 1)])  # the entry again each round

    def test_the_wait_before_an_entry_is_a_second(self):
        self.assertEqual(keys.ENTRY_DELAY, 1.0)

    def test_it_has_no_active_switch_any_more(self):
        self.assertFalse(hasattr(keys.Phases(steps_of([0])), "active"))  # what a step fires is told by the step itself


class RestartTest(unittest.TestCase):
    def test_the_count_restarts_even_when_the_step_is_the_same(self):
        spoken = keys.SpokenCount([1])

        for _ in range(5):
            spoken.pressed(3)

        spoken.restart()

        self.assertEqual([spoken.pressed(3), spoken.pressed(3)], [1, 2])  # same step, from one

    def test_a_restarted_count_picks_a_fresh_gap(self):
        spoken = keys.SpokenCount([3])

        spoken.pressed(1)
        spoken.pressed(1)  # one press short of being said
        spoken.restart()

        self.assertEqual([spoken.pressed(1) for _ in range(3)], [None, None, 3])

    def test_a_restarted_phase_counts_its_time_from_zero_again(self):
        phases = keys.Phases(steps_of([10, 10, 10, 10]))

        phases.due(1, 0, 0.0)
        phases.due(1, 0, 1.0)  # its entry fired

        phases.restart()

        self.assertEqual(phases.due(1, 0, 6.0), [])  # a new phase begins now, at 6
        self.assertEqual(phases.due(1, 0, 7.0), [1])  # its entry, a second later, again
        self.assertEqual(phases.due(1, 0, 15.9), [])
        self.assertEqual(phases.due(1, 0, 16.0), [keys.ADVANCE])  # 10 s after the restart, not after the first start

    def test_a_restarted_phase_for_another_step_begins_with_that_steps_entry(self):
        phases = keys.Phases(steps_of([10, 10, 10, 10]))

        phases.due(2, 0, 0.0)
        phases.restart()
        phases.due(0, 1, 5.0)

        self.assertEqual(phases.due(0, 1, 6.0), [2])  # the first step: Opt+,

    def test_restarting_a_phase_with_nothing_to_fire_fires_nothing(self):
        phases = keys.Phases(steps_of([0, 0], entries=(None, None)))

        phases.restart()

        self.assertEqual(phases.due(0, 0, 100.0), [])


class StateRowsTest(unittest.TestCase):
    def test_a_saved_list_comes_back_as_it_was(self):
        rows = [("1", None, "00:10"), ("a", 1, "01:30"), ("space", 2, "00:00")]

        self.assertEqual(keys.rows_from_state({"steps": keys.state_from_rows(rows)}), rows)

    def test_the_rows_kept_are_plain_data(self):
        self.assertEqual(keys.state_from_rows([("1", 1, "00:05")]), [{"key": "1", "entry": 1, "time": "00:05"}])

    def test_with_nothing_saved_it_is_the_first_run_list(self):
        for state in ({}, None, "x", {"steps": []}, {"steps": "no"}, {"steps": [{"key": "ab"}]}, {"keyboard": 1}):
            self.assertEqual(keys.rows_from_state(state), list(keys.DEFAULT_ROWS), state)

    def test_a_row_that_makes_no_sense_is_left_out_and_the_rest_stay(self):
        saved = [{"key": "1", "entry": None, "time": "00:10"}, {"key": "zz", "entry": None, "time": "00:10"}, {"key": "2", "entry": 3, "time": "00:10"},
                 {"key": "3", "entry": 1, "time": "00:99"}, {"key": 3, "entry": 1, "time": "00:10"}, "x", {"key": "b", "entry": 2, "time": "00:20"}]

        self.assertEqual(keys.rows_from_state({"steps": saved}), [("1", None, "00:10"), ("b", 2, "00:20")])

    def test_an_entry_that_moves_on_is_not_accepted_and_nor_is_a_flag(self):
        for entry in (3, -1, True, "Alt+.", 1.0, 4):
            self.assertIsNone(keys.valid_row({"key": "1", "entry": entry, "time": "00:05"}), entry)

    def test_no_more_rows_than_the_limit_are_taken(self):
        saved = [{"key": "1", "entry": None, "time": "00:05"}] * (keys.MAX_STEPS + 5)

        self.assertEqual(len(keys.rows_from_state({"steps": saved})), keys.MAX_STEPS)

    def test_a_saved_step_that_started_with_opt_slash_keeps_its_key_and_its_time_and_starts_with_nothing(self):
        saved = {"steps": [{"key": "a", "entry": 0, "time": "00:30"}, {"key": "b", "entry": 1, "time": "00:10"}, {"key": "c", "entry": 2, "time": "00:20"}]}

        self.assertEqual(keys.rows_from_state(saved), [("a", None, "00:30"), ("b", 1, "00:10"), ("c", 2, "00:20")])

    def test_a_saved_step_with_an_entry_that_is_not_a_choice_is_still_left_out(self):
        saved = {"steps": [{"key": "a", "entry": 3, "time": "00:30"}, {"key": "b", "entry": True, "time": "00:10"}, {"key": "c", "entry": "1", "time": "00:20"}]}

        self.assertEqual(keys.rows_from_state(saved), list(keys.DEFAULT_ROWS))  # none is good: the first-run list

    def test_a_file_of_the_first_version_becomes_four_rows_with_the_entries_the_numbers_had(self):
        rows = keys.rows_from_state({"phase_timers": ["00:10", "00:05", "00:00", "00:20"], "press": "2"})

        self.assertEqual(rows, [("1", 2, "00:10"), ("2", 1, "00:05"), ("3", 1, "00:00"), ("4", 1, "00:20")])

    def test_when_every_time_of_the_first_version_was_off_no_entry_fires_by_itself_as_before(self):
        rows = keys.rows_from_state({"phase_timers": ["00:00"] * 4})

        self.assertEqual(rows, [("1", None, "00:00"), ("2", None, "00:00"), ("3", None, "00:00"), ("4", None, "00:00")])

    def test_a_first_version_time_that_made_no_sense_is_off(self):
        rows = keys.rows_from_state({"phase_timers": ["00:10", "x", 5, None]})

        self.assertEqual([clock for _key, _entry, clock in rows], ["00:10", "00:00", "00:00", "00:00"])

    def test_a_short_first_version_list_is_filled_with_off(self):
        self.assertEqual(len(keys.rows_from_state({"phase_timers": ["00:10"]})), 4)

    def test_the_new_list_wins_over_the_old_times_when_both_are_there(self):
        rows = keys.rows_from_state({"steps": [{"key": "a", "entry": None, "time": "00:07"}], "phase_timers": ["00:10"] * 4})

        self.assertEqual(rows, [("a", None, "00:07")])

    def test_the_first_run_list_is_two_steps_with_no_entry_and_no_time(self):
        self.assertEqual(keys.DEFAULT_ROWS, (("1", None, "00:00"), ("2", None, "00:00")))

    def test_every_default_row_is_accepted_by_the_parsers(self):
        for key, entry, clock in keys.DEFAULT_ROWS:
            keys.parse_step(key, "none" if entry is None else keys.SHORTCUTS[entry][0], clock)


class BindingsTest(unittest.TestCase):
    """The shortcuts as the person sets them: modifiers and a key, written for each system, checked, and kept in the settings."""

    def test_the_three_of_a_first_run_are_option_with_slash_period_and_comma_as_the_old_names_and_codes_say(self):
        self.assertEqual(len(keys.DEFAULT_BINDINGS), len(keys.SHORTCUTS))

        for binding, (name, code, _next) in zip(keys.DEFAULT_BINDINGS, keys.SHORTCUTS):
            self.assertEqual(binding.mods, frozenset({"alt"}))
            self.assertEqual(binding.text(True), name)
            self.assertEqual(keys.SHORTCUT_KEY_CODES[binding.key], code)

    def test_a_shortcut_is_written_for_the_system_it_is_on(self):
        binding = keys.Binding(frozenset({"alt"}), "/")

        self.assertEqual((binding.text(True), binding.text(False)), ("Opt+/", "Alt+/"))
        self.assertEqual(keys.Binding(frozenset({"cmd"}), "5").text(True), "Cmd+5")
        self.assertEqual(keys.Binding(frozenset({"cmd"}), "5").text(False), "Win+5")

    def test_the_modifiers_are_written_in_one_order_and_a_letter_is_a_capital(self):
        for mods in ({"shift", "ctrl", "alt", "cmd"}, {"cmd", "alt", "shift", "ctrl"}):
            self.assertEqual(keys.Binding(frozenset(mods), "k").text(True), "Ctrl+Opt+Shift+Cmd+K")

        self.assertEqual(keys.Binding(frozenset({"alt", "shift"}), ";").text(True), "Opt+Shift+;")  # a sign is as it is

    def test_the_keys_a_shortcut_may_use_are_distinct_and_have_a_code_each(self):
        codes = list(keys.SHORTCUT_KEY_CODES.values())

        self.assertEqual(len(codes), len(set(codes)))
        self.assertEqual(len(keys.SHORTCUT_KEY_CODES), 26 + 10 + 11)  # letters, digits and eleven signs
        self.assertTrue(all(name in keys.SHORTCUT_KEY_CODES for name in "abcxyz019/.,;'[]\\-=`"))
        self.assertNotIn("space", keys.SHORTCUT_KEY_CODES)  # the keys the steps press by name are not here, but the letters and digits are in both
        self.assertEqual(keys.SHORTCUT_KEY_CODES["a"], keys.KEY_CODES["a"])

    def test_a_shortcut_needs_a_modifier_and_a_key_it_knows(self):
        mine = list(keys.DEFAULT_BINDINGS)

        self.assertIn("Hold Ctrl, Opt, Shift or Cmd", keys.binding_error(keys.Binding(frozenset(), "k"), mine, 0, True))
        self.assertIn("Hold Ctrl, Alt, Shift or Win", keys.binding_error(keys.Binding(frozenset(), "k"), mine, 0, False))
        self.assertEqual(keys.binding_error(keys.Binding(frozenset({"alt"}), "space"), mine, 0, True), "That key cannot be a shortcut")
        self.assertIsNone(keys.binding_error(keys.Binding(frozenset({"ctrl", "shift"}), "k"), mine, 0, True))

    def test_two_shortcuts_cannot_be_the_same_and_the_message_says_which(self):
        mine = list(keys.DEFAULT_BINDINGS)

        self.assertEqual(keys.binding_error(keys.Binding(frozenset({"alt"}), "."), mine, 0, True), "Opt+. is already Retry")
        self.assertEqual(keys.binding_error(keys.Binding(frozenset({"alt"}), ","), mine, 1, False), "Alt+, is already Practice")
        self.assertIsNone(keys.binding_error(keys.Binding(frozenset({"alt"}), "/"), mine, 0, True))  # its own is no clash
        self.assertIsNone(keys.binding_error(keys.Binding(frozenset({"alt", "shift"}), "."), mine, 0, True))  # another modifier is another shortcut

    def test_the_settings_keep_the_shortcuts_and_give_them_back(self):
        mine = [keys.Binding(frozenset({"ctrl", "shift"}), "k"), keys.Binding(frozenset({"alt"}), "j"), keys.Binding(frozenset({"cmd", "alt"}), "9")]
        kept = keys.state_from_bindings(mine)

        self.assertEqual(kept[0], {"mods": ["ctrl", "shift"], "key": "k"})  # in the order they are written
        self.assertEqual(keys.bindings_from_state(kept), mine)
        self.assertEqual(keys.bindings_from_state(keys.state_from_bindings(keys.DEFAULT_BINDINGS)), list(keys.DEFAULT_BINDINGS))

    def test_settings_that_make_no_sense_bring_back_the_three_of_a_first_run(self):
        good = keys.state_from_bindings(keys.DEFAULT_BINDINGS)
        defaults = list(keys.DEFAULT_BINDINGS)

        for bad in (
            None, "alt+/", [], good[:2], good + good[:1], [1, 2, 3], [{"mods": "alt", "key": "/"}] + good[1:], [{"mods": ["alt"], "key": 5}] + good[1:],
            [{"mods": [], "key": "/"}] + good[1:],  # no modifier
            [{"mods": ["alt"], "key": "space"}] + good[1:],  # a key that cannot be one
            [{"mods": ["hyper"], "key": "/"}] + good[1:],  # a modifier nobody has
            [good[0], good[0], good[2]],  # two the same
        ):
            self.assertEqual(keys.bindings_from_state(bad), defaults, bad)


class SpotsTest(unittest.TestCase):
    ROWS = [("1", 1, "00:10"), ("2", 2, "00:20"), ("3", 1, "00:05"), ("4", None, "00:00")]

    def test_each_shortcut_has_a_role_and_a_sentence(self):
        self.assertEqual(keys.SHORTCUT_ROLES, ("Done", "Retry", "Practice"))
        self.assertEqual(len(keys.SHORTCUT_ABOUT), len(keys.SHORTCUTS))
        self.assertIn("next step", keys.SHORTCUT_ABOUT[keys.ADVANCE])  # the one that moves on says so (Done)
        self.assertTrue(keys.SHORTCUTS[keys.ADVANCE][2])

    def test_the_box_says_where_the_spot_is(self):
        self.assertEqual(keys.position_text((640, 360)), "X=640, Y=360")
        self.assertEqual(keys.position_text((0, 5)), "X=0, Y=5")
        self.assertEqual(keys.position_text(None), "X=0, Y=0")  # a spot that is not set still shows its numbers

    def test_a_spot_on_another_screen_may_have_a_negative_coordinate(self):
        self.assertEqual(keys.position_text((-1280, 200)), "X=-1280, Y=200")

    def test_steps_are_named_in_words(self):
        self.assertEqual(keys.step_list([2]), "step 2")
        self.assertEqual(keys.step_list([1, 3]), "steps 1 and 3")
        self.assertEqual(keys.step_list([1, 2, 4]), "steps 1, 2 and 4")

    def test_opt_slash_is_used_at_the_end_of_every_step_and_by_no_step_that_starts_with_it(self):
        self.assertEqual(keys.spot_users(self.ROWS, 0), "the end of every step")
        self.assertEqual(keys.spot_users([("1", None, "00:05")], 0), "the end of every step")

    def test_the_other_shortcuts_are_used_by_the_steps_that_start_with_them(self):
        self.assertEqual(keys.spot_users(self.ROWS, 1), "steps 1 and 3 (on start)")
        self.assertEqual(keys.spot_users(self.ROWS, 2), "step 2 (on start)")

    def test_a_shortcut_a_step_starts_with_and_that_has_no_spot_is_missing(self):
        self.assertEqual(keys.missing_spots(self.ROWS, [(1, 1), None, (3, 3)]), [(1, [1, 3])])
        self.assertEqual(keys.missing_spots(self.ROWS, [None, None, None]), [(1, [1, 3]), (2, [2])])

    def test_nothing_is_missing_when_the_spots_are_set_or_no_step_starts_with_them(self):
        self.assertEqual(keys.missing_spots(self.ROWS, [(1, 1), (2, 2), (3, 3)]), [])
        self.assertEqual(keys.missing_spots([("1", None, "00:05")], [None, None, None]), [])  # opt+/ at the end alone is no reason

    def test_the_warning_names_the_steps(self):
        self.assertEqual(keys.warning_text([2]), "\u26a0 step 2 uses it")
        self.assertEqual(keys.warning_text([1, 3]), "\u26a0 steps 1 and 3 use it")


if __name__ == "__main__":
    unittest.main()
