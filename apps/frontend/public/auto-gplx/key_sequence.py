"""The keys the Keyboard tab can press and the delay each waits before it is pressed: no macOS needed, so the tests run anywhere."""
from collections import namedtuple
import math
import random
import re

from app_state import as_position

POINTER_DELAYS = "1.3, 1.6, 1.9"  # on the Pointer tab, every wait (before the action, between the clicks of the position, before Done): one of these, at random; not shown, not kept
DEFAULT_PRESS_DELAYS = "1.2, 1.4"  # how long the key of a step waits (seconds, one picked at random): not shown, not kept, not changed
DEFAULT_THEN, DEFAULT_THEN_DELAYS = "arrow-right", "1.2, 1.4"  # the other key of every step, and how long it waits: the same, and not shown either
DEFAULT_TIMER = "00:00"  # the step stays until Opt+/ is pressed by hand
CLOCK_HELP = "use minutes and seconds like 00:03 (empty or 00:00 keeps the step until Opt+/ is pressed)"
SAY_EVERY = (2, 3, 4, 5)  # the count is said after this many presses of the other key, one picked at random each time
MIN_DELAY = 0.1  # seconds
MAX_DELAY = 3600
MAX_DELAYS = 20
MAX_STEPS = 20
KEY_HELP = "use a letter, a number, an arrow (arrow-right), space, return or tab"
ENTRY_HELP = "use none, Opt+. or Opt+,"
DELAYS_HELP = f"use seconds like 1.2, 1.5, 1.7 (each from {MIN_DELAY:g} to {MAX_DELAY}, at most {MAX_DELAYS})"

KEY_CODES = {  # macOS virtual key codes (kVK_*): the letters and the number row of an ANSI keyboard, the arrows and three more
    "0": 29, "1": 18, "2": 19, "3": 20, "4": 21, "5": 23, "6": 22, "7": 26, "8": 28, "9": 25,
    "a": 0, "b": 11, "c": 8, "d": 2, "e": 14, "f": 3, "g": 5, "h": 4, "i": 34, "j": 38, "k": 40, "l": 37, "m": 46,
    "n": 45, "o": 31, "p": 35, "q": 12, "r": 15, "s": 1, "t": 17, "u": 32, "v": 9, "w": 13, "x": 7, "y": 16, "z": 6,
    "right": 124, "left": 123, "down": 125, "up": 126,
    "space": 49, "return": 36, "tab": 48,
}
KEY_ALIASES = {"enter": "return"}
KEY_NAMES = {code: name for name, code in KEY_CODES.items()}  # the name of a key, which a system turns into its own code

SHORTCUTS = (  # (name, key code, moves to the next number): what each of the three is when nothing was changed: Option with the key, and nothing else
    ("Opt+/", 44, True),
    ("Opt+.", 47, False),
    ("Opt+,", 43, False),
)

MODIFIERS = ("ctrl", "alt", "shift", "cmd")  # in the order they are shown; alt is Option on a Mac, cmd is Command on a Mac and the Windows key on Windows
MODIFIER_LABELS = {
    True: {"ctrl": "Ctrl", "alt": "Opt", "shift": "Shift", "cmd": "Cmd"},  # on a Mac
    False: {"ctrl": "Ctrl", "alt": "Alt", "shift": "Shift", "cmd": "Win"},  # on Windows
}
SHORTCUT_KEY_CODES = {  # the keys a shortcut may use, with their macOS virtual key codes (an ANSI keyboard); a system finds its own code by the name
    "/": 44, ".": 47, ",": 43, ";": 41, "'": 39, "[": 33, "]": 30, "\\": 42, "-": 27, "=": 24, "`": 50,
    **{name: KEY_CODES[name] for name in "abcdefghijklmnopqrstuvwxyz0123456789"},
}
SHORTCUT_KEY_NAMES = {code: name for name, code in SHORTCUT_KEY_CODES.items()}  # the way back, for a key pressed on a Mac


