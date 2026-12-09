"""The timing of the Click tab and the texts that go with it: what the Time field accepts, the cadence of the clicks and
how long to wait for the next one. Nothing of any operating system, so the tests run anywhere and both apps share it.
"""
import math
import time

TIMER, ALWAYS = 0, 1  # items of the mode popup
DEFAULT_TEXT = {TIMER: "00:00:10", ALWAYS: "100"}
HINT_TEXT = {TIMER: "hh:mm:ss", ALWAYS: "ms"}
MIN_TIMER = 1.0  # shorter would yank the mouse away before the Cancel button can be pressed
MIN_ALWAYS = 0.02
FIRST_CLICKS_GAP = 0.5  # seconds between the clicks made as Start is pressed; the system sets it, nobody edits it
MAX_FIRST_CLICKS = 99
DEFAULT_FIRST_CLICKS = "1"


def parse_seconds(text):
    try:
        value = float(text.strip())
    except ValueError:
        raise ValueError("Time must be a number")

    if not math.isfinite(value) or value < 0:
        raise ValueError("Time must be a number")

    return value


def parse_timer(text):
    """hh:mm:ss, mm:ss or ss to seconds."""
    parts = text.strip().split(":")

    if len(parts) > 3:
        raise ValueError("Use hh:mm:ss")

    seconds = 0

    for part in parts:
        seconds = seconds * 60 + parse_seconds(part)

    if seconds < MIN_TIMER:
        raise ValueError("Time must be at least 00:00:01")

    return seconds


def parse_always(text):
    """Milliseconds to seconds."""
    seconds = parse_seconds(text) / 1000

    if seconds < MIN_ALWAYS:
        raise ValueError("Always needs at least 20 ms between clicks")

    return seconds


def parse_interval(text, mode):
    """Return the seconds between clicks, or raise ValueError with a readable message."""
    return parse_always(text) if mode == ALWAYS else parse_timer(text)


def parse_first_clicks(text):
    """How many clicks to make as soon as Start is pressed (0 makes none)."""
    try:
        count = int(text.strip())
    except ValueError:
        raise ValueError("First clicks must be a whole number")

    if not 0 <= count <= MAX_FIRST_CLICKS:
        raise ValueError(f"First clicks go from 0 to {MAX_FIRST_CLICKS}")

    return count


def next_deadline(deadline, interval, now):
    """The next click time: a steady cadence, but never a burst of catch-up clicks after the Mac slept."""
    following = deadline + interval

    return following if following > now else now + interval


def wait_until(deadline, cancel):
    """Sleep until the epoch `deadline`. Return False if `cancel` was set first."""
    while True:
        if cancel.is_set():
            return False

        remaining = deadline - time.time()

        if remaining <= 0:
            return True

        if cancel.wait(min(remaining / 2, 0.5) if remaining > 0.02 else 0.0005):
            return False


def save_title(x, y):
    return f"Save position (X={x:.0f}, Y={y:.0f})"
