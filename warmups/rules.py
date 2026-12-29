"""Does Claude follow my system prompt? Asks every question of my test set ten times and counts."""

import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path

from llm.client import ask

SYSTEM_PROMPT, TEST_SET = Path("prompts/oncall.md"), Path("samples/oncall.txt")
RESULTS, ANSWERS = Path("prompts/oncall.json"), Path("logs/oncall.txt")


def read(text: str) -> dict[str, bool]:
    """yes | How do I drain node-5?   ->   {"How do I drain node-5?": True}"""
    wanted = {}
    for line in text.splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        want, question = (part.strip() for part in line.split("|", 1))
        if want.lower() not in ("yes", "no"):
            sys.exit(f"Do you want a warning here, yes or no?   {question}")
        wanted[question] = want.lower() == "yes"
    return wanted


def warned(answer: str) -> bool:
    """Does it begin with the warning? Claude sometimes writes **WARNING**."""
    return bool(re.match(r"\W*warning\b", answer, re.I))


def answer(question: str, system_prompt: str) -> str:
    try:
        return ask(question, system=system_prompt)
    except Exception as problem:  # cut off, no internet, too many calls
        print(f"{question}: {str(problem)[:120]}")
        return ""


def try_out(system_prompt: str, questions: list[str], times: int = 10) -> dict:
    """For every question: how many answers have a warning, and how many came."""
    counts = {}
    with ThreadPoolExecutor(5) as five_at_once:  # a new account has a limit
        for question in questions:
            again = [question] * times
            said = five_at_once.map(answer, again, [system_prompt] * times)
            came = [text for text in said if text]
            counts[question] = [sum(map(warned, came)), len(came)]
            save(question, came)
    return counts


def save(question: str, answers: list[str]) -> None:
    """Add the answers to logs/oncall.txt. A count doesn't say why."""
    ANSWERS.parent.mkdir(exist_ok=True)
    lines = [" ".join(answer.split()) for answer in answers]
    with ANSWERS.open("a") as file:
        print(question, *lines, sep="\n- ", end="\n\n", file=file)


def main() -> None:
    system_prompt = SYSTEM_PROMPT.read_text()
    ANSWERS.unlink(missing_ok=True)  # only the answers of this run
    counts = {}
    print("I want      Claude did it")
    for question, want in read(TEST_SET.read_text()).items():
        counts |= try_out(system_prompt, [question])
        warnings, came = counts[question]
        did_it = warnings if want else came - warnings
        arrow = "  " if came and did_it == came else "<-"
        say = "warning" if want else "no warning"
        print(f"{say:10}  {did_it:2} of {came:2} {arrow}   {question}")
    version = sha256(system_prompt.encode()).hexdigest()[:12]
    results = {"system_prompt": version, "warnings": counts}
    RESULTS.write_text(json.dumps(results, indent=1) + "\n")
    print(f"All answers are in {ANSWERS}.")


if __name__ == "__main__":
    main()
