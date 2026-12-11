"""The loop that runs the steps of the Pointer tab, with nothing of any operating system in it.

It talks to the system through the `system` object it is given, so the same loop runs on every system, and is tested
with a clock that is not real. `system` has these methods (all of them may be called from the thread that runs the loop):

    now()                    seconds, from any starting point, only ever growing
    wait(cancel, seconds)    sleep up to `seconds`; True when `cancel` was set before that
    press_key(name)          press and release a key by its name ("right") in the app in front
    click(x, y)              click there, with no modifier key
    find_option(number)      where (x, y) the answer that begins with `number` and a dash ("1-this one") is in the app in front, or None when it is not there
    read_texts()             every text that the window of the app in front says (a list of strings: the question and its answers among them); only the
                             Smart Pointer tab asks for it
    shortcuts_down(bindings) for each of `bindings` (the shortcuts as they are now: Binding of key_sequence), whether it is held now: its key
                             with exactly its modifiers
    modifier_down()          whether any modifier key (Ctrl, Option or Alt, Shift, Command or Windows) is held
    ping()                   the sound of a command that fired by itself
    say(words)               say the words aloud
    show_step(index)         the step under way changed (0 is the first of the list): show it
"""
from key_sequence import ADVANCE, DEFAULT_BINDINGS, KEY_NAMES, SHORTCUTS, StepPhases, fired, number_words
from question_bank import FIRST_OPTION


class InputUnavailable(Exception):
    """A system cannot send keys and clicks here: the message says what to do, in words the person can use."""


START_DELAY = 1.0  # seconds for the app that gets the keys to come to the front before the first one is pressed
POLL = 0.01  # seconds between two looks for the shortcuts
MODIFIER_WAIT = 0.6  # the most a click waits for the modifiers to come up, so that it is not a modified click
FIND_WAIT = 3.0  # the most a step waits for its answer to be on the screen (the question may still be coming in)
FIND_POLL = 0.25  # seconds between two looks for it


class StepEngine:
    """The round of the steps of the Pointer tab, one thing at a time: a click at the option of the step, and the right arrow after it.

    `phases` is a `StepPhases`, which says what is to be done and when: the action of the step, then its press or click and the right arrow again and again, as
    many times as the step asks, and then Done. Nothing is counted while something else is waited for, and what follows a click or a key is counted from the
    end of it. The shortcuts, looked for all the while, each click the spot saved for them (when there is one) and Done also moves to the next step; they are
    also what fires by itself (the action of a step, and Done when its presses are made), told by a sound, and a shortcut pressed by hand is not.
    """

    def __init__(self, system, cycle, positions, phases, spoken, refresh, count_on, start_delay=START_DELAY, bindings=None, bank=None):
        self.system = system
        self.bank = bank  # the QuestionBank of the Smart Pointer tab, and None for the Pointer tab
        self.cycle = cycle
        self.positions = positions  # one spot (x, y) or None for each of SHORTCUTS
        self.phases = phases
        self.spoken = spoken  # the count, which lives longer than a run
        self.refresh = refresh  # an Event: set when the arrow at the first column was pressed
        self.count_on = count_on  # a function: is the count to be said
        self.start_delay = start_delay
        self.bindings = list(bindings or DEFAULT_BINDINGS)  # the keys of the shortcuts, as they were when the run began

    def act(self, step, cancel):
        """What a step does each time: a click at its option. False when the run was cancelled while it waited."""
        raise NotImplementedError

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

            if self.refresh.is_set():  # the arrow at the first column: the list begins again from its first step, the counts from zero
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

        if what == StepPhases.ARROW:
            system.press_key(KEY_NAMES[cycle.then_code])  # the right arrow, to the app in front

            return True

        if what == StepPhases.PRESS:
            if not self.act(cycle.steps[cycle.index], cancel):
                return False

            if cycle.pressed():  # every one is counted, said now and then
                count = self.spoken.pressed(cycle.index)

                if count is not None and self.count_on():
                    system.say(number_words(count))

            return True

        index = cycle.steps[cycle.index].entry if what == StepPhases.ACTION else ADVANCE

        system.ping()  # it fired by itself: a sound

        if index in by_hand:
            return True  # the same one was pressed by hand as it fired: not run twice

        return self.press_shortcut(index, cancel)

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


class PointerEngine(StepEngine):
    """Each step clicks its option: the answer that begins with its number, wherever it is on the screen each time. When it is not there after FIND_WAIT
    the run is over (and the step stays in orange), rather than click somewhere else.

    With a `bank` (the Smart Pointer tab) the number is not the one of the step but the right answer of the question on the screen each time, and the
    first answer when the bank does not know the question (a picture, say), so that the run goes on to the next."""

    def chosen(self, step):
        """The number of the answer to click: the one of the step, or what the bank says of the question on the screen."""
        if self.bank is None:
            return step.code

        return self.bank.answer(self.system.read_texts()) or FIRST_OPTION

    def act(self, step, cancel):
        system = self.system
        number = self.chosen(step)
        deadline = system.now() + FIND_WAIT

        while True:
            position = system.find_option(number)

            if position is not None:
                return self.click_spot(position, cancel)

            if system.now() >= deadline:
                cancel.set()

                return False

            if system.wait(cancel, FIND_POLL):
                return False
