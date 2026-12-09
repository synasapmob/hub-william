"""The keys the Keyboard tab can press and the delay each waits before it is pressed: no macOS needed, so the tests run anywhere."""
import math
import random
import re

DEFAULT_PRESS, DEFAULT_PRESS_DELAYS = "1", "1.2, 1.5, 1.7"
DEFAULT_THEN, DEFAULT_THEN_DELAYS = "arrow-right", "0.5, 0.8, 1"
DEFAULT_TIMER = "00:00"  # off: the command fires only when its keys are pressed
CLOCK_HELP = "use minutes and seconds like 00:03 (empty or 00:00 keeps it off)"
SAY_EVERY = (2, 3, 4, 5)  # the count is said after this many presses of the other key, one picked at random each time
MIN_DELAY = 0.1  # seconds
MAX_DELAY = 3600
MAX_DELAYS = 20
MIN_NUMBER, MAX_NUMBER = 1, 4  # the numbers Press goes through
NUMBER_HELP = f"use a number from {MIN_NUMBER} to {MAX_NUMBER}"
KEY_HELP = "use a number, an arrow (arrow-right), space, return or tab"
DELAYS_HELP = f"use seconds like 1.2, 1.5, 1.7 (each from {MIN_DELAY:g} to {MAX_DELAY}, at most {MAX_DELAYS})"

KEY_CODES = {  # macOS virtual key codes (kVK_*): the number row of an ANSI keyboard, the arrows and three more
    "0": 29, "1": 18, "2": 19, "3": 20, "4": 21, "5": 23, "6": 22, "7": 26, "8": 28, "9": 25,
    "right": 124, "left": 123, "down": 125, "up": 126,
    "space": 49, "return": 36, "tab": 48,
}
KEY_ALIASES = {"enter": "return"}
KEY_NAMES = {code: name for name, code in KEY_CODES.items()}  # the name of a key, which a system turns into its own code
SHORTCUT_KEYS = ("slash", "period", "comma")  # the key of each of SHORTCUTS, in the same order, by the names the systems know
NUMBER_CODES = {number: KEY_CODES[str(number)] for number in range(MIN_NUMBER, MAX_NUMBER + 1)}


SHORTCUTS = (  # (name, key code, moves to the next number): each is a key pressed with Option held, and nothing else
    ("Opt+/", 44, True),
    ("Opt+.", 47, False),
    ("Opt+,", 43, False),
)


def fired(now, before):
    """The shortcuts that went down since the last look, as indexes of SHORTCUTS: held now, and not held before."""
    return [index for index, (down, was) in enumerate(zip(now, before)) if down and not was]


ONES = (
    "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen "
    "eighteen nineteen"
).split()
TENS = "_ _ twenty thirty forty fifty sixty seventy eighty ninety".split()


def below_thousand(number):
    hundreds, rest = divmod(number, 100)
    words = []

    if hundreds:
        words.append(f"{ONES[hundreds]} hundred")

    if rest or not hundreds:
        tens, ones = divmod(rest, 10)

        if rest < 20:
            words.append(ONES[rest])
        else:
            words.append(TENS[tens] + (f"-{ONES[ones]}" if ones else ""))

    return " ".join(words)


def number_words(number):
    """The number as it is said aloud in English: 7 is "seven", 21 "twenty-one", 120 "one hundred twenty".

    A number a speech voice reads in its own language ("1" as "một" in a Vietnamese voice) is spelled out here instead.
    Below zero or from a million up the digits are left as they are.
    """
    if not 0 <= number < 1_000_000:
        return str(number)

    thousands, rest = divmod(number, 1000)
    parts = []

    if thousands:
        parts.append(f"{below_thousand(thousands)} thousand")

    if rest or not thousands:
        parts.append(below_thousand(rest))

    return " ".join(parts)


def parse_clock(text):
    """The seconds in `text`, written as minutes and seconds ("00:03" is 3, "1:30" is 90) or as plain seconds ("45").

    Empty is 0, and so is 00:00: both mean off. ValueError for anything else, such as 00:75 or 1:2:3.
    """
    text = text.strip()

    if not text:
        return 0

    found = re.fullmatch(r"(?:([0-9]{1,2}):([0-9]{1,2})|([0-9]{1,4}))", text)

    if found is None:
        raise ValueError(CLOCK_HELP)

    minutes, seconds, plain = found.groups()

    if plain is not None:
        return int(plain)

    if int(seconds) >= 60:
        raise ValueError(CLOCK_HELP)

    return int(minutes) * 60 + int(seconds)


def parse_key(text):
    """The key code for a name such as "1", "arrow-right" or "Space"; ValueError when it is not one of them."""
    name = text.strip().lower()
    arrow = re.fullmatch(r"arrow[\s_-]*(right|left|up|down)", name)  # arrow-right, Arrow Right, arrowright
    name = arrow.group(1) if arrow else KEY_ALIASES.get(name, name)

    if name not in KEY_CODES:
        raise ValueError(KEY_HELP)

    return KEY_CODES[name]


def parse_number(text):
    """The number (1 to 4) typed in the Press field; ValueError when it is anything else."""
    try:
        number = int(text.strip())
    except ValueError:
        raise ValueError(NUMBER_HELP)

    if number not in NUMBER_CODES:
        raise ValueError(NUMBER_HELP)

    return number


def parse_delays(text):
    """The seconds listed in `text`, separated by commas, semicolons or spaces: "1.2, 1.5, 1.7"."""
    parts = [part for part in re.split(r"[,;\s]+", text.strip()) if part]

    if not parts or len(parts) > MAX_DELAYS:
        raise ValueError(DELAYS_HELP)

    delays = []

    for part in parts:
        try:
            delay = float(part)
        except ValueError:
            raise ValueError(DELAYS_HELP)

        if not math.isfinite(delay) or not MIN_DELAY <= delay <= MAX_DELAY:
            raise ValueError(DELAYS_HELP)

        delays.append(delay)

    return delays


