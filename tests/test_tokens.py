"""How far off is your estimate? The goal: under 20 percent."""

import json
from pathlib import Path

from llm.tokens import estimate

# 40 texts, each with the tokens Claude Haiku 5.5 counts (December 2026).
# Claude counts 8 more for every message, for its frame. We took them off.
HERE = Path(__file__).parent
FILE = HERE.parent / "samples/token_counts.jsonl"
LINES = FILE.read_text().splitlines()
TEXTS = [json.loads(line) for line in LINES]


def off(row):
    """0.5 is half too many, or half too few."""
    claude = row["claude"]
    return abs(estimate(row["text"]) - claude) / claude


def test_less_than_20_percent_off():
    mean = sum(map(off, TEXTS)) / len(TEXTS)
    worst = sorted(TEXTS, key=off)[-5:]
    names = ", ".join(row["name"] for row in worst)
    assert mean < 0.20, f"{mean:.0%} off. Worst: {names}"


def test_an_empty_text_is_free():
    assert estimate("") == 0