class Binding(namedtuple("Binding", "mods key")):
    """A shortcut: the modifier keys held together (a frozenset of MODIFIERS) and the key pressed with them (a key of SHORTCUT_KEY_CODES)."""

    __slots__ = ()

    def text(self, mac):
        """How it is written for the person: "Opt+/" on a Mac, "Alt+/" on Windows, "Ctrl+Shift+K"."""
        labels = MODIFIER_LABELS[bool(mac)]

        return "+".join([labels[name] for name in MODIFIERS if name in self.mods] + [self.key.upper() if self.key.isalpha() else self.key])


DEFAULT_BINDINGS = tuple(Binding(frozenset({"alt"}), key) for key in ("/", ".", ","))  # the same as SHORTCUTS, whose names and codes say so


def modifier_help(mac):
    names = [MODIFIER_LABELS[bool(mac)][name] for name in MODIFIERS]

    return ", ".join(names[:-1]) + f" or {names[-1]}"


def binding_error(binding, bindings, index, mac):
    """Why `binding` cannot be the shortcut number `index` among `bindings`, in words for the person, or None when it can."""
    if not binding.mods or not set(binding.mods) <= set(MODIFIERS):
        return f"Hold {modifier_help(mac)} with the key"

    if binding.key not in SHORTCUT_KEY_CODES:
        return "That key cannot be a shortcut"

    for other, taken in enumerate(bindings):
        if other != index and taken == binding:
            return f"{binding.text(mac)} is already {SHORTCUT_ROLES[other]}"

    return None


def bindings_from_state(items):
    """The three shortcuts as the settings keep them ([{"mods": ["alt"], "key": "/"}, ...]). Anything that does not make sense, a shortcut with no
    modifier or two that are the same, brings back all three as they are on a first run."""
    if not isinstance(items, list) or len(items) != len(DEFAULT_BINDINGS):
        return list(DEFAULT_BINDINGS)

    found = []

    for item in items:
        if not isinstance(item, dict) or not isinstance(item.get("mods"), list) or not isinstance(item.get("key"), str):
            return list(DEFAULT_BINDINGS)

        found.append(Binding(frozenset(name for name in item["mods"] if isinstance(name, str)), item["key"]))

    if any(binding_error(binding, found, index, True) for index, binding in enumerate(found)):
        return list(DEFAULT_BINDINGS)

    return found


def state_from_bindings(bindings):
    """The three shortcuts as they are kept in the settings."""
    return [{"mods": [name for name in MODIFIERS if name in binding.mods], "key": binding.key} for binding in bindings]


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


def parse_entry(text):
    """The shortcut that fires when a step begins, as an index of SHORTCUTS: None for none, 1 for Opt+. and 2 for Opt+, (Alt for Opt). Opt+/ is no
    choice: it is what fires when the time of a step is up, so a step does not start with it."""
    name = text.strip().lower().replace("alt+", "opt+").replace("option+", "opt+")

    if name in ("", "none", "-"):
        return None

    for index in ENTRY_CHOICES:
        if index is not None and SHORTCUTS[index][0].lower() == name:
            return index

    raise ValueError(ENTRY_HELP)


MAX_TIMES = 999  # the most clicks a step of the Pointer tab can be given: three digits are what the box of its row has room for
TIMES_HELP = f"use a whole number of clicks from 0 to {MAX_TIMES} (0 keeps the step until Done is pressed)"


def parse_times(text):
    """How many times a step of the Pointer tab clicks its position, from the text of its box: 0 (or empty) is no limit. ValueError, with what to do, otherwise."""
    text = text.strip()

    if not text:
        return 0

    if not re.fullmatch(r"[0-9]{1,3}", text):
        raise ValueError(TIMES_HELP)

    return int(text)


class PointerStep(namedtuple("PointerStep", "code entry times")):
    """One step of the Pointer tab: where it clicks (`code`, an (x, y)), the shortcut that fires when it begins (an index of SHORTCUTS, or None) and how many
    times it clicks its position before Done runs (0 keeps it until Done is pressed by hand)."""


