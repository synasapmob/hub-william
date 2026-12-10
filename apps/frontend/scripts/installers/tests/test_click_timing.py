"""Tests for the timing of the Click tab (click_timing.py), shared by the app of every system."""

from pathlib import Path
import sys
import threading
import unittest

SOURCE = Path(__file__).resolve().parents[3] / "public" / "auto-gplx"

sys.path.insert(0, str(SOURCE))

import click_timing as timing  # noqa: E402


class ParseTimerTest(unittest.TestCase):
    def test_hours_minutes_and_seconds(self):
        self.assertEqual(timing.parse_timer("00:00:10"), 10)
        self.assertEqual(timing.parse_timer("01:02:03"), 3723)
        self.assertEqual(timing.parse_timer("2:30"), 150)
        self.assertEqual(timing.parse_timer("45"), 45)
        self.assertEqual(timing.parse_timer(" 00:01:00 "), 60)

    def test_less_than_a_second_is_refused(self):
        for text in ("0", "00:00:00", "0.5"):
            with self.assertRaises(ValueError, msg=text):
                timing.parse_timer(text)

    def test_what_is_not_a_time_is_refused(self):
        for text in ("", "abc", "1:2:3:4", "-5", "1:-5", "nan", "inf", "1e999"):
            with self.assertRaises(ValueError, msg=text):
                timing.parse_timer(text)


class ParseAlwaysTest(unittest.TestCase):
    def test_milliseconds_become_seconds(self):
        self.assertEqual(timing.parse_always("100"), 0.1)
        self.assertEqual(timing.parse_always("20"), 0.02)

    def test_under_twenty_milliseconds_is_refused(self):
        with self.assertRaises(ValueError):
            timing.parse_always("19")

    def test_the_mode_picks_the_parser(self):
        self.assertEqual(timing.parse_interval("5", timing.TIMER), 5)
        self.assertEqual(timing.parse_interval("500", timing.ALWAYS), 0.5)

    def test_the_defaults_are_what_their_own_mode_accepts(self):
        for mode, text in timing.DEFAULT_TEXT.items():
            timing.parse_interval(text, mode)


class ParseFirstClicksTest(unittest.TestCase):
    def test_zero_to_ninety_nine(self):
        self.assertEqual(timing.parse_first_clicks("0"), 0)
        self.assertEqual(timing.parse_first_clicks(" 99 "), 99)
        timing.parse_first_clicks(timing.DEFAULT_FIRST_CLICKS)

    def test_the_rest_is_refused(self):
        for text in ("", "-1", "100", "1.5", "x"):
            with self.assertRaises(ValueError, msg=text):
                timing.parse_first_clicks(text)


class DeadlineTest(unittest.TestCase):
    def test_a_steady_cadence(self):
        self.assertEqual(timing.next_deadline(10.0, 2.0, 10.5), 12.0)

    def test_after_a_long_sleep_there_is_no_burst_of_clicks_to_catch_up(self):
        self.assertEqual(timing.next_deadline(10.0, 2.0, 100.0), 102.0)

    def test_wait_until_returns_at_the_deadline(self):
        self.assertTrue(timing.wait_until(timing.time.time() + 0.05, threading.Event()))

    def test_wait_until_stops_when_cancelled(self):
        cancel = threading.Event()

        cancel.set()

        self.assertFalse(timing.wait_until(timing.time.time() + 30, cancel))


class SaveTitleTest(unittest.TestCase):
    def test_the_spot_is_shown_to_the_pixel(self):
        self.assertEqual(timing.save_title(320.4, 199.6), "Save position (X=320, Y=200)")


if __name__ == "__main__":
    unittest.main()
