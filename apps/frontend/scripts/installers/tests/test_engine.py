"""Tests for the loop that runs the keys (engine.py), with a clock that is not real: every scenario runs at once.

Nothing of an operating system is in the loop, so these are the same tests on every system.
"""

from pathlib import Path
import random
import sys
import threading
import unittest

SOURCE = Path(__file__).resolve().parents[3] / "public" / "auto-gplx"

sys.path.insert(0, str(SOURCE))

import engine  # noqa: E402
import key_sequence as keys  # noqa: E402

A, B, C = (100, 110), (200, 210), (300, 310)  # the spots of Opt+/, Opt+. and Opt+,


class FakeSystem:
    """A system with a clock of its own: waiting moves the clock, and nothing really sleeps."""

    def __init__(self, stop_at, held=(), modifier=(), refresh_at=None, refresh=None):
        self.asked_about = []  # the bindings each look at the shortcuts was told of
        self.time = 0.0
        self.stop_at = stop_at
        self.held = held  # [(shortcut index, from, to)]: a shortcut held by hand
        self.modifier = modifier  # [(from, to)]: the modifier held
        self.refresh_at = refresh_at
        self.refresh = refresh
        self.log = []

    def now(self):
        return self.time

    def wait(self, cancel, seconds):
        if cancel.is_set():
            return True

        if self.time + seconds >= self.stop_at:
            self.time = self.stop_at
            cancel.set()

            return True

        self.time += seconds

        if self.refresh_at is not None and self.time >= self.refresh_at:
            self.refresh_at = None

            self.refresh.set()

        return False

    def note(self, kind, what=None):
        self.log.append((round(self.time, 2), kind, what))

    def press_key(self, name):
        self.note("key", name)

    def click(self, x, y):
        self.note("click", (x, y))

    def shortcuts_down(self, bindings):
        self.asked_about.append(list(bindings))

        return [any(i == index and start <= self.time < end for index, start, end in self.held) for i in range(3)]

    def modifier_down(self):
        return any(start <= self.time < end for start, end in self.modifier)

    def ping(self):
        self.note("ping")

    def say(self, words):
        self.note("say", words)

    def show_step(self, index):
        self.note("number", index + 1)  # the tests speak of the first step as 1, the way the old numbers went


OLD_ENTRIES = (2, 1, 1, 1)  # Opt+, for the first step and Opt+. for the rest: what the four numbers used to fire


def steps_for(timers, entries=None):
    """Steps with the keys 1, 2, 3...: with no entries given, the old ones when some time is set, and none when every time is 0."""
    if entries is None:
        entries = OLD_ENTRIES if any(timers) else (None,) * len(timers)

    return [keys.Step(18 + number, entry, wait) for number, (wait, entry) in enumerate(zip(timers, entries))]


def run(stop_at, number=1, press=(0.3,), then=(0.6,), timers=(0, 0, 0, 0), positions=(A, B, C), count=False,
        say_every=(1,), spoken=None, start_delay=0.0, entries=None, bindings=None, seen=None, **options):
    """Run the loop until `stop_at` seconds. Returns (what the system saw, the Press number at the end). `seen`: a list that is given
    what the system was asked about the shortcuts."""
    refresh = threading.Event()
    system = FakeSystem(stop_at, refresh=refresh, **options)
    steps = steps_for(timers, entries)
    cycle = keys.KeyCycle(steps, list(press), keys.KEY_CODES["right"], list(then), number - 1)
    spoken = spoken or keys.SpokenCount(say_every)
    the_engine = engine.KeysEngine(system, cycle, list(positions), keys.Phases(steps), spoken, refresh,
                                   lambda: count, start_delay, bindings)

    the_engine.run(threading.Event())

    if seen is not None:
        seen.extend(system.asked_about)

    return system.log, cycle.index + 1


def of(log, kind):
    return [(time, what) for time, k, what in log if k == kind]