class Step(namedtuple("Step", "code entry seconds")):
    """One step of the list: the key pressed in it (a key code), the shortcut that fires when it begins (an index of SHORTCUTS, or None)
    and how long it lasts (seconds; 0 keeps it until Opt+/ is pressed by hand)."""


def parse_step(key_text, entry_text, time_text):
    """A row of the list as a Step; ValueError, with what to do, when one of its fields is not right."""
    return Step(parse_key(key_text), parse_entry(entry_text), parse_clock(time_text))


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
    """The round the Keyboard tab runs: the key of the step, then the other key, then the key of the step again.

    The steps are a list, run from the first to the last and then from the first again. Each key has a list of delays and waits one
    of them, chosen at random, before it is pressed. `advance()` moves to the next step and starts the round again with its key;
    `generation` counts every move, so a step that follows itself (a list of one) is still told from the one before.
    """

    def __init__(self, steps, step_delays, then_code, then_delays, index=0, rng=random):
        if not steps:
            raise ValueError("a list of steps needs at least one step")

        self.steps = steps
        self.index = index if 0 <= index < len(steps) else 0
        self.generation = 0
        self.step_delays = step_delays
        self.then_code = then_code
        self.then_delays = then_delays
        self.rng = rng
        self.then_next = False

    def upcoming(self):
        """The key whose turn it is, and how long it waits before it is pressed: (key code, seconds)."""
        if self.then_next:
            return self.then_code, pick_delay(self.then_delays, self.rng)

        return self.steps[self.index].code, pick_delay(self.step_delays, self.rng)

    def pressed(self):
        """The key that was upcoming has been pressed: it is the other key's turn. True if it was the other key."""
        was_other = self.then_next
        self.then_next = not self.then_next

        return was_other

    def advance(self):
        """The next step, and the round starts again with its key. Returns its index."""
        self.index = (self.index + 1) % len(self.steps)
        self.generation += 1
        self.then_next = False

        return self.index

    def reset(self):
        """Back to the first step, with the round starting again. Returns its index (0)."""
        self.index = 0
        self.generation += 1
        self.then_next = False

        return self.index


class PointerCycle(KeyCycle):
    """The round the Pointer tab runs: the position of the step is clicked, over and over, each time after one of the delays, chosen at random.

    The code of a step here is where it clicks, (x, y). It moves on and starts again exactly as the round of the keys does, and every click
    counts. After each click the right arrow is pressed (`then_code`, as on the Keyboard tab), a delay later.
    """

    def __init__(self, steps, delays, index=0, rng=random):
        super().__init__(steps, delays, KEY_CODES["right"], delays, index, rng)

    def upcoming(self):
        """The position whose turn it is, and how long it waits before it is clicked: ((x, y), seconds)."""
        return self.steps[self.index].code, pick_delay(self.step_delays, self.rng)

    def pressed(self):
        """The position that was upcoming has been clicked. Always True: every click is counted."""
        return True

    def delay(self):
        """One of the delays, at random: what is waited before the action of a step, between the clicks of its position and before Done. All three are the
        same list, and each wait is picked again."""
        return pick_delay(self.step_delays, self.rng)


class SpokenCount:
    """How many times the other key has been pressed, and which of those counts are said aloud.

    Every press is counted, but the count is said only now and then: after as many presses as `say_every` lists, one
    picked at random each time. The count belongs to a step of the list (its index): when that step is another one than
    the last press was counted for, however it came to change, the count starts from one again (and the engine starts it
    again at every move to the next step, so a list of one is covered too). It lives as long as the app does, so
    starting or cancelling the keys leaves it as it is.
    """

    def __init__(self, say_every, rng=random):
        self.say_every = say_every
        self.rng = rng
        self.number = None  # the index of the step the count is for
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

        if number is not None and not (whole(number) and 0 <= number < MAX_STEPS):
            return

        self.number, self.count, self.until_say = number, count, until_say

    def pressed(self, number):
        """The other key was pressed while the step at index `number` was under way: the count to say now, or None."""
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


