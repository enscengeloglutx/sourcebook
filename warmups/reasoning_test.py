"""Day 9: "think step by step" vs an effort setting, on one multi-step question.

Two ways of asking x two effort levels x 5 runs = 20 calls.
Run from the repo root: uv run python -m warmups.reasoning_test
"""

import re
import statistics

from llm.client import ask

QUESTION = (
    "A model has a 200,000-token context window. Your system prompt is 766 tokens, "
    "you reserve 1,024 tokens for the reply (max_tokens), and you keep a 2,000-token "
    "safety margin. Each email averages 340 tokens. How many whole emails fit in one request?"
)
ANSWER = 577  # by hand: (200,000 - 766 - 1,024 - 2,000) / 340 = 577.09, so 577 whole emails
WAYS = {
    "plain": QUESTION + "\nReply with the number only.",
    "step-by-step": QUESTION + "\nThink step by step.",
}
EFFORTS = ["low", "high"]
RUNS = 5


def gives_answer(text: str, answer: int = ANSWER) -> bool:
    """Does the reply state the answer as a whole number? Not the last number: a worked
    reply often ends with a check ("577 x 340 = 196,180, leaving 30 unused").
    577.09 does not count; 577 at the end of a sentence does."""
    return re.search(rf"(?<![\d.,]){answer}(?![\d]|[.,]\d)", text) is not None


def number_only(text: str) -> bool:
    """Could a program read the reply as it stands? Just the number, nothing else."""
    return re.fullmatch(r"\s*\d[\d,]*\s*", text) is not None


def run() -> None:
    print(f"answer {ANSWER}, {RUNS} runs per row")
    print(f"  {'way':<13} {'effort':<6} correct  number-only  thinking  output  seconds (medians)")
    for way, prompt in WAYS.items():
        for effort in EFFORTS:
            correct = bare = 0
            thinking, output, secs = [], [], []
            sample = ""
            for _ in range(RUNS):
                reply = ask(prompt, effort=effort, max_tokens=4000)
                correct += gives_answer(reply.text)
                bare += number_only(reply.text)
                thinking.append(reply.thinking_tokens or 0)
                output.append(reply.output_tokens)
                secs.append(reply.latency_ms / 1000)
                sample = sample or reply.text
            print(
                f"  {way:<13} {effort:<6} {correct}/{RUNS}      {bare}/{RUNS}"
                f"          {statistics.median(thinking):>6.0f}  {statistics.median(output):>6.0f}"
                f"  {statistics.median(secs):>6.1f}"
            )
            print("      e.g. ..." + sample.replace("\n", " / ")[-120:])


if __name__ == "__main__":
    run()
