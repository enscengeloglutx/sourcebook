"""A tiny language model. It counts which word comes next, and then it writes."""

import random
import sys
from collections import Counter, defaultdict
from pathlib import Path


class TinyModel:
    def __init__(self, text: str, back: int = 3):
        self.back = back
        self.next = defaultdict(Counter)
        words = text.split()
        for i in range(len(words) - back):
            seen = tuple(words[i : i + back])
            self.next[seen][words[i + back]] += 1

    def odds(self, text: str) -> dict[str, float]:
        seen = tuple(text.split()[-self.back :])
        counts = self.next.get(seen, Counter())
        return {w: n / counts.total() for w, n in counts.items()}

    def write(self, start: str, seed: int | None = None) -> str:
        chance, text = random.Random(seed), start
        limit = len(start.split()) + 100
        while (odds := self.odds(text)) and len(text.split()) < limit:
            [word] = chance.choices(list(odds), odds.values())
            text += " " + word
            if word[-1] in ".?!":
                break
        return text


if __name__ == "__main__":
    docs = Path(__file__).parents[1] / "samples/kubernetes.txt"
    model = TinyModel(docs.read_text())
    for _ in range(5):
        print("-", model.write(" ".join(sys.argv[1:]) or "A Secret is"))