ENTRY_CHOICES = (None, 1, 2)  # what a step may fire when it begins: nothing, or one of the two shortcuts that click (indexes of SHORTCUTS), not the one that moves on
ENTRY_DELAY = 1.0  # seconds a step waits before its entry fires, so that the click does not come too fast after the last one
ADVANCE = 0  # the shortcut that fires when the time of a step is up: Opt+/, which goes on to the next step


class Phases:
    """What fires by itself while the keys run, driven by the step under way: each step is a phase.

    A phase begins when the step is not the one the last look saw (`generation` tells), however it came to change: by its time,
    by Opt+/ pressed by hand, or by Refresh. ENTRY_DELAY after it began, the entry of its step fires, if it has one. When the time
    of the step is up, counted from the moment the phase began, Opt+/ fires, which goes on to the next step and so begins the next
    phase: that is the only way the list moves on by itself, and no step starts with it. A time of 0 means the step is never left by
    itself. A phase that is left before its entry fired never fires it.
    """

    def __init__(self, steps):
        self.steps = steps  # the same list the KeyCycle runs
        self.generation = None  # the phase under way
        self.entry_at = None  # when its entry fires, until it has
        self.deadline = None  # when its time is up, if it has one

    def restart(self):
        """Forget the phase under way: the next look begins it again, and its time counts from zero."""
        self.generation = None
        self.entry_at = None
        self.deadline = None

    def due(self, index, generation, now):
        """The shortcuts to fire now, as indexes of SHORTCUTS and in the order to fire them: maybe none."""
        step = self.steps[index]

        if generation != self.generation:
            self.generation = generation
            self.entry_at = now + ENTRY_DELAY if step.entry is not None else None
            self.deadline = now + step.seconds if step.seconds > 0 else None

        fired = []

        if self.entry_at is not None and now >= self.entry_at:
            self.entry_at = None

            fired.append(step.entry)

        if self.deadline is not None and now >= self.deadline:
            self.deadline = None  # until the step changes, and a new phase begins

            fired.append(ADVANCE)

        return fired


class PointerPhases:
    """What fires by itself on the Pointer tab, one thing after the other and never two at once: nothing is counted while something else is waited for.

    Every wait is one of the delays of the cycle (`POINTER_DELAYS`: 1.3, 1.6 or 1.9 s), picked at random each time. A step begins; if it has an action, a
    delay later the action is clicked (for the first step of a run the delay is counted from the moment Start was pressed, and `waited` is how much of it has
    passed already, while the app stepped aside). Only then does the first of the clicks of its position begin to be counted: a delay after the action. Each
    click of the position is followed, a delay later, by the right arrow, and the next click of the position a delay after that. When it has made as many
    clicks as the step asks for (`times`; 0 asks for no number, and the step is never left by itself), and the right arrow that follows the last of them has
    been pressed, a delay later Done is clicked and the next step begins. The cycle (`PointerCycle`) says where the run is and gives the delays; `due` is asked
    all the while and `completed` is told when what it said has been done, since what comes next is counted from the end of it. `progress` is (the index of
    the step, the clicks of its position made so far): the window reads it to show how far the step is.
    """

    ACTION, POSITION, ARROW, DONE = "action", "position", "arrow", "done"

    def __init__(self, cycle, waited=0.0):
        self.cycle = cycle
        self.waited = waited  # of the wait before the action of the first step, what has passed before the engine began
        self.first = True  # the first step of a run
        self.progress = (cycle.index, 0)  # one value, written at once, so the window never reads half of it from another thread
        self.restart()

    def restart(self):
        """Forget the step under way: the next look begins it again, and its clicks are counted from zero."""
        self.generation = None
        self.upcoming = None  # (what, when) of the one thing that is waited for, as long as Done is not
        self.done_at = None
        self.clicks = 0

    def due(self, now):
        """What is to be done now (ACTION, POSITION, ARROW or DONE), or None. The same is said until `completed` is told it has been done."""
        cycle = self.cycle
        step = cycle.steps[cycle.index]

        if cycle.generation != self.generation:
            self.generation = cycle.generation
            wait = cycle.delay()

            if self.first:
                wait = max(0.0, wait - self.waited)

            self.first = False
            self.clicks = 0
            self.progress = (cycle.index, 0)
            self.done_at = None
            self.upcoming = (self.ACTION, now + wait) if step.entry is not None else (self.POSITION, now + cycle.delay())

        if self.upcoming is not None and now >= self.upcoming[1]:
            return self.upcoming[0]

        if self.done_at is not None and now >= self.done_at:
            return self.DONE

        return None

    def completed(self, what, now):
        """`what` was done and is over, at `now`: whatever comes after it is counted from here."""
        if what == self.DONE:
            self.upcoming = None  # a new step begins

            return

        if what == self.POSITION:
            self.clicks += 1
            self.progress = (self.cycle.index, self.clicks)
            self.upcoming = (self.ARROW, now + self.cycle.delay())  # the right arrow comes after every click, the last too

            return

        if what == self.ARROW and 0 < self.cycle.steps[self.cycle.index].times <= self.clicks:  # the arrow of the last click: Done is what is left
            self.upcoming = None
            self.done_at = now + self.cycle.delay()

            return

        self.upcoming = (self.POSITION, now + self.cycle.delay())  # after the action or after the right arrow


