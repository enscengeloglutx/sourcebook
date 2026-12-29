"""Which Claude gets my question right? Asks each one five times."""

import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from textwrap import shorten

from llm.client import LOG, ask

PRICES = {  # dollars for a million tokens, in and out
    "claude-haiku-5-5": (0.10, 0.50),
    "claude-sonnet-5-6": (2, 10),
    "claude-opus-5-6": (4, 20),
}
NOTEBOOK, ANSWERS = Path("EXPERIMENTS.md"), Path("logs/answers.txt")
HEAD = """# Experiments

| Question | Must say | Haiku | Sonnet | Opus |
|---|---|---|---|---|
"""


def right(answer: str, must_say: str) -> bool:
    """Does it say that, as a word or a number of its own?"""
    alone = rf"(?<!\w){re.escape(must_say)}(?!\w)"
    return bool(re.search(alone, answer, re.I))


def plain(text: str) -> str:
    """5,000 is 5000."""
    return re.sub(r"(?<=\d),(?=\d{3}(?!\d))", "", text)


def one_answer(question: str, model: str) -> str:
    try:
        return ask(question, model=model)
    except Exception as problem:  # not whole, no key, no internet
        print(f"{model}: {str(problem)[:120]}")
        return ""  # neither right nor wrong


def price(model: str, times: int) -> str:
    """What 1,000 calls like its last ones in the log would cost."""
    lines = LOG.read_text().splitlines() if LOG.exists() else []
    rows = [json.loads(line) for line in lines]
    rows = [row for row in rows if row["model"] == model][-times:]
    cost_in, cost_out = PRICES[model]
    dollars = sum(row["input_tokens"] * cost_in for row in rows)
    dollars += sum(row["output_tokens"] * cost_out for row in rows)
    dollars /= max(1, len(rows)) * 1000
    return f"${dollars:.2f} for 1,000 questions like this one"


def compare(question: str, must_say: str, times: int = 5) -> dict[str, int]:
    """How often is each Claude right?"""
    print(f"A right answer must say: {must_say}")
    counts, cells = {}, []
    for model in PRICES:
        jobs = [question] * times, [model] * times
        with ThreadPoolExecutor(times) as side_by_side:
            answers = [a for a in side_by_side.map(one_answer, *jobs) if a]
        counts[model] = sum(right(plain(a), plain(must_say)) for a in answers)
        score = f"{counts[model]} of {len(answers)}" if answers else "no answer"
        cells.append(score)
        print(f"\n{model}: {score}")
        if answers:
            print(price(model, times))
            print(shorten(answers[0], 200, placeholder=" ..."))
        keep(question, model, answers)
    add_row(question, must_say, cells)
    return counts


def keep(question: str, model: str, answers: list[str]) -> None:
    ANSWERS.parent.mkdir(exist_ok=True)
    with ANSWERS.open("a") as file:
        file.write("\n\n".join([f"## {model}: {question}", *answers]) + "\n\n")


def add_row(question: str, must_say: str, cells: list[str]) -> None:
    book = NOTEBOOK.read_text() if NOTEBOOK.exists() else HEAD
    row = [" ".join(question.split()), must_say, *cells]
    line = " | ".join(cell.replace("|", r"\|") for cell in row)
    NOTEBOOK.write_text(f"{book.rstrip()}\n| {line} |\n")


if __name__ == "__main__":
    if len(sys.argv) != 3 or not sys.argv[2].strip():
        sys.exit("uv run python -m warmups.compare 'question' 'must say'")
    compare(*sys.argv[1:])
