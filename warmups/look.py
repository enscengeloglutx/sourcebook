"""The tiny model learns to look back over the text in front of it: attention."""

import json
import math
import sys
from pathlib import Path

from warmups.tiny import TinyModel

SAMPLES = Path(__file__).parents[1] / "samples"
NUMBERS = json.loads((SAMPLES / "word_numbers.json").read_text())
SHARP = 12  # how much more the best fit gets than the others


def alike(a: str, b: str) -> float:
    a, b = (word.lower().strip(".,:;?!") for word in (a, b))
    if a == b:
        return 1.0
    pairs = zip(NUMBERS.get(a, []), NUMBERS.get(b, []))
    return sum(x * y for x, y in pairs)


def fit(before: list[str], now: list[str]) -> float:
    pairs = zip(reversed(before), reversed(now))
    return sum(alike(a, b) for a, b in pairs)


def fits(text: str) -> list[float]:
    words = text.split()
    ends = [i for i, word in enumerate(words) if word[-1] in ".?!"]
    start = ends[-1] + 1 if ends else 0
    return [fit(words[:i], words[start:]) for i in range(start)]


class LookingModel(TinyModel):
    def attention(self, text: str) -> list[float]:
        scores = fits(text)
        best = max(scores, default=0)
        weights = [math.exp(SHARP * (score - best)) for score in scores]
        return [weight / sum(weights) for weight in weights]

    def odds(self, text: str) -> dict[str, float]:
        if max(fits(text), default=0) < 2:
            return super().odds(text)
        odds = {}
        for word, share in zip(text.split(), self.attention(text)):
            odds[word] = odds.get(word, 0) + share
        return odds


def main(text: str) -> None:
    model = LookingModel((SAMPLES / "kubernetes.txt").read_text())
    text = " ".join(text.split())
    print("...", model.write(text)[len(text) + 1 :])
    odds = model.odds(text)
    for word in sorted(odds, key=lambda word: -odds[word])[:3]:
        print(f"  {odds[word]:4.0%}  {word}")


if __name__ == "__main__":
    main(" ".join(sys.argv[1:]))
