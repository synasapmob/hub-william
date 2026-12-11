"""Makes the bank of questions of the Smart Pointer tab of Auto GPLX from the book of the questions (a PDF in which the right answer of each question is
underlined): python make_auto_gplx_questions.py <book.pdf> <questions.json>   (needs `pip install pdfplumber`)

The right answer is not in the text of the PDF but in a thin rectangle drawn at the foot of its lines, so each line of text is looked at together with the
rectangles under it. A question is a line that begins with "Câu N." (counted in order) and an answer a line that begins with "N." (counted 1, 2, 3...);
two answers on one line, or in two columns ("1. ... 3. ..." over "2. ... 4. ..."), are told apart by where the rectangle lies along the line.

Nothing is written unless every question has its numbers in order, two answers or more, and exactly one underlined answer: what is wrong is listed instead.
The file is a list of {"q": the question, "a": the number of the right answer, "o": [the answers]}.
"""
import json
import re
import sys

import pdfplumber

QUESTION = re.compile(r"^Câu\s+(\d+)\s*[.:]\s*(.*)$")
OPTION = re.compile(r"^(\d)\.\s+(.*)$")
HEADING = re.compile(r"^(CHƯƠNG|PHẦN|MỤC)\b")
FIRST_PAGE = 5  # the pages before it are the cover, the authors and the preface
MOST_OPTIONS = 4


def underlined(line, rects, left, right):
    """Whether a thin rectangle lies at the foot of the line, under its part from `left` to `right`."""
    height = line["bottom"] - line["top"]

    return any(
        line["top"] + 0.5 * height <= rect["top"] <= line["bottom"] + 2 and min(rect["x1"], right) - max(rect["x0"], left) > 4
        for rect in rects
    )


def parts(line, taken):
    """A line cut where it holds more answers: [(text, left, right)]. `taken`: the numbers of the answers the question has already."""
    plain = re.sub(r"\s+", " ", line["text"]).strip()
    free = [number for number in range(1, MOST_OPTIONS + 1) if number not in taken]

    if QUESTION.match(plain) or not any(re.search(rf"\s{number}\.\s", plain) for number in free):
        return [(plain, line["x0"], line["x1"])]  # the usual line, and the line of a question: one part

    # the text of the characters, with a space where two of them are apart
    chars = [char for char in line["chars"] if char["text"].strip()]
    letters, places = [], []

    for position, char in enumerate(chars):
        if position and char["x0"] - chars[position - 1]["x1"] > 1.0:
            letters.append(" ")
            places.append(char)

        letters.append(char["text"])
        places.append(char)

    text = "".join(letters)
    cuts = [0]
    last = 0  # the number of the last answer cut on this line: the next is a greater one that the question has not got yet

    for found in re.finditer(r"(?:(?<=\s)|^)(\d)\.\s", text):
        number = int(found.group(1))

        if number in taken or number <= last or number > MOST_OPTIONS:
            continue

        if found.start() > 0:
            cuts.append(found.start())

        last = number

    cuts.append(len(text))
    result = []

    for start, end in zip(cuts, cuts[1:]):
        piece = text[start:end]

        if piece.strip():
            first, final = start + len(piece) - len(piece.lstrip()), start + len(piece.rstrip())  # from the first letter to the last: not the space between columns

            result.append((piece.strip(), places[first]["x0"], places[final - 1]["x1"]))

    return result


def read_questions(path):
    """The questions of the PDF: [{"number", "question", "options": [{"number", "text", "lines", "underlined"}], "page"}]."""
    questions = []
    current = None
    in_heading = False  # the heading of a chapter goes on, in capitals, over more lines

    with pdfplumber.open(path) as pdf:
        for index, page in enumerate(pdf.pages, start=1):
            if index < FIRST_PAGE:
                continue

            rects = [item for item in page.rects if abs(item["bottom"] - item["top"]) < 2 and item["x1"] - item["x0"] > 8]

            for line in page.extract_text_lines(layout=False, strip=True, return_chars=True):
                text = re.sub(r"\s+", " ", line["text"]).strip()

                if re.fullmatch(r"\d{1,3}", text) and line["top"] < 60:  # the number of the page
                    continue

                if in_heading and not any(letter.islower() for letter in text) and not QUESTION.match(text):
                    continue

                in_heading = False

                if HEADING.match(text):
                    in_heading = True

                    continue

                segments = parts(line, {option["number"] for option in current["options"]} if current else set())

                for text, left, right in segments:
                    under = underlined(line, rects, left, right)
                    asked = QUESTION.match(text)

                    if asked:
                        current = {"number": int(asked.group(1)), "question": asked.group(2), "options": [], "page": index}
                        questions.append(current)

                        continue

                    if current is None:
                        continue  # before the first question

                    option = OPTION.match(text)
                    taken = {entry["number"] for entry in current["options"]}
                    in_order = option and int(option.group(1)) == len(taken) + 1
                    in_columns = option and len(segments) > 1 and int(option.group(1)) not in taken and int(option.group(1)) <= MOST_OPTIONS

                    if in_order or in_columns:
                        current["options"].append({"number": int(option.group(1)), "text": option.group(2), "lines": 1, "underlined": int(under)})
                    elif current["options"]:
                        last = current["options"][-1]  # the line that goes on with the last answer
                        last["text"] += " " + text
                        last["lines"] += 1
                        last["underlined"] += int(under)
                    else:
                        current["question"] += " " + text

    for item in questions:
        item["options"].sort(key=lambda option: option["number"])

    return questions


def problems(questions):
    """What is wrong with the questions read, one line each (none when they are all as they should be)."""
    found = []

    if [item["number"] for item in questions] != list(range(1, len(questions) + 1)):
        found.append("the numbers of the questions are not 1, 2, 3... in order")

    for item in questions:
        numbers = [option["number"] for option in item["options"]]
        marked = [option["number"] for option in item["options"] if option["underlined"] > 0]
        partial = [option["number"] for option in item["options"] if 0 < option["underlined"] < option["lines"]]
        where = f"Câu {item['number']} (page {item['page']})"

        if len(numbers) < 2 or numbers != list(range(1, len(numbers) + 1)):
            found.append(f"{where}: the answers are numbered {numbers}")
        elif len(marked) != 1:
            found.append(f"{where}: the underlined answers are {marked}")
        elif partial:
            found.append(f"{where}: answer {partial} is underlined on some of its lines only")

    return found


def bank_of(questions):
    return [
        {
            "q": re.sub(r"\s+", " ", item["question"]).strip(),
            "a": next(option["number"] for option in item["options"] if option["underlined"] > 0),
            "o": [re.sub(r"\s+", " ", option["text"]).strip() for option in item["options"]],
        }
        for item in questions
    ]


def main(arguments):
    if len(arguments) != 2:
        print(__doc__)

        return 2

    questions = read_questions(arguments[0])
    wrong = problems(questions)

    print(f"{len(questions)} questions read")

    if wrong:
        print(f"{len(wrong)} things are wrong, and nothing was written:")

        for line in wrong:
            print("   ", line)

        return 1

    with open(arguments[1], "w", encoding="utf-8") as file:
        json.dump(bank_of(questions), file, ensure_ascii=False, indent=1)
        file.write("\n")

    print(f"written: {arguments[1]}")

    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
