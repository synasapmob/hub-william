"""Tests for the bank of questions of the Smart Pointer tab (question_bank.py): which question a window shows and where its right answer is.

Nothing of an operating system is in it, so these are the same tests on every system.
"""

from pathlib import Path
import json
import os
import sys
import tempfile
import unittest

SOURCE = Path(__file__).resolve().parents[3] / "public" / "auto-gplx"

sys.path.insert(0, str(SOURCE))

import question_bank as bank  # noqa: E402

COLOUR = ("Which colour is the sky?", 3, ["Red", "Green", "Blue"])


def window(question, *answers):
    """What a window says: some words of its own, the question, and the answers as the window numbers them."""
    return ["Quiz 1 of 5", question, *(f"{number}-{text}" for number, text in enumerate(answers, 1)), "Previous", "Next"]


class AnswerTest(unittest.TestCase):
    def test_the_question_is_found_among_the_texts_and_its_right_answer_is_the_one_with_the_words_of_the_right_one(self):
        known = bank.QuestionBank([COLOUR])

        self.assertEqual(known.answer(window("Which colour is the sky?", "Red", "Green", "Blue")), 3)
        self.assertEqual(known.answer(window("Which colour is the sky?", "Blue", "Red", "Green")), 1)  # the window put it first: that is where it is

    def test_capitals_marks_spaces_and_a_number_before_the_question_make_no_difference(self):
        known = bank.QuestionBank([("Phần của đường bộ được sử dụng là gì?", 2, ["Mặt đường.", "Phần đường xe chạy."])])

        for text in ("PHẦN CỦA ĐƯỜNG BỘ ĐƯỢC SỬ DỤNG LÀ GÌ", "Câu 12. Phần của đường  bộ được sử dụng là gì?", "12 - Phần của đường bộ được sử dụng là gì?"):
            self.assertEqual(known.answer(window(text, "Mặt đường", "Phần đường xe chạy")), 2, text)

    def test_a_question_that_is_not_in_the_bank_or_a_window_that_says_nothing_has_no_answer(self):
        known = bank.QuestionBank([COLOUR])

        self.assertIsNone(known.answer(window("What is this sign?", "Stop", "Go")))
        self.assertIsNone(known.answer([]))

    def test_the_number_of_the_book_is_the_one_when_the_window_does_not_have_the_words_of_the_right_answer(self):
        known = bank.QuestionBank([COLOUR])

        self.assertEqual(known.answer(window("Which colour is the sky?", "Crimson", "Lime", "Azure")), 3)

    def test_the_same_words_with_another_picture_are_told_apart_by_their_answers_and_by_nothing_else_are_not_told(self):
        known = bank.QuestionBank([
            ("Which sign?", 1, ["Sign 1", "Sign 2", "Sign 3"]),
            ("Which sign?", 2, ["Sign 1", "Sign 2", "Sign 3", "Signs 2 and 3"]),  # another picture, and a fourth answer
            ("Who goes first?", 1, ["Car", "Bike"]),
            ("Who goes first?", 2, ["Car", "Bike"]),  # the same answers: only the picture says
        ])

        self.assertEqual(known.answer(window("Which sign?", "Sign 1", "Sign 2", "Sign 3")), 1)
        self.assertEqual(known.answer(window("Which sign?", "Sign 1", "Sign 2", "Sign 3", "Signs 2 and 3")), 2)
        self.assertIsNone(known.answer(window("Who goes first?", "Car", "Bike")))

    def test_the_same_question_with_the_same_right_words_in_another_place_is_still_told(self):
        known = bank.QuestionBank([("Who yields?", 1, ["Mine", "Theirs"]), ("Who yields?", 2, ["Theirs", "Mine"])])

        self.assertEqual(known.answer(window("Who yields?", "Mine", "Theirs")), 1)
        self.assertEqual(known.answer(window("Who yields?", "Theirs", "Mine")), 2)


class LoadTest(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.mkdtemp()

    def write(self, content):
        path = os.path.join(self.folder, "questions.json")

        with open(path, "w", encoding="utf-8") as file:
            file.write(content if isinstance(content, str) else json.dumps(content))

        return path

    def test_a_file_of_questions_is_a_bank(self):
        loaded = bank.load_bank(self.write([{"q": COLOUR[0], "a": COLOUR[1], "o": COLOUR[2]}]))

        self.assertEqual(len(loaded), 1)
        self.assertEqual(loaded.answer(window(*([COLOUR[0]] + COLOUR[2]))), 3)

    def test_no_file_or_one_that_is_not_a_list_of_questions_is_no_bank_and_a_question_that_is_wrong_is_left_out(self):
        good = {"q": "Q?", "a": 1, "o": ["A", "B"]}

        self.assertIsNone(bank.load_bank(os.path.join(self.folder, "missing.json")))
        self.assertIsNone(bank.load_bank(self.write("not json")))
        self.assertIsNone(bank.load_bank(self.write({"q": "Q?"})))
        self.assertIsNone(bank.load_bank(self.write([{"q": "Q?", "a": 9, "o": ["A", "B"]}])))
        self.assertEqual(len(bank.load_bank(self.write([good, {"q": "", "a": 1, "o": ["A"]}, {"q": "R?", "a": 3, "o": ["A", "B"]}, "x", good]))), 2)

    def test_the_variable_names_another_file_and_the_resources_of_a_bundle_are_where_it_is_looked_for(self):
        self.assertEqual(bank.bank_path({"AUTO_GPLX_QUESTIONS": "/elsewhere/q.json"}), "/elsewhere/q.json")
        self.assertEqual(bank.bank_path({"RESOURCEPATH": "/Applications/Auto GPLX.app/Contents/Resources"}), "/Applications/Auto GPLX.app/Contents/Resources/questions.json")
        self.assertEqual(bank.bank_path({}), str(SOURCE / "questions.json"))


if __name__ == "__main__":
    unittest.main()