def pick_delay(delays, rng=random):
    """One of the listed delays, chosen at random each time it is asked."""
    return rng.choice(delays)


class KeyCycle:
    """The round the Keyboard tab runs: the number key, then the other key, then the number key again.

    Each key has a list of delays and waits one of them, chosen at random, before it is pressed.
    `advance()` moves to the next number (after the last one comes the first) and starts the round again.
    """

    def __init__(self, number, number_delays, then_code, then_delays, rng=random):
        self.number = number
        self.number_delays = number_delays
        self.then_code = then_code
        self.then_delays = then_delays
        self.rng = rng
        self.then_next = False

    def upcoming(self):
        """The key whose turn it is, and how long it waits before it is pressed: (key code, seconds)."""
        if self.then_next:
            return self.then_code, pick_delay(self.then_delays, self.rng)

        return NUMBER_CODES[self.number], pick_delay(self.number_delays, self.rng)

    def pressed(self):
        """The key that was upcoming has been pressed: it is the other key's turn. True if it was the other key."""
        was_other = self.then_next
        self.then_next = not self.then_next

        return was_other

    def advance(self):
        """The next number, and the round starts again with the number key. Returns the number."""
        self.number = self.number % MAX_NUMBER + MIN_NUMBER
        self.then_next = False

        return self.number


class SpokenCount:
    """How many times the other key has been pressed, and which of those counts are said aloud.

    Every press is counted, but the count is said only now and then: after as many presses as `say_every` lists, one
    picked at random each time. The count belongs to a number of the number key: when that number is another one than
    the last press was counted for, however it came to change, the count starts from one again. It lives as long as the
    app does, so starting or cancelling the keys leaves it as it is.
    """

    def __init__(self, say_every, rng=random):
        self.say_every = say_every
        self.rng = rng
        self.number = None  # the number of the number key the count is for
        self.count = 0
        self.until_say = rng.choice(say_every)  # presses left until the count is said

    def restart(self):
        """Count from one again whatever the number is, with a fresh gap: what Refresh asks for."""
        self.number = None
        self.count = 0
        self.until_say = self.rng.choice(self.say_every)

    def snapshot(self):
        """What is to be kept for the next run of the app."""
        return {"number": self.number, "count": self.count, "until_say": self.until_say}

    def restore(self, saved):
        """Take up where the count was left. Whatever does not make sense (a file edited by hand) leaves it as it is."""
        if not isinstance(saved, dict):
            return

        number, count, until_say = saved.get("number"), saved.get("count"), saved.get("until_say")
        whole = lambda value: type(value) is int  # a bool or a float is not a count

        if not (whole(count) and 0 <= count <= 10**9 and whole(until_say) and 1 <= until_say <= max(self.say_every)):
            return

        if number is not None and not (whole(number) and MIN_NUMBER <= number <= MAX_NUMBER):
            return

        self.number, self.count, self.until_say = number, count, until_say

    def pressed(self, number):
        """The other key was pressed while the number key was at `number`: the count to say now, or None."""
        if number != self.number:
            self.number = number
            self.count = 0
            self.until_say = self.rng.choice(self.say_every)

        self.count += 1
        self.until_say -= 1

        if self.until_say > 0:
            return None

        self.until_say = self.rng.choice(self.say_every)

        return self.count


ENTRY = {1: 2, 2: 1, 3: 1, 4: 1}  # number of the number key -> the shortcut that fires in its phase (Opt+, for 1, Opt+. for the rest)
ENTRY_DELAY = 1.0  # seconds a phase waits before its entry fires, so that the click does not come too fast after the last one
ADVANCE = 0  # the shortcut that fires when the time of a phase is up: Opt+/, which goes on to the next number


class Phases:
    """What fires by itself while the keys run, driven by the number of the number key: each number is a phase.

    A phase begins when the number is not the one the last look saw, however it came to change: by the time, by Opt+/
    pressed by hand, or typed in the field before Start. ENTRY_DELAY after it began its entry command fires (see ENTRY).
    When the time of the number is up, counted from the moment the phase began, Opt+/ fires, which goes on to the next
    number and so begins the next phase. A time of 0 means the number is never left by itself, and with every time at 0
    nothing fires by itself at all. A phase that is left before its entry fired never fires it.
    """

    def __init__(self, seconds):
        self.seconds = seconds  # the time of each number, in the order 1 to 4; 0 for none
        self.number = None  # the number of the phase under way
        self.entry_at = None  # when its entry fires, until it has
        self.deadline = None  # when its time is up, if it has one

    def active(self):
        return any(wait > 0 for wait in self.seconds)

    def restart(self):
        """Forget the phase under way: the next look begins it again, and its time counts from zero."""
        self.number = None
        self.entry_at = None
        self.deadline = None

    def due(self, number, now):
        """The shortcuts to fire now, as indexes of SHORTCUTS and in the order to fire them: maybe none."""
        if not self.active():
            return []

        if number != self.number:
            self.number = number
            wait = self.seconds[number - MIN_NUMBER]
            self.entry_at = now + ENTRY_DELAY
            self.deadline = now + wait if wait > 0 else None

        fired = []

        if self.entry_at is not None and now >= self.entry_at:
            self.entry_at = None

            fired.append(ENTRY[number])

        if self.deadline is not None and now >= self.deadline:
            self.deadline = None  # until the number changes, and a new phase begins

            fired.append(ADVANCE)

        return fired