class KeyLoopTest(unittest.TestCase):
    def test_the_keys_alternate_each_after_its_own_delay(self):
        log, _number = run(2.0, press=(0.3,), then=(0.6,))

        self.assertEqual(of(log, "key"), [(0.3, "1"), (0.9, "right"), (1.2, "1"), (1.8, "right")])

    def test_the_delay_of_one_key_does_not_add_to_the_next(self):
        log, _number = run(2.0, press=(1.0,), then=(2.0,))
        presses = of(log, "key")

        self.assertEqual(presses[:2], [(1.0, "1")])  # only one key by 2.0 s: 1.0 + 2.0 = 3.0 is where the second is
        self.assertEqual(run(3.2, press=(1.0,), then=(2.0,))[0][:2], [(1.0, "key", "1"), (3.0, "key", "right")])

    def test_each_key_waits_a_delay_from_its_own_list(self):
        log, _number = run(60.0, press=(0.2, 0.3, 0.4), then=(0.5, 0.6, 0.7))
        stamps = [time for time, _kind, _what in log if _kind == "key"]
        names = [what for _time, kind, what in log if kind == "key"]
        gaps = [round(b - a, 1) for a, b in zip(stamps, stamps[1:])]
        before_then = [gap for gap, name in zip(gaps, names[1:]) if name == "right"]
        before_press = [gap for gap, name in zip(gaps, names[1:]) if name == "1"]

        self.assertTrue(set(before_then) <= {0.5, 0.6, 0.7})
        self.assertTrue(set(before_press) <= {0.2, 0.3, 0.4})

    def test_the_first_key_waits_for_the_start_delay_too(self):
        log, _number = run(2.0, press=(0.3,), then=(0.6,), start_delay=1.0)

        self.assertEqual(of(log, "key")[0], (1.3, "1"))

    def test_cancelled_during_the_start_delay_nothing_is_pressed(self):
        log, _number = run(0.5, start_delay=1.0)

        self.assertEqual(log, [])

    def test_a_key_that_is_not_a_digit_is_pressed_by_its_name(self):
        refresh = threading.Event()
        system = FakeSystem(1.5, refresh=refresh)
        steps = steps_for((0, 0, 0, 0))
        cycle = keys.KeyCycle(steps, [0.3], keys.parse_key("space"), [0.3], 2)

        engine.KeysEngine(system, cycle, [A, B, C], keys.Phases(steps), keys.SpokenCount([1]), refresh, lambda: False, 0.0).run(threading.Event())

        self.assertEqual(of(system.log, "key")[:2], [(0.3, "3"), (0.6, "space")])


class ShortcutTest(unittest.TestCase):
    def test_the_system_is_asked_about_the_shortcuts_the_engine_was_given_at_every_look(self):
        mine = [keys.Binding(frozenset({"ctrl", "shift"}), "k"), keys.Binding(frozenset({"alt"}), "j"), keys.Binding(frozenset({"cmd"}), "9")]
        seen = []

        run(0.5, bindings=mine, seen=seen)

        self.assertGreater(len(seen), 3)  # at the start and on every look after it
        self.assertTrue(all(asked == mine for asked in seen))

    def test_with_none_given_the_shortcuts_are_the_three_of_a_first_run(self):
        seen = []

        run(0.3, seen=seen)

        self.assertTrue(all(asked == list(keys.DEFAULT_BINDINGS) for asked in seen))

    def test_opt_slash_by_hand_clicks_its_spot_and_goes_to_the_next_number_and_begins_the_round_again(self):
        log, number = run(3.0, held=[(0, 1.0, 1.05)])

        self.assertEqual(of(log, "click"), [(1.0, A)])
        self.assertEqual(of(log, "number"), [(1.0, 2)])
        self.assertEqual(number, 2)
        self.assertEqual(of(log, "key")[:3], [(0.3, "1"), (0.9, "right"), (1.3, "2")])  # the number key, after its own delay

    def test_the_other_two_click_and_leave_the_round_as_it_is(self):
        plain = of(run(3.0)[0], "key")

        for index, spot in ((1, B), (2, C)):
            log, number = run(3.0, held=[(index, 1.0, 1.05)])

            self.assertEqual(of(log, "click"), [(1.0, spot)])
            self.assertEqual(of(log, "number"), [])
            self.assertEqual(number, 1)
            self.assertEqual(of(log, "key"), plain)  # not a key later or sooner

    def test_with_no_spot_saved_opt_slash_moves_the_number_and_the_others_do_nothing(self):
        log, number = run(3.0, held=[(0, 1.0, 1.05)], positions=(None, None, None))

        self.assertEqual(of(log, "click"), [])
        self.assertEqual(number, 2)

        log, number = run(3.0, held=[(1, 1.0, 1.05), (2, 1.5, 1.55)], positions=(None, None, None))

        self.assertEqual((of(log, "click"), number), ([], 1))

    def test_a_shortcut_held_for_a_long_time_clicks_once(self):
        log, _number = run(3.0, held=[(1, 1.0, 2.0)])

        self.assertEqual(of(log, "click"), [(1.0, B)])

    def test_the_click_waits_for_the_modifier_to_come_up(self):
        log, _number = run(3.0, held=[(1, 0.5, 0.55)], modifier=[(0.45, 1.0)])

        self.assertEqual(of(log, "click"), [(1.0, B)])

    def test_but_not_for_longer_than_the_limit(self):
        log, _number = run(3.0, held=[(1, 0.5, 0.55)], modifier=[(0.45, 50.0)])

        self.assertEqual(of(log, "click"), [(1.1, B)])  # 0.5 + MODIFIER_WAIT

    def test_cancelled_while_waiting_for_the_modifier_nothing_is_clicked(self):
        log, _number = run(0.8, held=[(1, 0.5, 0.55)], modifier=[(0.45, 50.0)])

        self.assertEqual(of(log, "click"), [])

    def test_by_hand_there_is_no_sound(self):
        log, _number = run(3.0, held=[(0, 1.0, 1.05), (1, 1.5, 1.55)])

        self.assertEqual(of(log, "ping"), [])

    def test_two_shortcuts_together_both_run_in_order(self):
        log, _number = run(2.0, held=[(1, 1.0, 1.05), (2, 1.0, 1.05)])

        self.assertEqual(of(log, "click"), [(1.0, B), (1.0, C)])


