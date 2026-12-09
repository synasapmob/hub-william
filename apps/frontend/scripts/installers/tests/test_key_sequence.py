"""Tests for the Keyboard tab of Auto GPLX: the parts that need no macOS (key_sequence.py)."""

from pathlib import Path
import random
import sys
import unittest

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

    def test_anything_else_is_refused_with_what_to_use(self):
        for text in ("", "  ", "a", "12", "10", "ctrl", "arrow", "-1"):
            with self.assertRaises(ValueError, msg=repr(text)) as raised:
                keys.parse_key(text)

            self.assertIn("arrow", str(raised.exception))

    def test_no_two_names_share_a_key_code(self):
        codes = list(keys.KEY_CODES.values())

        self.assertEqual(len(codes), len(set(codes)))


class ParseDelaysTest(unittest.TestCase):
    def test_the_defaults_are_the_delays_asked_for(self):
        self.assertEqual(keys.parse_delays(keys.DEFAULT_PRESS_DELAYS), [1.2, 1.5, 1.7])
        self.assertEqual(keys.parse_delays(keys.DEFAULT_THEN_DELAYS), [0.5, 0.8, 1.0])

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


class ParseNumberTest(unittest.TestCase):
    def test_one_to_four_are_the_numbers(self):
        self.assertEqual([keys.parse_number(text) for text in ("1", "2", "3", "4")], [1, 2, 3, 4])
        self.assertEqual(keys.parse_number("  3  "), 3)

    def test_every_number_has_its_key_code(self):
        self.assertEqual(keys.NUMBER_CODES, {1: 18, 2: 19, 3: 20, 4: 21})

    def test_anything_else_is_refused(self):
        for text in ("", "0", "5", "9", "-1", "1.5", "a", "12", "arrow-right"):
            with self.assertRaises(ValueError, msg=repr(text)) as raised:
                keys.parse_number(text)

            self.assertIn("1 to 4", str(raised.exception))


class KeyCycleTest(unittest.TestCase):
    def cycle(self, number=1, rng=None):
        return keys.KeyCycle(number, [1.2, 1.5, 1.7], 124, [0.5, 0.8, 1.0], rng or random.Random(3))

    def test_the_number_comes_first_and_then_the_other_key_and_round_again(self):
        cycle = self.cycle(2)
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
        cycle = keys.KeyCycle(1, [1.0], 124, [2.0])

        self.assertEqual(cycle.upcoming(), (18, 1.0))

        cycle.pressed()

        self.assertEqual(cycle.upcoming(), (124, 2.0))  # 2 seconds after the number, not 3

    def test_advance_goes_to_the_next_number_and_one_follows_four(self):
        cycle = self.cycle(1)

        self.assertEqual([cycle.advance() for _ in range(6)], [2, 3, 4, 1, 2, 3])

    def test_advance_starts_the_round_again_with_the_number_key(self):
        cycle = self.cycle(1)

        cycle.pressed()  # the other key is next ...

        self.assertEqual(cycle.upcoming()[0], 124)

        cycle.advance()  # ... until Command+.

        self.assertEqual(cycle.upcoming()[0], 19)

    def test_the_other_key_can_be_any_key(self):
        cycle = keys.KeyCycle(4, [1.0], keys.parse_key("space"), [1.0])

        cycle.pressed()

        self.assertEqual(cycle.upcoming()[0], 49)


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
        cycle = keys.KeyCycle(1, [1.0], 124, [1.0])

        self.assertEqual([cycle.pressed() for _ in range(6)], [False, True, False, True, False, True])

    def test_advance_goes_back_to_the_number_key(self):
        cycle = keys.KeyCycle(1, [1.0], 124, [1.0])

        cycle.pressed()
        cycle.advance()

        self.assertFalse(cycle.then_next)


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
    """autogplx.py imports names from its own modules and defines many of its own: one must never hide the other."""

    def test_nothing_defined_in_autogplx_hides_a_name_it_imports(self):
        import ast

        tree = ast.parse((SOURCE / "autogplx.py").read_text(encoding="utf-8"))
        imported, defined = {}, {}

        for node in tree.body:
            if isinstance(node, ast.ImportFrom):
                for alias in node.names:
                    imported[alias.asname or alias.name] = node.module
            elif isinstance(node, (ast.FunctionDef, ast.ClassDef)):
                defined[node.name] = node.lineno
            elif isinstance(node, ast.Assign):
                for target in node.targets:
                    for name in ast.walk(target):
                        if isinstance(name, ast.Name):
                            defined[name.id] = node.lineno

        hidden = {name: (imported[name], defined[name]) for name in imported if name in defined}

        self.assertEqual(hidden, {}, "defined again in autogplx.py, so the import is not what runs: {name: (module, line)}")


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