DEFAULT_ROWS = (("1", None, DEFAULT_TIMER), ("2", None, DEFAULT_TIMER))  # what the list is on a first run: (key, entry, time), as the fields hold them
FIRST_VERSION_ENTRY = (2, 1, 1, 1)  # what the four numbers of the first version fired when they began: Opt+, for the first, Opt+. for the rest


def valid_row(item):
    """One saved row as (key, entry, time) when its three parts would be accepted, else None."""
    if not isinstance(item, dict):
        return None

    key, entry, clock = item.get("key"), item.get("entry"), item.get("time")

    if entry == ADVANCE and type(entry) is int:
        entry = None  # a step of an earlier version could start with Opt+/, which is what ends every step now: it keeps its key and its time

    if not isinstance(key, str) or not isinstance(clock, str) or type(entry) not in (int, type(None)) or entry not in ENTRY_CHOICES:
        return None

    try:
        parse_key(key)
        parse_clock(clock)
    except ValueError:
        return None

    return key.strip(), entry, clock.strip()


def rows_from_state(keyboard):
    """The list of steps kept in the settings, as rows (key, entry, time): what makes no sense is left out, and no row at all gives the first-run list.

    A file of the first version had the four numbers 1 to 4 and a time for each (`phase_timers`): they become four rows, with the entries
    those numbers fired when some time was set (and none when every time was 0, which meant nothing fired by itself).
    """
    keyboard = keyboard if isinstance(keyboard, dict) else {}
    saved = keyboard.get("steps")

    if isinstance(saved, list):
        rows = [row for row in (valid_row(item) for item in saved[:MAX_STEPS]) if row is not None]

        return rows or list(DEFAULT_ROWS)

    timers = keyboard.get("phase_timers")

    if isinstance(timers, list):
        times = []

        for index in range(4):
            text = timers[index] if index < len(timers) and isinstance(timers[index], str) else DEFAULT_TIMER

            try:
                parse_clock(text)
            except ValueError:
                text = DEFAULT_TIMER

            times.append(text.strip())

        some_time = any(parse_clock(text) > 0 for text in times)

        return [(str(number + 1), FIRST_VERSION_ENTRY[number] if some_time else None, text) for number, text in enumerate(times)]

    return list(DEFAULT_ROWS)


def state_from_rows(rows):
    """The rows (key, entry, time) as they are kept in the settings."""
    return [{"key": key, "entry": entry, "time": clock} for key, entry, clock in rows]


