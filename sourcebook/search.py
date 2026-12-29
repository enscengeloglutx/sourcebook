"""Finds the chunks that mean what a question means, or the ones that share its words.

uv run python -m sourcebook.search "My container keeps crashing"
"""

import re
import sys
from functools import cache

from sourcebook.embed import embed
from sourcebook.ingest import index

EMPTY = "The index is empty. Fill it first: uv run python -m sourcebook.ingest"


def words(text: str) -> set[str]:
    """Each word once, in small letters: "A pod or two pods?" -> {"a", "pod", "or", "two", "pods"}"""
    return set(re.findall(r"[a-z0-9]+", text.lower()))


@cache  # reading all the chunks takes a moment, so it happens only once
def chunks() -> list[dict]:
    """Every chunk in the index, with its words."""
    stored = index().get(include=["documents", "metadatas"])
    if not stored["ids"]:
        sys.exit(EMPTY)
    found = zip(stored["ids"], stored["documents"], stored["metadatas"])
    return [
        {"id": id, "page": about["page"], "for": about["for"], "text": text, "words": words(text)}
        for id, text, about in found
    ]


def by_words(question: str, k: int = 5, team: bool = False) -> list[dict]:
    """The k chunks that share the most words with the question, the best one first."""
    asked = words(question)
    allowed = [chunk for chunk in chunks() if team or chunk["for"] == "everybody"]
    best = sorted(allowed, key=lambda chunk: -len(asked & chunk["words"]))[:k]
    return [chunk | {"score": len(asked & chunk["words"])} for chunk in best]


def by_meaning(question: str, k: int = 5, team: bool = False) -> list[dict]:
    """The k chunks whose numbers are the most similar to the numbers of the question."""
    if not index().count():
        sys.exit(EMPTY)
    found = index().query(
        query_embeddings=embed([question]),
        n_results=k,
        # the team's chunks are left out before the search, not after it
        where=None if team else {"for": "everybody"},
        include=["documents", "metadatas", "distances"],
    )
    rows = zip(found["ids"][0], found["documents"][0], found["metadatas"][0], found["distances"][0])
    return [
        {"id": id, "page": about["page"], "text": text, "score": 1 - distance}
        for id, text, about, distance in rows
    ]


SEARCHES = {"words": by_words, "meaning": by_meaning}
search = by_meaning  # the one that Sourcebook uses


def main() -> None:
    question = " ".join(sys.argv[1:])
    for name, find in SEARCHES.items():
        print(f"by {name}")
        for found in find(question):
            print(f"  {found['score']:5.2f}  {found['id']}")
            print(f"         {' '.join(found['text'].split())[:90]}")
        print()


if __name__ == "__main__":
    main()
