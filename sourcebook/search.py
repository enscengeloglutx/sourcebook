"""Finds the chunks that mean what a question means, or the ones that share its words.

uv run python -m sourcebook.search "My container keeps crashing"
"""

import json
import re
import sys
from functools import cache

import numpy as np

from sourcebook.chunks import CHUNKS
from sourcebook.embed import embed, vectors


def words(text: str) -> set[str]:
    """Each word once, in small letters: "A pod or two pods?" -> {"a", "pod", "or", "two", "pods"}"""
    return set(re.findall(r"[a-z0-9]+", text.lower()))


@cache  # reading all the chunks takes a moment, so it happens only once
def chunks() -> list[dict]:
    if not CHUNKS.exists():
        sys.exit("There are no chunks yet. Cut the pages first: uv run python -m sourcebook.chunks")
    found = [json.loads(line) for line in CHUNKS.read_text().splitlines()]
    return [chunk | {"words": words(chunk["text"])} for chunk in found]


@cache
def numbers() -> np.ndarray:
    return vectors()


def by_words(question: str, k: int = 5) -> list[dict]:
    """The k chunks that share the most words with the question, the best one first."""
    asked = words(question)
    best = sorted(chunks(), key=lambda chunk: -len(asked & chunk["words"]))[:k]
    return [chunk | {"score": len(asked & chunk["words"])} for chunk in best]


def by_meaning(question: str, k: int = 5) -> list[dict]:
    """The k chunks whose numbers are the most similar to the numbers of the question."""
    similar = numbers() @ embed([question])[0]  # the cosine similarity with every chunk
    best = np.argsort(-similar)[:k]
    return [chunks()[n] | {"score": float(similar[n])} for n in best]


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