class PhasesTest(unittest.TestCase):
    TIMERS = (3, 2, 2, 2)

    def test_the_example_each_entry_a_second_after_its_number_begins_and_opt_slash_when_its_time_is_up(self):
        log, number = run(11.0, number=1, timers=self.TIMERS, start_delay=0.05)
        clicks = of(log, "click")

        self.assertEqual(
            [(round(time), spot) for time, spot in clicks],
            [(1, C), (3, A), (4, B), (5, A), (6, B), (7, A), (8, B), (9, A), (10, C)],
        )
        self.assertEqual(number, 1)  # 4 was followed by 1

    def test_the_gaps_between_opt_slash_are_the_times_of_the_numbers(self):
        log, _number = run(11.0, number=1, timers=self.TIMERS, start_delay=0.05)
        advances = [time for time, spot in of(log, "click") if spot == A]

        self.assertEqual([round(b - a, 1) for a, b in zip(advances, advances[1:])], [2.0, 2.0, 2.0])

    def test_each_automatic_click_has_a_sound_and_the_number_is_shown(self):
        log, _number = run(11.0, number=1, timers=self.TIMERS, start_delay=0.05)

        self.assertEqual(len(of(log, "ping")), len(of(log, "click")))  # a sound for each, as no two fire together here
        self.assertEqual([what for _time, what in of(log, "number")], [2, 3, 4, 1])

    def test_a_number_typed_before_start_begins_with_its_own_entry(self):
        log, _number = run(2.0, number=3, timers=(5, 5, 5, 5), start_delay=0.05)
        [(when, spot)] = of(log, "click")

        self.assertEqual(spot, B)  # number 3: Opt+.
        self.assertAlmostEqual(when, 0.05 + engine.POLL + keys.ENTRY_DELAY)  # the first look begins the phase

    def test_with_every_time_at_zero_nothing_fires_by_itself(self):
        log, _number = run(20.0, number=1, timers=(0, 0, 0, 0))

        self.assertEqual((of(log, "click"), of(log, "ping")), ([], []))

    def test_opt_slash_by_hand_begins_the_next_phase_and_its_time_starts_again(self):
        # number 1 has 10 s; Opt+/ by hand at 4 begins number 2, which is left 10 s after that, at 14
        log, _number = run(15.0, number=1, timers=(10, 10, 10, 10), held=[(0, 4.0, 4.05)])
        advances = [time for time, spot in of(log, "click") if spot == A]

        self.assertEqual([round(time) for time in advances], [4, 14])

    def test_a_manual_click_and_the_phase_do_not_double_when_they_come_together(self):
        log, number = run(4.0, number=1, timers=(2, 2, 2, 2), held=[(0, 2.0, 2.05)], start_delay=0.0)

        self.assertEqual([what for _time, what in of(log, "number")], [2])  # one advance, not two
        self.assertEqual(number, 2)


class CountTest(unittest.TestCase):
    def test_every_press_of_the_other_key_is_said_when_the_gap_is_one(self):
        log, _number = run(3.0, count=True, say_every=(1,))

        self.assertEqual([what for _time, what in of(log, "say")], ["one", "two", "three"])

    def test_nothing_is_said_when_the_count_is_off(self):
        log, _number = run(5.0, count=False)

        self.assertEqual(of(log, "say"), [])

    def test_what_is_said_is_always_the_number_of_presses_so_far(self):
        spoken = keys.SpokenCount(keys.SAY_EVERY, random.Random(8))
        log, _number = run(120.0, count=True, spoken=spoken, press=(0.1,), then=(0.1,))
        pressed = 0
        checked = 0

        for _time, kind, what in log:
            if kind == "key" and what == "right":
                pressed += 1
            elif kind == "say":
                self.assertEqual(what, keys.number_words(pressed))

                checked += 1

        self.assertGreater(checked, 50)

    def test_the_gaps_between_the_times_it_is_said_come_from_the_list(self):
        spoken = keys.SpokenCount(keys.SAY_EVERY, random.Random(2))
        log, _number = run(200.0, count=True, spoken=spoken, press=(0.1,), then=(0.1,))
        presses = 0
        gaps = []
        last = 0

        for _time, kind, what in log:
            if kind == "key" and what == "right":
                presses += 1
            elif kind == "say":
                gaps.append(presses - last)

                last = presses

        self.assertTrue(set(gaps) <= {2, 3, 4, 5})
        self.assertEqual(set(gaps), {2, 3, 4, 5})

    def test_the_count_goes_on_across_two_runs_with_the_same_number(self):
        spoken = keys.SpokenCount([1])
        first, _ = run(2.0, count=True, spoken=spoken)
        second, _ = run(2.0, count=True, spoken=spoken)

        self.assertEqual([what for _t, what in of(first, "say")], ["one", "two"])
        self.assertEqual([what for _t, what in of(second, "say")], ["three", "four"])

    def test_opt_slash_counts_from_one_again_because_the_number_changed(self):
        # "1" at .3, "right" at .9 (one); Opt+/ at 1.6 -> number 2: "2" at 1.9, "right" at 2.5 (one again), "right" at 3.4 (two)
        log, _number = run(4.0, count=True, held=[(0, 1.6, 1.65)])

        self.assertEqual([what for _t, what in of(log, "say")], ["one", "one", "two"])
        self.assertEqual(of(log, "number"), [(1.6, 2)])

    def test_the_other_shortcuts_do_not_touch_the_count(self):
        log, _number = run(3.0, count=True, held=[(1, 1.0, 1.05), (2, 1.5, 1.55)])

        self.assertEqual([what for _t, what in of(log, "say")], ["one", "two", "three"])


