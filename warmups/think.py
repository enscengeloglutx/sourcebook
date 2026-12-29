"""Some questions need two looks. So the model takes notes."""

import sys
from collections import Counter
from pathlib import Path

from warmups.look import LookingModel


def think(model, facts: str, steps: list[str], seed=None) -> list[str]:
    """Each step begins a sentence. {} stands for the last answer."""
    text, answer, notes = facts, "", []
    for step in steps:
        start = step.format(answer)
        text = model.write(f"{text} {start}", seed)
        notes.append(text[text.rindex(start) :])
        answer = notes[-1].split()[-1].strip(".?!")
    return notes


def often(model, facts: str, steps: list[str], times=100) -> Counter:
    """Asks again and again, and counts the last words."""
    runs = [think(model, facts, steps, seed) for seed in range(times)]
    return Counter(notes[-1].split()[-1].strip(".?!") for notes in runs)


def main(facts: str, steps: list[str]) -> None:
    docs = Path(__file__).parents[1] / "samples/kubernetes.txt"
    model = LookingModel(docs.read_text())
    facts = " ".join(facts.split())
    print("\n".join(think(model, facts, steps)))
    for answer, count in often(model, facts, steps).most_common():
        print(f"{count:4}  {answer}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2:])