DEFAULT_POINTER_ROWS = ((None, None, "0"), (None, None, "0"))  # the list of the Pointer tab on a first run: (position, entry, times), as the fields hold them


def valid_pointer_row(item):
    """One saved row of the Pointer tab as (position, entry, times) when it would be accepted, else None. The position may be missing (None).

    A row of the first version of the tab had a time (`time`, in minutes and seconds) in place of the clicks: it keeps its position and its action and has
    no limit of clicks.
    """
    if not isinstance(item, dict):
        return None

    entry, times = item.get("entry"), item.get("times")

    if type(entry) not in (int, type(None)) or entry not in ENTRY_CHOICES:
        return None

    if type(times) is int:
        times = str(times)  # (a settings file edited by hand)
    elif times is None and isinstance(item.get("time"), str):
        try:
            parse_clock(item["time"])
        except ValueError:
            return None

        times = "0"

    if not isinstance(times, str):
        return None

    try:
        parse_times(times)
    except ValueError:
        return None

    return as_position(item.get("position")), entry, times.strip()


def pointer_rows_from_state(pointer):
    """The list of steps of the Pointer tab kept in the settings, as rows (position, entry, times): what makes no sense is left out, and no row at all gives
    the first-run list."""
    pointer = pointer if isinstance(pointer, dict) else {}
    saved = pointer.get("steps")

    if isinstance(saved, list):
        rows = [row for row in (valid_pointer_row(item) for item in saved[:MAX_STEPS]) if row is not None]

        return rows or list(DEFAULT_POINTER_ROWS)

    return list(DEFAULT_POINTER_ROWS)


def state_from_pointer_rows(rows):
    """The rows (position, entry, times) of the Pointer tab as they are kept in the settings."""
    return [{"position": list(position) if position is not None else None, "entry": entry, "times": times} for position, entry, times in rows]


SHORTCUT_ROLES = ("Done", "Retry", "Practice")  # what each of SHORTCUTS is called: on the chip of its spot, and in the list of what a step starts with
SHORTCUT_ABOUT = ("Clicks its spot, then goes on to the next step", "Clicks its spot", "Clicks its spot")  # and in a sentence, for its popover


def position_text(position):
    """Where the spot of a shortcut is, as its box says it. The numbers are always there: a spot that is not set shows X=0, Y=0 (the warning
    under it says when a step needs it)."""
    x, y = position if position is not None else (0, 0)

    return f"X={x}, Y={y}"


def step_list(numbers):
    """Step numbers as words: "step 2", "steps 1 and 3", "steps 1, 2 and 4"."""
    numbers = list(numbers)

    if len(numbers) == 1:
        return f"step {numbers[0]}"

    return "steps " + ", ".join(str(number) for number in numbers[:-1]) + f" and {numbers[-1]}"


def spot_users(rows, index):
    """Who uses the shortcut `index`, in words: the end of every step for Opt+/, and the steps that start with it."""
    starts = [number for number, (_key, entry, _time) in enumerate(rows, 1) if entry == index]
    users = []

    if index == ADVANCE:
        users.append("the end of every step")

    if starts:
        users.append(f"{step_list(starts)} (on start)")

    return ", ".join(users) if users else "no step"


def missing_spots(rows, positions):
    """The shortcuts that a step starts with and that have no spot yet, as [(index, [step numbers])]: what the warning is about.

    Opt+/ at the end of a step is not counted: without a spot it still goes on to the next step.
    """
    found = []

    for index, position in enumerate(positions):
        if position is not None:
            continue

        steps = [number for number, (_key, entry, _time) in enumerate(rows, 1) if entry == index]

        if steps:
            found.append((index, steps))

    return found


def warning_text(steps):
    """The warning beside a spot that is not set: which steps need it."""
    return f"\u26a0 {step_list(steps)} {'uses' if len(steps) == 1 else 'use'} it"