class RefreshTest(unittest.TestCase):
    def test_refresh_goes_back_to_one_counts_from_one_and_begins_the_round_with_the_number_key(self):
        log, number = run(4.0, number=3, count=True, refresh_at=1.0)
        after = [(time, kind, what) for time, kind, what in log if time > 1.0]

        self.assertEqual(of(log, "number")[0], (1.0, 1))
        self.assertEqual(number, 1)
        self.assertEqual([what for _t, kind, what in after if kind == "key"][:2], ["1", "right"])
        # "3" at .3, "right" at .9 (one) before Refresh; then the count is from one again: 1.9, 2.8 and 3.7
        self.assertEqual([what for _t, what in of(log, "say")], ["one", "one", "two", "three"])

    def test_refresh_makes_the_time_of_the_number_count_from_zero_again(self):
        # number 3 with 3 s: left at about 3 without Refresh; with it at 2, the new phase (number 1, 3 s) is left at 5
        without, _ = run(6.0, number=3, timers=(3, 3, 3, 3), start_delay=0.05)
        refreshed, _ = run(6.0, number=3, timers=(3, 3, 3, 3), start_delay=0.05, refresh_at=2.0)

        self.assertEqual(round(of(without, "click")[1][0]), 3)
        self.assertEqual([round(time) for time, spot in of(refreshed, "click") if spot == A][0], 5)

    def test_refresh_when_the_number_is_already_one_still_starts_over(self):
        log, number = run(7.0, number=1, timers=(3, 3, 3, 3), start_delay=0.05, refresh_at=2.0, count=True)

        self.assertEqual(number, 2)
        self.assertEqual([round(time) for time, spot in of(log, "click") if spot == A], [5])

    def test_refresh_counts_from_one_again_even_when_the_number_did_not_change(self):
        # the number is 1 before and after, so only Refresh itself can start the count again
        log, _number = run(4.0, number=1, count=True, refresh_at=1.0)

        self.assertEqual([what for _t, what in of(log, "say")], ["one", "one", "two", "three"])

    def test_a_refresh_asked_before_the_loop_looks_is_taken_when_it_does(self):
        refresh = threading.Event()

        refresh.set()

        system = FakeSystem(2.0, refresh=refresh)
        steps = steps_for((0, 0, 0, 0))
        cycle = keys.KeyCycle(steps, [0.3], keys.KEY_CODES["right"], [0.3], 3)
        engine.KeysEngine(system, cycle, [A, B, C], keys.Phases(steps), keys.SpokenCount([1]), refresh, lambda: False, 0.0).run(threading.Event())

        self.assertEqual(cycle.index, 0)


def run_steps(stop_at, rows, start=0, press=(0.3,), then=(0.6,), count=False, say_every=(1,), **options):
    """Run a list of steps given as rows (key, entry, seconds) until `stop_at`. Returns (what the system saw, the index at the end)."""
    refresh = threading.Event()
    system = FakeSystem(stop_at, refresh=refresh, **options)
    steps = [keys.parse_step(key, entry, clock) for key, entry, clock in rows]
    cycle = keys.KeyCycle(steps, list(press), keys.KEY_CODES["right"], list(then), start)
    the_engine = engine.KeysEngine(system, cycle, [A, B, C], keys.Phases(steps), keys.SpokenCount(say_every), refresh, lambda: count, 0.0)

    the_engine.run(threading.Event())

    return system.log, cycle.index


def pressed(log):
    return [what for _time, kind, what in log if kind == "key" and what != "right"]


def whole(log, kind):
    """(second, what) of each event of a kind: the first look is a hundredth after the start, so the times are rounded."""
    return [(round(time), what) for time, what in of(log, kind)]


