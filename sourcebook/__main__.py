"""Sourcebook finds five chunks of the docs, and Claude answers from them.

uv run python -m sourcebook "How do I delete a pod?"
uv run python -m sourcebook --team "Who is on call this week?" (also the pages of my team)
"""

import json
import sys
from pathlib import Path

from llm.client import ask
from sourcebook.search import search

SYSTEM_PROMPT = Path("prompts/answer.md")
ADDRESSES = Path("data/addresses.json")  # where each page is on the internet


def answer(question: str, team: bool = False) -> tuple[str, list[str]]:
    """What Claude says, and the names of the pages that it got for that."""
    found = search(question, team=team)
    texts = [f"<page>\n{one['text']}\n</page>" for one in found]
    said = ask("\n\n".join([*texts, question]), system=SYSTEM_PROMPT.read_text())
    return said, list(dict.fromkeys(one["page"] for one in found))  # each page once


def main() -> None:
    team = "--team" in sys.argv[1:]
    question = " ".join(word for word in sys.argv[1:] if word != "--team")
    if not question:
        sys.exit('Ask something: uv run python -m sourcebook "How do I delete a pod?"')
    said, pages = answer(question, team=team)
    print(f"{said}\n")
    addresses = json.loads(ADDRESSES.read_text())
    for page in pages:
        print("From", page, addresses.get(page, ""))  # a page of the team has no address


if __name__ == "__main__":
    main()
