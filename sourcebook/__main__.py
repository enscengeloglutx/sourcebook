"""Sourcebook finds five chunks of the docs, and Claude answers from them.

uv run python -m sourcebook "How do I delete a pod?"
"""

import json
import sys
from pathlib import Path

from llm.client import ask
from sourcebook.search import search

SYSTEM_PROMPT = Path("prompts/answer.md")
ADDRESSES = Path("data/addresses.json")  # where each page is on the internet


def answer(question: str) -> tuple[str, list[str]]:
    """What Claude says, and the names of the pages that it got for that."""
    found = search(question)
    texts = [f"<page>\n{one['text']}\n</page>" for one in found]
    said = ask("\n\n".join([*texts, question]), system=SYSTEM_PROMPT.read_text())
    return said, list(dict.fromkeys(one["page"] for one in found))  # each page once


def main() -> None:
    question = " ".join(sys.argv[1:])
    if not question:
        sys.exit('Ask something: uv run python -m sourcebook "How do I delete a pod?"')
    said, pages = answer(question)
    print(f"{said}\n")
    addresses = json.loads(ADDRESSES.read_text())
    for page in pages:
        print("From", page, addresses.get(page, ""))


if __name__ == "__main__":
    main()
