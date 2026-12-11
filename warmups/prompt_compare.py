"""Day 8: the old prompt against the new system prompt, same inputs, several runs each.

Run from the repo root: uv run python -m warmups.prompt_compare
"""

import re

from llm.client import ask
from warmups.hello_llm import OLD_PROMPT, SYSTEM_PROMPT

CONCEPTS = ["a context window", "a token", "temperature"]
RUNS = 3


def check(text: str) -> dict:
    """What the new prompt's rules ask for, measured on the reply text."""
    sentences = [s for s in re.split(r"(?<=[.!?])\s+", text.strip()) if s]
    return {
        "sentences": len(sentences),
        "markdown": bool(re.search(r"\*\*|^#|^\s*[-*] ", text, re.M)),
        "preamble": bool(re.match(r"(sure|great|good question|certainly|of course)\b", text, re.I)),
    }


VERSIONS = {
    "old": lambda c: dict(prompt=OLD_PROMPT.format(concept=c)),
    "new": lambda c: dict(prompt=f"What is {c}?", system=SYSTEM_PROMPT),
}

for concept in CONCEPTS:
    for version, build in VERSIONS.items():
        for run in range(1, RUNS + 1):
            args = build(concept)
            r = ask(args.pop("prompt"), allow_truncated=True, **args)
            c = check(r.text)
            thinking = "thinking" in r.blocks
            print(
                f"{concept:16} {version} run {run}: sentences={c['sentences']} "
                f"markdown={c['markdown']} preamble={c['preamble']} thinking={thinking} "
                f"out={r.output_tokens} {r.latency_ms}ms [{r.stop_reason}]"
            )