class PhasesTest(unittest.TestCase):
    def play(self, seconds, until, step=0.1, number=1, by_hand=()):
        """Look every `step` seconds, as the loop does, for `until` seconds. The number goes on by itself when Opt+/
        fires, and `by_hand` lists the times Opt+/ is pressed by hand. Returns [(time, shortcut index), ...]."""
        phases = keys.Phases(seconds)
        fired = []
        now = 0.0
        by_hand = list(by_hand)

        def advance(number):
            return number % keys.MAX_NUMBER + keys.MIN_NUMBER

        while now <= until + 1e-9:
            if by_hand and now >= by_hand[0]:
                by_hand.pop(0)
                fired.append((round(now, 1), keys.ADVANCE))
                number = advance(number)

            while True:  # the loop looks again at once after Opt+/ changed the number
                got = phases.due(number, now)

                for index in got:
                    fired.append((round(now, 1), index))

                    if index == keys.ADVANCE:
                        number = advance(number)

                if keys.ADVANCE not in got:
                    break

            now = round(now + step, 3)

        return fired

    def test_which_shortcut_is_which(self):
        names = [name for name, _code, _next in keys.SHORTCUTS]

        self.assertEqual(names[keys.ENTRY[1]], "Opt+,")
        self.assertEqual([names[keys.ENTRY[number]] for number in (2, 3, 4)], ["Opt+."] * 3)
        self.assertEqual(names[keys.ADVANCE], "Opt+/")

    def test_the_entry_waits_a_second_and_opt_slash_comes_when_the_time_is_up(self):
        self.assertEqual(self.play([3, 3, 3, 3], until=3.05, number=1), [(1.0, 2), (3.0, 0)])

    def test_the_entry_does_not_come_at_once(self):
        phases = keys.Phases([5, 5, 5, 5])

        self.assertEqual(phases.due(1, 0.0), [])
        self.assertEqual(phases.due(1, 0.9), [])
        self.assertEqual(phases.due(1, 1.0), [2])

    def test_each_number_has_its_own_time_and_its_own_entry(self):
        fired = self.play([30, 45, 40, 20], until=140.0, number=1, step=1.0)

        self.assertEqual(
            fired,
            [
                (1.0, 2),     # number 1, after a second: Opt+,
                (30.0, 0),    # its time is up: Opt+/ ...
                (31.0, 1),    # ... number 2 begins, and after a second: Opt+.
                (75.0, 0),    # 45 s after it began
                (76.0, 1),    # number 3: Opt+.
                (115.0, 0),   # 40 s after it began
                (116.0, 1),   # number 4: Opt+.
                (135.0, 0),   # 20 s after it began: 4 is followed by 1 ...
                (136.0, 2),   # ... which goes like the first time: Opt+,
            ],
        )

    def test_after_number_four_it_goes_back_to_one_and_the_round_goes_on(self):
        fired = self.play([3, 3, 3, 3], until=30.0, number=1, step=1.0)
        entries = [index for _time, index in fired if index != keys.ADVANCE]

        self.assertEqual(entries[:6], [2, 1, 1, 1, 2, 1])  # 1, 2, 3, 4, 1, 2

    def test_the_time_of_a_number_counts_from_when_its_phase_began(self):
        fired = self.play([5, 7, 9, 11], until=13.0, number=1, step=1.0)
        advances = [time for time, index in fired if index == keys.ADVANCE]

        self.assertEqual(advances, [5.0, 12.0])  # 5, then 7 after that: 12, not 5 + 7 + the seconds of the entry

    def test_the_entry_fires_once_per_phase_not_again_while_it_lasts(self):
        self.assertEqual(self.play([60, 60, 60, 60], until=50.0, number=2, step=1.0), [(1.0, 1)])

    def test_a_number_with_no_time_is_never_left_by_itself_but_still_has_its_entry(self):
        self.assertEqual(self.play([0, 3, 3, 3], until=60.0, number=1, step=1.0), [(1.0, 2)])

    def test_a_number_with_no_time_in_the_middle_stops_the_round_there(self):
        fired = self.play([2, 0, 2, 2], until=30.0, number=1, step=1.0)

        self.assertEqual(fired, [(1.0, 2), (2.0, 0), (3.0, 1)])  # on number 2 it stays

    def test_with_every_time_at_zero_nothing_fires_by_itself_not_even_an_entry(self):
        self.assertEqual(self.play([0, 0, 0, 0], until=60.0, number=1, step=1.0), [])

    def test_opt_slash_by_hand_begins_the_next_phase_and_its_time_starts_again(self):
        # number 1 has 10 s; Opt+/ by hand at 4 begins number 2, which is left 10 s after that, at 14, not at 10
        fired = self.play([10, 10, 10, 10], until=14.5, number=1, step=0.5, by_hand=[4.0])

        self.assertEqual(fired, [(1.0, 2), (4.0, 0), (5.0, 1), (14.0, 0)])

    def test_a_phase_left_before_its_entry_never_fires_it(self):
        # Opt+/ by hand at 0.5, within the second the entry of number 1 waits: only number 2 has an entry
        fired = self.play([10, 10, 10, 10], until=3.0, number=1, step=0.5, by_hand=[0.5])

        self.assertEqual(fired, [(0.5, 0), (1.5, 1)])

    def test_the_number_typed_in_the_field_before_start_is_the_number_of_the_first_phase(self):
        phases = keys.Phases([5, 5, 5, 5])

        self.assertEqual(phases.due(3, 0.0), [])
        self.assertEqual(phases.due(3, 1.0), [1])  # number 3: Opt+.

    def test_a_time_of_one_second_fires_the_entry_and_then_the_advance_together_in_that_order(self):
        phases = keys.Phases([1, 1, 1, 1])

        self.assertEqual(phases.due(1, 0.0), [])
        self.assertEqual(phases.due(1, 1.0), [2, keys.ADVANCE])

    def test_a_late_look_fires_once_and_does_not_rush_the_next_phase(self):
        phases = keys.Phases([3, 3, 3, 3])

        phases.due(1, 0.0)

        self.assertEqual(phases.due(1, 100.0), [2, keys.ADVANCE])  # the Mac slept
        self.assertEqual(phases.due(1, 100.0), [])  # once
        self.assertEqual(phases.due(2, 100.0), [])  # number 2 begins from now
        self.assertEqual(phases.due(2, 100.9), [])
        self.assertEqual(phases.due(2, 101.0), [1])
        self.assertEqual(phases.due(2, 102.9), [])
        self.assertEqual(phases.due(2, 103.0), [keys.ADVANCE])

    def test_asking_again_at_the_same_moment_gives_nothing_more(self):
        phases = keys.Phases([5, 5, 5, 5])

        self.assertEqual(phases.due(1, 1.0), [])
        self.assertEqual(phases.due(1, 2.0), [2])
        self.assertEqual(phases.due(1, 2.0), [])

    def test_a_new_run_begins_with_its_entry_again(self):
        first = keys.Phases([30, 30, 30, 30])

        first.due(2, 0.0)
        first.due(2, 1.0)

        second = keys.Phases([30, 30, 30, 30])

        self.assertEqual(second.due(2, 50.0), [])
        self.assertEqual(second.due(2, 51.0), [1])

    def test_it_is_active_only_when_some_time_is_set(self):
        self.assertFalse(keys.Phases([0, 0, 0, 0]).active())
        self.assertTrue(keys.Phases([0, 0, 5, 0]).active())

    def test_the_wait_before_an_entry_is_a_second(self):
        self.assertEqual(keys.ENTRY_DELAY, 1.0)


