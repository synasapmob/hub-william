"""The loop that runs the keys, with nothing of any operating system in it.

It talks to the system through the `system` object it is given, so the same loop runs on every system, and is tested
with a clock that is not real. `system` has these methods (all of them may be called from the thread that runs the loop):

    now()                    seconds, from any starting point, only ever growing
    wait(cancel, seconds)    sleep up to `seconds`; True when `cancel` was set before that
    press_key(name)          press and release a key by its name ("1", "right", "space"...) in the app in front
    click(x, y)              click there, with no modifier key
    shortcuts_down(bindings) for each of `bindings` (the shortcuts as they are now: Binding of key_sequence), whether it is held now: its key
                             with exactly its modifiers
    modifier_down()          whether any modifier key (Ctrl, Option or Alt, Shift, Command or Windows) is held
    ping()                   the sound of a command that fired by itself
    say(words)               say the words aloud
    show_step(index)         the step under way changed (0 is the first of the list): show it
"""
from key_sequence import ADVANCE, DEFAULT_BINDINGS, KEY_NAMES, SHORTCUTS, PointerPhases, fired, number_words



class InputUnavailable(Exception):
    """A system cannot send keys and clicks here: the message says what to do, in words the person can use."""


START_DELAY = 1.0  # seconds for the app that gets the keys to come to the front before the first one is pressed
POLL = 0.01  # seconds between two looks for the shortcuts
MODIFIER_WAIT = 0.6  # the most a click waits for the modifiers to come up, so that it is not a modified click


class KeysEngine:
    """Round and round: each key waits its own delay, picked at random from its list, and is then pressed.

    A delay counts from the moment it is that key's turn, so the delay of one key never adds to the next one's.
    The shortcuts, looked for all the while, each click the spot saved for them (when there is one) and leave the round
    as it is; the first also moves to the next step and starts the round again with the key of the step. They also fire by
    themselves, by the steps of the list (`phases`): the entry of a step a second after it begins, and the first shortcut when
    its time is up. That is told by a sound, and keys pressed by hand are not.
    """

    def __init__(self, system, cycle, positions, phases, spoken, refresh, count_on, start_delay=START_DELAY, bindings=None):
        self.system = system
        self.cycle = cycle
        self.positions = positions  # one spot (x, y) or None for each of SHORTCUTS
        self.phases = phases
        self.spoken = spoken  # the count, which lives longer than a run
        self.refresh = refresh  # an Event: set when Refresh was pressed
        self.count_on = count_on  # a function: is the count to be said
        self.start_delay = start_delay
        self.bindings = list(bindings or DEFAULT_BINDINGS)  # the keys of the shortcuts, as they were when the run began

    def run(self, cancel):
        system, cycle = self.system, self.cycle

        if system.wait(cancel, self.start_delay):
            return

        was_down = system.shortcuts_down(self.bindings)

        while True:
            code, delay = cycle.upcoming()
            deadline = system.now() + delay
            restart = False

            while not restart and system.now() < deadline:
                if system.wait(cancel, min(POLL, max(deadline - system.now(), 0))):
                    return

                down = system.shortcuts_down(self.bindings)
                triggered = fired(down, was_down)
                by_phase = self.phases.due(cycle.index, cycle.generation, system.now())

                if by_phase:
                    triggered = list(dict.fromkeys(triggered + by_phase))  # a shortcut pressed by hand as it fires is not run twice

                    system.ping()

                for index in triggered:
                    if not self.press_shortcut(index, cancel):
                        return

                    restart = restart or SHORTCUTS[index][2]

                was_down = down

                if self.refresh.is_set():  # Refresh: the list begins again from its first step, the times from zero
                    self.refresh.clear()

                    restart = True

                    self.phases.restart()
                    self.spoken.restart()
                    system.show_step(cycle.reset())

            if not restart:
                system.press_key(KEY_NAMES[code])

                if cycle.pressed():  # the other key: counted every time, said now and then
                    count = self.spoken.pressed(cycle.index)

                    if count is not None and self.count_on():
                        system.say(number_words(count))

    def click_spot(self, position, cancel):
        """Click `position` once the modifiers are up (so it is no modified click). False when the run was cancelled while waiting."""
        system = self.system
        deadline = system.now() + MODIFIER_WAIT

        while system.modifier_down() and system.now() < deadline:
            if system.wait(cancel, POLL):
                return False

        system.click(*position)

        return True

    def press_shortcut(self, index, cancel):
        """Click the spot saved for a shortcut once the modifiers are up (so it is no modified click).

        The shortcut that moves on then shows the next step. False when the run was cancelled while waiting.
        """
        position = self.positions[index]

        if position is not None and not self.click_spot(position, cancel):
            return False

        if SHORTCUTS[index][2]:
            self.system.show_step(self.cycle.advance())  # a new step: the count, which belongs to the step, starts again
            self.spoken.restart()

        return True


class PointerEngine(KeysEngine):
    """The round of the Pointer tab: a click at the position of the step where the keys were pressed, and everything one thing at a time.

    `phases` is a `PointerPhases`, which says what is to be done and when: the action of the step, then its position and the right arrow again and again, as
    many times as the step asks, and then Done. Nothing is counted while something else is waited for, and what follows a click is counted from the end of the click.
    The shortcuts pressed by hand work as on the Keyboard tab.
    """

    def run(self, cancel):
        system, cycle, phases = self.system, self.cycle, self.phases

        if system.wait(cancel, self.start_delay):
            return

        was_down = system.shortcuts_down(self.bindings)

        while True:
            if system.wait(cancel, POLL):
                return

            down = system.shortcuts_down(self.bindings)
            by_hand = fired(down, was_down)
            was_down = down

            for index in by_hand:
                if not self.press_shortcut(index, cancel):
                    return

            if self.refresh.is_set():  # the arrow at Step: the list begins again from its first step, the times from zero
                self.refresh.clear()

                phases.restart()
                self.spoken.restart()
                system.show_step(cycle.reset())

            what = phases.due(system.now())

            if what is not None:
                if not self.fire(what, by_hand, cancel):
                    return

                phases.completed(what, system.now())

    def fire(self, what, by_hand, cancel):
        """Do what the phases say. False when the run was cancelled while it waited."""
        system, cycle = self.system, self.cycle

        if what == PointerPhases.ARROW:
            system.press_key(KEY_NAMES[cycle.then_code])  # the right arrow, to the app in front, as on the Keyboard tab

            return True

        if what == PointerPhases.POSITION:
            if not self.click_spot(cycle.steps[cycle.index].code, cancel):
                return False

            if cycle.pressed():  # every click is counted, said now and then
                count = self.spoken.pressed(cycle.index)

                if count is not None and self.count_on():
                    system.say(number_words(count))

            return True

        index = cycle.steps[cycle.index].entry if what == PointerPhases.ACTION else ADVANCE

        system.ping()  # it fired by itself: a sound

        if index in by_hand:
            return True  # the same one was pressed by hand as it fired: not run twice

        return self.press_shortcut(index, cancel)
