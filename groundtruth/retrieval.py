"""How often does each search find the right page? It looks up every question in groundtruth/questions.txt.

uv run python -m groundtruth.retrieval

Claude isn't asked, so this costs nothing.
"""

import json
from pathlib import Path

from sourcebook.search import SEARCHES

QUESTIONS, RESULTS = Path("groundtruth/questions.txt"), Path("groundtruth/retrieval.json")


def read(text: str) -> list[tuple[set[str], str]]:
    """concepts/pods, tasks/pods | What is a pod?   ->   ({"concepts/pods", "tasks/pods"}, "What ...")"""
    lines = [line for line in text.splitlines() if line.strip() and not line.startswith("#")]
    pairs = [line.split("|", 1) for line in lines]
    return [({page.strip() for page in pages.split(",")}, words.strip()) for pages, words in pairs]


def main() -> None:
    questions, results = read(QUESTIONS.read_text()), {}
    print("  ".join(f"{name:7}" for name in SEARCHES))
    for right, question in questions:
        pages = {name: {one["page"] for one in find(question)} for name, find in SEARCHES.items()}
        results[question] = {name: bool(right & found) for name, found in pages.items()}
        marks = ["ok" if good else "<-" for good in results[question].values()]
        print("  ".join(f"{mark:7}" for mark in marks), question)
    found = {name: sum(one[name] for one in results.values()) for name in SEARCHES}
    print(
        "\nThe right page: "
        + ", ".join(f"{name} {n} of {len(questions)}" for name, n in found.items())
    )
    saved = {"of": len(questions), "found": found, "questions": results}
    RESULTS.write_text(json.dumps(saved, indent=1) + "\n")


if __name__ == "__main__":
    main()