class RestartTest(unittest.TestCase):
    def test_the_count_restarts_even_when_the_number_is_the_same(self):
        spoken = keys.SpokenCount([1])

        for _ in range(5):
            spoken.pressed(3)

        spoken.restart()

        self.assertEqual([spoken.pressed(3), spoken.pressed(3)], [1, 2])  # same number, from one

    def test_a_restarted_count_picks_a_fresh_gap(self):
        spoken = keys.SpokenCount([3])

        spoken.pressed(1)
        spoken.pressed(1)  # one press short of being said
        spoken.restart()

        self.assertEqual([spoken.pressed(1) for _ in range(3)], [None, None, 3])

    def test_a_restarted_phase_counts_its_time_from_zero_again(self):
        phases = keys.Phases([10, 10, 10, 10])

        phases.due(2, 0.0)
        phases.due(2, 1.0)  # its entry fired

        phases.restart()

        self.assertEqual(phases.due(2, 6.0), [])  # a new phase begins now, at 6
        self.assertEqual(phases.due(2, 7.0), [1])  # its entry, a second later, again
        self.assertEqual(phases.due(2, 15.9), [])
        self.assertEqual(phases.due(2, 16.0), [keys.ADVANCE])  # 10 s after the restart, not after the first start

    def test_a_restarted_phase_for_another_number_begins_with_that_numbers_entry(self):
        phases = keys.Phases([10, 10, 10, 10])

        phases.due(3, 0.0)
        phases.restart()
        phases.due(1, 5.0)

        self.assertEqual(phases.due(1, 6.0), [2])  # number 1: Opt+,

    def test_restarting_does_not_make_an_inactive_phases_fire(self):
        phases = keys.Phases([0, 0, 0, 0])

        phases.restart()

        self.assertEqual(phases.due(1, 100.0), [])


if __name__ == "__main__":
    unittest.main()