class StepsTest(unittest.TestCase):
    def test_the_list_runs_from_the_top_down_and_the_first_follows_the_last(self):
        rows = [("1", "none", "00:02"), ("2", "none", "00:02"), ("3", "none", "00:02")]
        log, _index = run_steps(8.5, rows)

        self.assertEqual([what for _t, what in of(log, "number")], [2, 3, 1, 2])  # shown as 1, 2, 3, 1, 2
        self.assertEqual(pressed(log)[0], "1")
        self.assertEqual(whole(log, "click"), [(2, A), (4, A), (6, A), (8, A)])

    def test_a_list_of_two_is_all_it_takes_to_have_only_two(self):
        log, index = run_steps(9.5, [("1", "none", "00:03"), ("2", "none", "00:03")])

        self.assertEqual([what for _t, what in of(log, "number")], [2, 1, 2])
        self.assertEqual(index, 1)
        self.assertEqual(sorted(set(pressed(log))), ["1", "2"])  # no 3 and no 4

    def test_the_key_of_a_step_can_be_any_key_the_engine_knows_a_letter_for_example(self):
        log, _index = run_steps(3.0, [("a", "none", "00:00")], press=(0.3,), then=(0.6,))

        self.assertEqual(pressed(log)[:3], ["a", "a", "a"])  # the key, the other key, the key ...

    def test_each_step_fires_the_entry_it_has_and_none_fires_what_it_does_not(self):
        rows = [("1", "Alt+,", "00:03"), ("2", "none", "00:03"), ("3", "Alt+.", "00:03")]
        log, _index = run_steps(10.0, rows)

        # step 1 at 0: its entry a second later (Alt+, = C) and Opt+/ at 3; step 2 has no entry, and Opt+/ at 6;
        # step 3 at 6: its entry (Alt+. = B) a second later and Opt+/ at 9
        self.assertEqual(whole(log, "click"), [(1, C), (3, A), (6, A), (7, B), (9, A)])

    def test_a_step_cannot_start_with_opt_slash_since_that_is_what_ends_every_step(self):
        with self.assertRaises(ValueError):
            keys.parse_step("1", "Alt+/", "00:00")

    def test_the_list_goes_on_by_itself_only_when_a_time_is_up_with_opt_slash_clicking_its_spot_then(self):
        log, index = run_steps(3.5, [("1", "none", "00:02"), ("2", "none", "00:00"), ("3", "none", "00:00")])

        self.assertEqual(whole(log, "click"), [(2, A)])  # once, at the end of the first step
        self.assertEqual(index, 1)  # and the second step (the index of it) is where it stays: no time
        self.assertEqual(len(of(log, "ping")), 1)  # told by a click sound, as every command that fires by itself

    def test_an_entry_fires_even_when_the_step_has_no_time(self):
        log, _index = run_steps(6.0, [("1", "Alt+.", "00:00")])

        self.assertEqual(whole(log, "click"), [(1, B)])  # once: the step stays

    def test_a_step_with_no_time_and_no_entry_does_nothing_by_itself(self):
        log, _index = run_steps(6.0, [("1", "none", "00:00"), ("2", "Alt+.", "00:00")])

        self.assertEqual(of(log, "click"), [])
        self.assertEqual(of(log, "ping"), [])

    def test_a_list_of_one_begins_again_each_time_its_time_is_up_with_its_entry(self):
        log, _index = run_steps(9.5, [("1", "Alt+,", "00:03")])

        self.assertEqual(whole(log, "click"), [(1, C), (3, A), (4, C), (6, A), (7, C), (9, A)])

    def test_the_count_starts_again_when_a_list_of_one_comes_round(self):
        log, _index = run_steps(9.0, [("1", "none", "00:03")], count=True)

        # the other key is pressed 3 times a round (at .9, 1.8 and 2.7 s), and each round counts from one
        self.assertEqual([what for _t, what in of(log, "say")][:6], ["one", "two", "three", "one", "two", "three"])

    def test_it_starts_at_the_step_it_is_given(self):
        log, _index = run_steps(2.0, [("1", "none", "00:00"), ("2", "none", "00:00"), ("3", "none", "00:00")], start=2)

        self.assertEqual(pressed(log)[0], "3")

    def test_refresh_goes_back_to_the_first_step_of_the_list(self):
        rows = [("1", "none", "00:00"), ("2", "none", "00:00"), ("3", "none", "00:00")]
        log, index = run_steps(3.0, rows, start=2, refresh_at=1.0)

        self.assertEqual(index, 0)
        self.assertEqual(of(log, "number")[0], (1.0, 1))  # step 1 is shown
        self.assertEqual([what for time, kind, what in log if kind == "key" and time > 1.0][:2], ["1", "right"])  # the round begins again with its key

    def test_opt_slash_by_hand_goes_to_the_next_step_of_the_list_and_the_count_starts_again(self):
        rows = [("1", "none", "00:00"), ("2", "none", "00:00")]
        log, index = run_steps(4.0, rows, count=True, held=[(0, 1.6, 1.65)])

        self.assertEqual(index, 1)
        self.assertEqual([what for _t, what in of(log, "say")], ["one", "one", "two"])  # the other key pressed once, then twice, since the step began


P1, P2, P3 = (11, 12), (21, 22), (31, 32)  # where the steps of a Pointer list click
R = "right"  # the key the Pointer tab presses after each click of the position


def run_pointer(stop_at, rows, delays=(0.3,), count=False, say_every=(1,), start=0, positions=(A, B, C), start_delay=1.0, phases_out=None, rng=None, **options):
    """Run the loop of the Pointer tab until `stop_at` seconds from pressing Start, over `rows` of (position, entry, times). The engine begins after
    `start_delay`, as the app does (the second that it waits to step aside). Returns what the system saw, and the index of the step. `phases_out`: a list
    that is given the phases of the run, to look at what they say of the step at the end."""
    refresh = threading.Event()
    system = FakeSystem(stop_at, refresh=refresh, **options)
    steps = [keys.PointerStep(position, entry, times) for position, entry, times in rows]
    cycle = keys.PointerCycle(steps, list(delays), start, rng=rng or random)
    phases = keys.PointerPhases(cycle, waited=start_delay)
    the_engine = engine.PointerEngine(system, cycle, list(positions), phases, keys.SpokenCount(say_every), refresh, lambda: count, start_delay)

    the_engine.run(threading.Event())

    if phases_out is not None:
        phases_out.append(phases)

    return system.log, cycle.index


