"""The questions Auto GPLX knows the answer to: the bank behind the Smart Pointer tab, with nothing of any operating system in it.

The bank is a file, questions.json, a list of {"q": the question, "a": the number of the right answer, "o": [the answers, in the order of the book]}. It is
looked for beside the app (in its Resources when it is a bundle) and AUTO_GPLX_QUESTIONS names another file, for tests. A copy without the file has no
Smart Pointer tab: it cannot start, and says why.

Given what a window says (every text in it) the bank tells which of its questions is among them, and the number of its right answer on the screen: the
answer that has the words of the right one, wherever the window puts it. The texts are compared with no capitals, marks or spaces, so that a wrapped line
or another dash does not make a question another one.
"""
import json
import os
import re
import unicodedata
from collections import namedtuple

from key_sequence import OPTION_COUNT, OPTION_DASHES

BANK_NAME = "questions.json"
BANK_FILE_VARIABLE = "AUTO_GPLX_QUESTIONS"
FIRST_OPTION = 1  # what is clicked when the question is not in the bank (a picture is no text), or is not told apart: the first answer, to go on
OPTION_BEGIN = re.compile(rf"^\s*([1-{OPTION_COUNT}])\s*[{OPTION_DASHES}.)]\s*")  # "1-" in front of an answer on the screen
QUESTION_NUMBER = re.compile(r"^(câu)?\d+")  # "Câu 12." in front of a question on the screen, when the text of the question is compared (no spaces or marks left)

# A question of the bank: the number of its right answer, its answers and the words of the right one (all of them as they are compared).
Entry = namedtuple("Entry", "answer options correct")


def normalize(text):
    """A text as it is compared: one form of each letter, no capitals, and neither marks nor spaces (a word that a page breaks in two is the same word)."""
    return re.sub(r"\W+", "", unicodedata.normalize("NFC", str(text)).lower())


def answers_shown(texts):
    """The answers that a window shows: {number: words}, from the texts that begin with a number and a dash."""
    shown = {}

    for text in texts:
        begin = OPTION_BEGIN.match(str(text))

        if begin:
            shown.setdefault(int(begin.group(1)), normalize(str(text)[begin.end():]))

    return shown


class QuestionBank:
    """The questions, each told by its text. `entries`: (question, number of the right answer, the answers) of each."""

    def __init__(self, entries):
        self.by_text = {}

        for question, answer, options in entries:
            words = tuple(normalize(option) for option in options)

            self.by_text.setdefault(normalize(question), []).append(Entry(answer, frozenset(words), words[answer - 1]))

    def __len__(self):
        return sum(len(group) for group in self.by_text.values())

    def answer(self, texts):
        """The number of the right answer on the screen of the question that is among `texts` (all that a window says), or None when none is, or it is not
        told apart.

        Some questions of the book are the same words with another picture, and so another right answer: the answers on the screen say which it is, and
        when they do not (the same answers, and a different one right), it is none."""
        shown = {normalize(text) for text in texts}
        found = {entry for text in shown | {QUESTION_NUMBER.sub("", text) for text in shown} for entry in self.by_text.get(text, ())}
        listed = answers_shown(texts)

        if len(found) > 1:
            found = {entry for entry in found if entry.options == set(listed.values())} or found

        if len({entry.correct for entry in found}) != 1:
            return None  # no question, or the words of the right answer are not one

        where = [number for number, words in listed.items() if words == next(iter(found)).correct]

        if len(where) == 1:
            return where[0]  # the answer with the words of the right one, wherever the window has put it

        numbers = {entry.answer for entry in found}  # its words are not on the screen (the window says them otherwise): the number of the book

        return next(iter(numbers)) if len(numbers) == 1 else None


def bank_path(environment=None):
    environment = os.environ if environment is None else environment

    return environment.get(BANK_FILE_VARIABLE) or os.path.join(environment.get("RESOURCEPATH") or os.path.dirname(os.path.abspath(__file__)), BANK_NAME)


def load_bank(path=None):
    """The bank in the file, or None when there is no file, it cannot be read, or it holds no question (a question that is not as it should be is left out)."""
    try:
        with open(path or bank_path(), encoding="utf-8") as file:
            items = json.load(file)
    except (OSError, ValueError):
        return None

    entries = []

    for item in items if isinstance(items, list) else ():
        question, answer, options = (item.get(key) for key in ("q", "a", "o")) if isinstance(item, dict) else (None, None, None)

        if (
            isinstance(question, str) and question.strip() and isinstance(options, list) and all(isinstance(option, str) for option in options)
            and type(answer) is int and 1 <= answer <= min(OPTION_COUNT, len(options))
        ):
            entries.append((question, answer, options))

    return QuestionBank(entries) if entries else None
