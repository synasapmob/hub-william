"""Tests for the loop that runs the steps of the Pointer tab (engine.py), with a clock that is not real: every scenario runs at once.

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
import question_bank  # noqa: E402

A, B, C = (100, 110), (200, 210), (300, 310)  # the spots of Opt+/, Opt+. and Opt+,


class FakeSystem:
    """A system with a clock of its own: waiting moves the clock, and nothing really sleeps."""

    def __init__(self, stop_at, held=(), modifier=(), refresh_at=None, refresh=None, options=None, appears_at=0.0, texts=()):
        self.asked_about = []  # the bindings each look at the shortcuts was told of
        self.options = options or {}  # {number of an answer: where it is}
        self.texts = list(texts)  # what the window says: the question is among it
        self.appears_at = appears_at  # the answers are on the screen from this time on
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

    def find_option(self, number):
        self.note("find", number)

        return self.options.get(number) if self.time >= self.appears_at else None

    def read_texts(self):
        self.note("read")

        return list(self.texts)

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


def of(log, kind):
    return [(time, what) for time, k, what in log if k == kind]


P1, P2, P3 = (11, 12), (21, 22), (31, 32)  # where the steps of a Pointer list click
R = "right"  # the key the Pointer tab presses after each click


def run_pointer(stop_at, rows, delays=(0.3,), count=False, say_every=(1,), start=0, positions=(A, B, C), start_delay=1.0, phases_out=None, rng=None, **options):
    """Run the loop of the Pointer tab until `stop_at` seconds from pressing Start, over `rows` of (the place its answer is at, entry, times). The engine begins after
    `start_delay`, as the app does (the second that it waits to step aside). Returns what the system saw, and the index of the step. `phases_out`: a list
    that is given the phases of the run, to look at what they say of the step at the end."""
    refresh = threading.Event()
    number_of = {}  # a step of the Pointer tab holds the number of an answer: each place the tests click is the answer of a number, found where it is

    for position, _entry, _times in rows:
        number_of.setdefault(position, len(number_of) + 1)

    system = FakeSystem(stop_at, refresh=refresh, options={number: position for position, number in number_of.items()}, **options)
    steps = [keys.Step(number_of[position], entry, times) for position, entry, times in rows]
    cycle = keys.StepCycle(steps, list(delays), start, rng=rng or random)
    phases = keys.StepPhases(cycle, waited=start_delay)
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


class StepLoopCases:
    """What the loop of the steps does. A test says `self.M1` for what the first step clicks, and `self.run_steps` runs the loop."""

    def assertTimes(self, actual, expected, delta=0.09):  # each thing comes up to a poll (0.01 s) late and what follows it is counted from there
        self.assertEqual(len(actual), len(expected), actual)

        for found, wanted in zip(actual, expected):
            self.assertAlmostEqual(found, wanted, delta=delta, msg=(actual, expected))

    # ----- one step: the action, then the position and the right arrow again and again, one by one

    def test_the_action_is_first_then_the_position_then_the_right_arrow_and_so_on_each_counted_from_the_end_of_the_one_before(self):
        log, _index = self.run_steps(2.3, [(self.M1, 2, 0)])

        found = moves(log)

        self.assertEqual([what for _time, what in found], [C, self.M1, R, self.M1, R])
        self.assertTimes([time for time, _what in found], [1.0, 1.3, 1.6, 1.9, 2.2])  # the delay of the position is counted from the action, the arrow's from the click

    def test_the_wait_before_the_first_action_is_counted_from_start_and_the_second_the_app_waits_is_part_of_it(self):
        log, _index = self.run_steps(3.5, [(self.M1, 1, 0)], delays=(1.6,))

        self.assertTimes([time for time, _what in moves(log)], [1.6, 3.2], delta=0.1)  # the action 1.6 s after Start (not 1.0 + 1.6), the position a delay after it

    def test_a_long_delay_is_waited_in_full_after_the_action(self):
        log, _index = self.run_steps(5.5, [(self.M1, 1, 0)], delays=(1.2,))

        self.assertEqual([what for _time, what in moves(log)], [B, self.M1, R, self.M1])
        self.assertTimes([time for time, _what in moves(log)], [1.2, 2.4, 3.6, 4.8])  # 1.2 s after Start, then 1.2 s after each

    def test_a_step_with_no_action_counts_the_position_from_its_beginning(self):
        log, _index = self.run_steps(2.0, [(self.M1, None, 0)])

        self.assertEqual([what for _time, what in moves(log)], [self.M1, R, self.M1])
        self.assertTimes([time for time, _what in moves(log)], [1.3, 1.6, 1.9])

    def test_the_delay_is_one_of_the_list_each_time_and_not_added_to_the_next(self):
        log, _index = self.run_steps(4.0, [(self.M1, None, 0)], delays=(0.5,))

        self.assertTimes([time for time, _what in moves(log)], [1.5, 2.0, 2.5, 3.0, 3.5])

    def test_the_right_arrow_follows_every_click_of_the_position_and_the_click_every_arrow_strictly_one_after_the_other(self):
        log, _index = self.run_steps(6.0, [(self.M1, None, 0)])

        found = [what for _time, what in moves(log)]

        self.assertGreater(len(found), 10)
        self.assertEqual(found, [self.M1, R] * (len(found) // 2) + ([self.M1] if len(found) % 2 else []))

    def test_every_wait_is_one_of_the_delays_picked_again_each_time_and_nothing_is_closer_to_what_came_before(self):
        log, _index = self.run_steps(60.0, [(self.M1, 2, 3), (self.M2, 1, 2), (self.M3, None, 2)], delays=(0.3, 0.6), positions=(A, B, C), rng=random.Random(4))

        found = moves(log)
        gaps = [later[0] - earlier[0] for earlier, later in zip(found, found[1:])]

        self.assertGreater(len(found), 40)

        for gap in gaps:
            self.assertTrue(any(-1e-9 <= gap - delay <= 0.03 for delay in (0.3, 0.6)), gap)  # the action, the clicks, the arrows and Done: all of them, one of the two

        self.assertEqual({round(gap, 1) for gap in gaps}, {0.3, 0.6})  # and both were picked

    def test_every_click_and_key_is_apart_from_the_one_before_by_a_delay_never_less(self):
        log, _index = self.run_steps(40.0, [(self.M1, 2, 4), (self.M2, 1, 3), (self.M3, None, 5)], delays=(0.7, 0.9), positions=(A, B, C))

        times = [time for time, _what in moves(log)]
        gaps = [later - earlier for earlier, later in zip(times, times[1:])]

        self.assertGreater(len(times), 20)
        self.assertGreaterEqual(min(gaps), 0.65, gaps)  # (a poll of 0.01 s apart in the count): nothing was counted while another thing waited

    # ----- the end of a step: its clicks are made

    def test_when_the_clicks_asked_for_are_made_the_arrow_of_the_last_is_pressed_and_done_is_clicked_a_delay_after_it_and_the_next_step_begins(self):
        log, index = self.run_steps(5.0, [(self.M1, None, 3), (self.M2, None, 0)])

        found = moves(log)
        done = [time for time, what in found if what == A]
        last_arrow = [time for time, what in found if what == R][2]

        self.assertEqual([what for _time, what in found if what in (self.M1, R)][:6], [self.M1, R, self.M1, R, self.M1, R])  # three clicks, each with its arrow, the last too
        self.assertEqual(len([1 for _time, what in found if what == self.M1]), 3)  # as many as it was asked, and no more
        self.assertEqual(len(done), 1)
        self.assertAlmostEqual(done[0], 3.1, delta=0.06)  # the last arrow is at 2.8, and Done a delay after it
        self.assertAlmostEqual(done[0] - last_arrow, 0.3, delta=0.04)
        self.assertEqual(index, 1)
        self.assertEqual([(round(time, 1), number) for time, number in of(log, "number")], [(3.1, 2)])

    def test_a_step_of_one_click_is_the_action_the_click_the_arrow_and_done(self):
        log, _index = self.run_steps(4.0, [(self.M1, 1, 1), (self.M2, None, 0)])

        self.assertEqual([what for _time, what in moves(log)][:4], [B, self.M1, R, A])
        self.assertTimes([time for time, _what in moves(log)][:4], [1.0, 1.3, 1.6, 1.9])

    def test_the_action_and_the_arrow_and_done_are_not_clicks_of_the_count_of_the_step(self):
        log, _index = self.run_steps(4.0, [(self.M1, 1, 2), (self.M2, None, 0)])

        self.assertEqual([what for _time, what in moves(log) if what == self.M1], [self.M1, self.M1])  # it was asked two: the action and Done are other clicks, not counted

    def test_the_next_step_waits_a_delay_for_its_action_and_then_counts_its_position_from_the_action(self):
        log, _index = self.run_steps(7.0, [(self.M1, None, 2), (self.M2, 1, 0)])

        found = [(time, what) for time, what in moves(log) if time > 2.6]  # (Done of the first step is at 2.5)
        times = [time for time, _what in found][:4]

        self.assertEqual([what for _time, what in found][:4], [B, self.M2, R, self.M2])  # Retry, then its position and the arrow
        self.assertAlmostEqual(times[0], 2.8, delta=0.06)  # Done at 2.5, and a delay to Retry
        self.assertTrue(all(0.3 <= later - earlier <= 0.33 for earlier, later in zip(times, times[1:])), times)  # each counted from the one before

    def test_after_the_last_step_it_is_the_first_again_forever_with_its_action_a_delay_after_done(self):
        log, index = self.run_steps(12.0, [(self.M1, 2, 2), (self.M2, None, 2)], positions=(A, B, C))

        numbers = [number for _time, number in of(log, "number")]

        self.assertGreaterEqual(len(numbers), 3)
        self.assertEqual(numbers, [2 if place % 2 == 0 else 1 for place in range(len(numbers))])  # and so on, forever

        dones = [time for time, spot in moves(log) if spot == A]
        practices = [time for time, spot in moves(log) if spot == C]

        self.assertAlmostEqual(practices[1] - dones[1], 0.3, delta=0.06)  # the first step came back with Done, and its action a delay after it

    def test_a_step_with_zero_clicks_stays_until_done_is_pressed_by_hand_which_is_clicked_at_once(self):
        log, index = self.run_steps(5.0, [(self.M1, None, 0), (self.M2, 1, 0)], held=[(0, 2.0, 2.05)])

        done = [time for time, spot in moves(log) if spot == A]

        self.assertEqual(len(done), 1)
        self.assertAlmostEqual(done[0], 2.0, delta=0.05)  # by hand: no delay to wait
        self.assertEqual(index, 1)
        self.assertEqual([spot for time, spot in moves(log) if time < 2.0 and spot != R], [self.M1] * 2)  # at 1.3 and 1.9, with the arrow between
        self.assertAlmostEqual([time for time, spot in moves(log) if spot == B][0], 2.3, delta=0.06)  # and the next step waits its delay as ever

    def test_done_by_hand_in_the_middle_of_a_step_begins_the_next_with_its_clicks_counted_from_zero(self):
        phases_out = []
        log, index = self.run_steps(3.4, [(self.M1, None, 5), (self.M2, None, 2)], held=[(0, 2.0, 2.05)], phases_out=phases_out)

        self.assertEqual(len([1 for _time, spot in moves(log) if spot == self.M2]), 2)  # two of the second step (at 2.3 and 2.9), whatever the first had made
        self.assertEqual(phases_out[0].progress, (1, 2))

    # ----- the progress the window shows

    def test_the_progress_of_the_step_is_how_many_clicks_it_has_made_and_it_stays_when_done_is_clicked(self):
        phases_out = []

        self.run_steps(2.5, [(self.M1, None, 0)], phases_out=phases_out)  # the clicks are at 1.3 and 1.9, with the arrow between

        self.assertEqual(phases_out[0].progress, (0, 2))

        phases_out = []

        self.run_steps(2.7, [(self.M1, None, 2), (self.M2, None, 0)], phases_out=phases_out)  # Done is at 2.5: the second step has made none yet (its first is at 2.8)

        self.assertEqual(phases_out[0].progress, (1, 0))

    # ----- by hand, and the rest

    def test_a_shortcut_by_hand_clicks_at_once_and_leaves_the_round_where_it_is_and_only_done_moves_on(self):
        log, index = self.run_steps(4.0, [(self.M1, None, 0), (self.M2, None, 0)], held=[(2, 2.0, 2.05)])

        self.assertIn(C, [spot for _time, spot in moves(log)])
        self.assertEqual(index, 0)
        self.assertEqual(of(log, "number"), [])

    def test_the_automatic_action_and_done_ring_a_click_and_the_clicks_and_arrows_do_not(self):
        log, _index = self.run_steps(5.5, [(self.M1, 1, 2), (self.M2, None, 0)])

        pings = [time for time, kind, _what in log if kind == "ping"]

        self.assertEqual(len(pings), 2)  # the action, and Done
        self.assertAlmostEqual(pings[0], 1.0, delta=0.05)
        self.assertAlmostEqual(pings[1], 2.5, delta=0.06)

    def test_an_action_pressed_by_hand_as_it_fires_is_not_clicked_twice(self):
        log, _index = self.run_steps(2.0, [(self.M1, 1, 0)], held=[(1, 1.005, 1.05)])

        self.assertEqual([spot for _time, spot in moves(log) if spot == B], [B])

    def test_cancelled_during_the_start_delay_nothing_is_clicked(self):
        log, _index = self.run_steps(0.5, [(self.M1, 1, 0)])

        self.assertEqual(moves(log), [])

    def test_every_click_of_the_position_is_counted_and_the_count_said_but_not_the_action_or_the_arrow_or_done(self):
        log, _index = self.run_steps(3.0, [(self.M1, 1, 0)], count=True)

        self.assertEqual([what for _time, what in of(log, "say")], ["one", "two", "three"])  # the clicks at 1.3, 1.9 and 2.5

    def test_nothing_is_said_when_the_count_is_off(self):
        log, _index = self.run_steps(2.5, [(self.M1, None, 0)])

        self.assertEqual(of(log, "say"), [])

    def test_the_count_starts_again_with_each_step(self):
        log, _index = self.run_steps(5.0, [(self.M1, None, 2), (self.M2, None, 0)], count=True, positions=(None, None, None))

        self.assertEqual([what for _time, what in of(log, "say")], ["one", "two", "one", "two", "three", "four"])  # two clicks of the first step, then four of the second

    def test_a_run_begins_at_the_step_it_is_given_with_no_delay_more_than_the_start_asks(self):
        log, _index = self.run_steps(2.5, [(self.M1, None, 0), (self.M2, None, 0), (self.M3, 2, 0)], start=2)

        self.assertEqual([spot for _time, spot in moves(log)][:2], [C, self.M3])
        self.assertAlmostEqual(moves(log)[0][0], 1.0, delta=0.05)  # the second it waited to step aside was the wait of its action (the delay is shorter than a second)

    def test_refresh_goes_back_to_the_first_step_counts_its_delay_again_and_its_clicks_from_zero(self):
        phases_out = []
        log, index = self.run_steps(5.0, [(self.M1, 1, 0), (self.M2, None, 0)], start=1, refresh_at=2.0, phases_out=phases_out)

        self.assertEqual(index, 0)
        self.assertAlmostEqual(of(log, "number")[0][0], 2.0, delta=0.05)
        self.assertEqual(of(log, "number")[0][1], 1)
        self.assertAlmostEqual([time for time, spot in moves(log) if spot == B][0], 2.3, delta=0.06)  # a delay after the refresh, as for any step that begins
        self.assertEqual(phases_out[0].progress[0], 0)


class PointerLoopTest(StepLoopCases, unittest.TestCase):
    M1, M2, M3 = P1, P2, P3

    def run_steps(self, *arguments, **options):
        return run_pointer(*arguments, **options)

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

    def test_the_answer_is_looked_for_each_time_and_clicked_where_it_is_then(self):
        refresh = threading.Event()
        system = FakeSystem(5.0, refresh=refresh, options={1: P1})
        cycle = keys.StepCycle([keys.Step(1, None, 0)], [0.3], 0)
        the_engine = engine.PointerEngine(system, cycle, [None] * 3, keys.StepPhases(cycle, waited=1.0), keys.SpokenCount((1,)), refresh, lambda: False)

        the_engine.run(threading.Event())

        self.assertEqual(len(of(system.log, "find")), len(clicks(system.log)))  # a look before every click
        self.assertGreater(len(clicks(system.log)), 3)

    def test_an_answer_that_comes_late_is_waited_for_and_then_clicked(self):
        log, _index = run_pointer(5.0, [(P1, None, 0)], appears_at=2.0)

        self.assertAlmostEqual(clicks(log)[0][0], 2.0, delta=engine.FIND_POLL + 0.05)

    def test_an_answer_that_never_comes_ends_the_run_with_no_click_at_all(self):
        phases_out = []
        log, _index = run_pointer(60.0, [(P1, None, 0)], appears_at=1000.0, phases_out=phases_out)

        self.assertEqual(moves(log), [])  # no click, and no arrow either
        self.assertLess(log[-1][0], 1.3 + engine.FIND_WAIT + engine.FIND_POLL + 0.1)  # it did not wait out the 60 s: the run ended

    # ----- the Smart Pointer tab (an engine with a bank)

    def run_with_bank(self, texts, step_number=2, stop_at=5.0):
        """A run of one step (of the option `step_number`) over a window that says `texts`, with a bank that knows the colour of the sky."""
        refresh = threading.Event()
        system = FakeSystem(stop_at, refresh=refresh, options={1: P1, 2: P2, 3: P3}, texts=texts)
        cycle = keys.StepCycle([keys.Step(step_number, None, 0)], [0.3], 0)
        bank = question_bank.QuestionBank([("Which colour is the sky?", 3, ["Red", "Green", "Blue"])])
        the_engine = engine.PointerEngine(system, cycle, [None] * 3, keys.StepPhases(cycle, waited=1.0), keys.SpokenCount((1,)), refresh, lambda: False, bank=bank)

        the_engine.run(threading.Event())

        return system.log

    def test_with_the_extension_the_step_clicks_the_right_answer_of_the_question_and_not_its_own_option(self):
        log = self.run_with_bank(["Quiz", "Which colour is the sky?", "1-Red", "2-Green", "3-Blue"])

        self.assertGreater(len(clicks(log)), 3)
        self.assertEqual({what for _time, what in clicks(log)}, {P3})  # the step says 2; the question says 3
        self.assertEqual(len(of(log, "read")), len(clicks(log)))  # the question is read again before each click: the next one is another

    def test_a_question_that_the_bank_does_not_know_gets_the_first_answer_so_that_the_run_goes_on(self):
        for texts in (["Quiz", "What is this sign?", "1-Stop", "2-Go", "3-Wait"], []):
            log = self.run_with_bank(texts, step_number=2)

            self.assertEqual({what for _time, what in clicks(log)}, {P1}, texts)  # not the 2 of the step
            self.assertIn(R, [what for _time, what in moves(log)])  # and the right arrow after it: the run goes on to the next question

    def test_without_the_extension_the_window_is_not_read(self):
        log, _index = run_pointer(3.0, [(P1, None, 0)])

        self.assertEqual(of(log, "read"), [])
        self.assertTrue(clicks(log))


class DefaultsTest(unittest.TestCase):
    def test_the_start_delay_is_a_second(self):
        self.assertEqual(engine.START_DELAY, 1.0)

    def test_the_modifier_wait_is_a_little_over_half_a_second(self):
        self.assertEqual(engine.MODIFIER_WAIT, 0.6)


if __name__ == "__main__":
    unittest.main()