def clicks(log):
    """[(time, where)] of every click, in order."""
    return of(log, "click")


def moves(log):
    """[(time, what)] of everything the run did to the screen and the keyboard, in order: where it clicked, or "right" for the arrow."""
    return [(time, what) for time, kind, what in log if kind in ("click", "key")]


class PointerLoopTest(unittest.TestCase):
    def assertTimes(self, actual, expected, delta=0.09):  # each thing comes up to a poll (0.01 s) late and what follows it is counted from there
        self.assertEqual(len(actual), len(expected), actual)

        for found, wanted in zip(actual, expected):
            self.assertAlmostEqual(found, wanted, delta=delta, msg=(actual, expected))

    # ----- one step: the action, then the position and the right arrow again and again, one by one

    def test_the_action_is_first_then_the_position_then_the_right_arrow_and_so_on_each_counted_from_the_end_of_the_one_before(self):
        log, _index = run_pointer(2.3, [(P1, 2, 0)])

        found = moves(log)

        self.assertEqual([what for _time, what in found], [C, P1, R, P1, R])
        self.assertTimes([time for time, _what in found], [1.0, 1.3, 1.6, 1.9, 2.2])  # the delay of the position is counted from the action, the arrow's from the click

    def test_the_wait_before_the_first_action_is_counted_from_start_and_the_second_the_app_waits_is_part_of_it(self):
        log, _index = run_pointer(3.5, [(P1, 1, 0)], delays=(1.6,))

        self.assertTimes([time for time, _what in moves(log)], [1.6, 3.2], delta=0.1)  # the action 1.6 s after Start (not 1.0 + 1.6), the position a delay after it

    def test_a_long_delay_is_waited_in_full_after_the_action(self):
        log, _index = run_pointer(5.5, [(P1, 1, 0)], delays=(1.2,))

        self.assertEqual([what for _time, what in moves(log)], [B, P1, R, P1])
        self.assertTimes([time for time, _what in moves(log)], [1.2, 2.4, 3.6, 4.8])  # 1.2 s after Start, then 1.2 s after each

    def test_a_step_with_no_action_counts_the_position_from_its_beginning(self):
        log, _index = run_pointer(2.0, [(P1, None, 0)])

        self.assertEqual([what for _time, what in moves(log)], [P1, R, P1])
        self.assertTimes([time for time, _what in moves(log)], [1.3, 1.6, 1.9])

    def test_the_delay_is_one_of_the_list_each_time_and_not_added_to_the_next(self):
        log, _index = run_pointer(4.0, [(P1, None, 0)], delays=(0.5,))

        self.assertTimes([time for time, _what in moves(log)], [1.5, 2.0, 2.5, 3.0, 3.5])

    def test_the_right_arrow_follows_every_click_of_the_position_and_the_click_every_arrow_strictly_one_after_the_other(self):
        log, _index = run_pointer(6.0, [(P1, None, 0)])

        found = [what for _time, what in moves(log)]

        self.assertGreater(len(found), 10)
        self.assertEqual(found, [P1, R] * (len(found) // 2) + ([P1] if len(found) % 2 else []))

    def test_every_wait_is_one_of_the_delays_picked_again_each_time_and_nothing_is_closer_to_what_came_before(self):
        log, _index = run_pointer(60.0, [(P1, 2, 3), (P2, 1, 2), (P3, None, 2)], delays=(0.3, 0.6), positions=(A, B, C), rng=random.Random(4))

        found = moves(log)
        gaps = [later[0] - earlier[0] for earlier, later in zip(found, found[1:])]

        self.assertGreater(len(found), 40)

        for gap in gaps:
            self.assertTrue(any(-1e-9 <= gap - delay <= 0.03 for delay in (0.3, 0.6)), gap)  # the action, the clicks, the arrows and Done: all of them, one of the two

        self.assertEqual({round(gap, 1) for gap in gaps}, {0.3, 0.6})  # and both were picked

    def test_every_click_and_key_is_apart_from_the_one_before_by_a_delay_never_less(self):
        log, _index = run_pointer(40.0, [(P1, 2, 4), (P2, 1, 3), (P3, None, 5)], delays=(0.7, 0.9), positions=(A, B, C))

        times = [time for time, _what in moves(log)]
        gaps = [later - earlier for earlier, later in zip(times, times[1:])]

        self.assertGreater(len(times), 20)
        self.assertGreaterEqual(min(gaps), 0.65, gaps)  # (a poll of 0.01 s apart in the count): nothing was counted while another thing waited

    # ----- the end of a step: its clicks are made

    def test_when_the_clicks_asked_for_are_made_the_arrow_of_the_last_is_pressed_and_done_is_clicked_a_delay_after_it_and_the_next_step_begins(self):
        log, index = run_pointer(5.0, [(P1, None, 3), (P2, None, 0)])

        found = moves(log)
        done = [time for time, what in found if what == A]
        last_arrow = [time for time, what in found if what == R][2]

        self.assertEqual([what for _time, what in found if what in (P1, R)][:6], [P1, R, P1, R, P1, R])  # three clicks, each with its arrow, the last too
        self.assertEqual(len([1 for _time, what in found if what == P1]), 3)  # as many as it was asked, and no more
        self.assertEqual(len(done), 1)
        self.assertAlmostEqual(done[0], 3.1, delta=0.06)  # the last arrow is at 2.8, and Done a delay after it
        self.assertAlmostEqual(done[0] - last_arrow, 0.3, delta=0.04)
        self.assertEqual(index, 1)
        self.assertEqual([(round(time, 1), number) for time, number in of(log, "number")], [(3.1, 2)])

    def test_a_step_of_one_click_is_the_action_the_click_the_arrow_and_done(self):
        log, _index = run_pointer(4.0, [(P1, 1, 1), (P2, None, 0)])

        self.assertEqual([what for _time, what in moves(log)][:4], [B, P1, R, A])
        self.assertTimes([time for time, _what in moves(log)][:4], [1.0, 1.3, 1.6, 1.9])

    def test_the_action_and_the_arrow_and_done_are_not_clicks_of_the_count_of_the_step(self):
        log, _index = run_pointer(4.0, [(P1, 1, 2), (P2, None, 0)])

        self.assertEqual([what for _time, what in clicks(log) if what == P1], [P1, P1])  # it was asked two: the action and Done are other clicks, not counted

    def test_the_next_step_waits_a_delay_for_its_action_and_then_counts_its_position_from_the_action(self):
        log, _index = run_pointer(7.0, [(P1, None, 2), (P2, 1, 0)])

        found = [(time, what) for time, what in moves(log) if time > 2.6]  # (Done of the first step is at 2.5)
        times = [time for time, _what in found][:4]

        self.assertEqual([what for _time, what in found][:4], [B, P2, R, P2])  # Retry, then its position and the arrow
        self.assertAlmostEqual(times[0], 2.8, delta=0.06)  # Done at 2.5, and a delay to Retry
        self.assertTrue(all(0.3 <= later - earlier <= 0.33 for earlier, later in zip(times, times[1:])), times)  # each counted from the one before

    def test_after_the_last_step_it_is_the_first_again_forever_with_its_action_a_delay_after_done(self):
        log, index = run_pointer(12.0, [(P1, 2, 2), (P2, None, 2)], positions=(A, B, C))

        numbers = [number for _time, number in of(log, "number")]

        self.assertGreaterEqual(len(numbers), 3)
        self.assertEqual(numbers, [2 if place % 2 == 0 else 1 for place in range(len(numbers))])  # and so on, forever

        dones = [time for time, spot in clicks(log) if spot == A]
        practices = [time for time, spot in clicks(log) if spot == C]

        self.assertAlmostEqual(practices[1] - dones[1], 0.3, delta=0.06)  # the first step came back with Done, and its action a delay after it

    def test_a_step_with_zero_clicks_stays_until_done_is_pressed_by_hand_which_is_clicked_at_once(self):
        log, index = run_pointer(5.0, [(P1, None, 0), (P2, 1, 0)], held=[(0, 2.0, 2.05)])

        done = [time for time, spot in clicks(log) if spot == A]

        self.assertEqual(len(done), 1)
        self.assertAlmostEqual(done[0], 2.0, delta=0.05)  # by hand: no delay to wait
        self.assertEqual(index, 1)
        self.assertEqual([spot for time, spot in clicks(log) if time < 2.0], [P1] * 2)  # at 1.3 and 1.9, with the arrow between
        self.assertAlmostEqual([time for time, spot in clicks(log) if spot == B][0], 2.3, delta=0.06)  # and the next step waits its delay as ever

    def test_done_by_hand_in_the_middle_of_a_step_begins_the_next_with_its_clicks_counted_from_zero(self):
        phases_out = []
        log, index = run_pointer(3.4, [(P1, None, 5), (P2, None, 2)], held=[(0, 2.0, 2.05)], phases_out=phases_out)

        self.assertEqual(len([1 for _time, spot in clicks(log) if spot == P2]), 2)  # two of the second step (at 2.3 and 2.9), whatever the first had made
        self.assertEqual(phases_out[0].progress, (1, 2))

    # ----- the progress the window shows

    def test_the_progress_of_the_step_is_how_many_clicks_it_has_made_and_it_stays_when_done_is_clicked(self):
        phases_out = []

        run_pointer(2.5, [(P1, None, 0)], phases_out=phases_out)  # the clicks are at 1.3 and 1.9, with the arrow between

        self.assertEqual(phases_out[0].progress, (0, 2))

        phases_out = []

        run_pointer(2.7, [(P1, None, 2), (P2, None, 0)], phases_out=phases_out)  # Done is at 2.5: the second step has made none yet (its first is at 2.8)

        self.assertEqual(phases_out[0].progress, (1, 0))

    # ----- by hand, and the rest

    def test_a_shortcut_by_hand_clicks_at_once_and_leaves_the_round_where_it_is_and_only_done_moves_on(self):
        log, index = run_pointer(4.0, [(P1, None, 0), (P2, None, 0)], held=[(2, 2.0, 2.05)])

        self.assertIn(C, [spot for _time, spot in clicks(log)])
        self.assertEqual(index, 0)
        self.assertEqual(of(log, "number"), [])

    def test_the_automatic_action_and_done_ring_a_click_and_the_clicks_and_arrows_do_not(self):
        log, _index = run_pointer(5.5, [(P1, 1, 2), (P2, None, 0)])

        pings = [time for time, kind, _what in log if kind == "ping"]

        self.assertEqual(len(pings), 2)  # the action, and Done
        self.assertAlmostEqual(pings[0], 1.0, delta=0.05)
        self.assertAlmostEqual(pings[1], 2.5, delta=0.06)

    def test_an_action_pressed_by_hand_as_it_fires_is_not_clicked_twice(self):
        log, _index = run_pointer(2.0, [(P1, 1, 0)], held=[(1, 1.005, 1.05)])

        self.assertEqual([spot for _time, spot in clicks(log) if spot == B], [B])

    def test_a_click_waits_for_the_modifier_to_come_up_so_it_is_no_modified_click_and_what_follows_is_counted_from_it(self):
        log, _index = run_pointer(3.0, [(P1, None, 0)], modifier=[(1.2, 1.5)])

        self.assertEqual([what for _time, what in moves(log)][:2], [P1, R])
        self.assertTimes([time for time, _what in moves(log)][:2], [1.5, 1.8])  # the click was due at 1.3, waits until the modifier is up at 1.5, and the arrow is 0.3 s after it

    def test_but_not_for_longer_than_the_limit(self):
        log, _index = run_pointer(3.0, [(P1, None, 0)], modifier=[(0.0, 50.0)])

        self.assertAlmostEqual(clicks(log)[0][0], 1.3 + 0.6, delta=0.05)  # 0.6 s of waiting at most

    def test_cancelled_while_it_waits_for_the_modifier_nothing_is_clicked_or_counted(self):
        phases_out = []
        log, _index = run_pointer(1.6, [(P1, None, 0)], modifier=[(0.0, 50.0)], count=True, phases_out=phases_out)

        self.assertEqual(clicks(log), [])
        self.assertEqual(of(log, "say"), [])
        self.assertEqual(phases_out[0].progress, (0, 0))  # and it is not a click of the step

    def test_cancelled_during_the_start_delay_nothing_is_clicked(self):
        log, _index = run_pointer(0.5, [(P1, 1, 0)])

        self.assertEqual(moves(log), [])

    def test_every_click_of_the_position_is_counted_and_the_count_said_but_not_the_action_or_the_arrow_or_done(self):
        log, _index = run_pointer(3.0, [(P1, 1, 0)], count=True)

        self.assertEqual([what for _time, what in of(log, "say")], ["one", "two", "three"])  # the clicks at 1.3, 1.9 and 2.5

    def test_nothing_is_said_when_the_count_is_off(self):
        log, _index = run_pointer(2.5, [(P1, None, 0)])

        self.assertEqual(of(log, "say"), [])

    def test_the_count_starts_again_with_each_step(self):
        log, _index = run_pointer(5.0, [(P1, None, 2), (P2, None, 0)], count=True, positions=(None, None, None))

        self.assertEqual([what for _time, what in of(log, "say")], ["one", "two", "one", "two", "three", "four"])  # two clicks of the first step, then four of the second

    def test_a_run_begins_at_the_step_it_is_given_with_no_delay_more_than_the_start_asks(self):
        log, _index = run_pointer(2.5, [(P1, None, 0), (P2, None, 0), (P3, 2, 0)], start=2)

        self.assertEqual([spot for _time, spot in clicks(log)][:2], [C, P3])
        self.assertAlmostEqual(clicks(log)[0][0], 1.0, delta=0.05)  # the second it waited to step aside was the wait of its action (the delay is shorter than a second)

    def test_refresh_goes_back_to_the_first_step_counts_its_delay_again_and_its_clicks_from_zero(self):
        phases_out = []
        log, index = run_pointer(5.0, [(P1, 1, 0), (P2, None, 0)], start=1, refresh_at=2.0, phases_out=phases_out)

        self.assertEqual(index, 0)
        self.assertAlmostEqual(of(log, "number")[0][0], 2.0, delta=0.05)
        self.assertEqual(of(log, "number")[0][1], 1)
        self.assertAlmostEqual([time for time, spot in clicks(log) if spot == B][0], 2.3, delta=0.06)  # a delay after the refresh, as for any step that begins
        self.assertEqual(phases_out[0].progress[0], 0)


class DefaultsTest(unittest.TestCase):
    def test_the_start_delay_is_a_second(self):
        self.assertEqual(engine.START_DELAY, 1.0)

    def test_the_modifier_wait_is_a_little_over_half_a_second(self):
        self.assertEqual(engine.MODIFIER_WAIT, 0.6)


if __name__ == "__main__":
    unittest.main()
