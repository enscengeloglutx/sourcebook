"""Talk with Claude about one page of the docs, until you send an empty line.

uv run python -m warmups.chat samples/node-status.md
"""

import json
import sys
from pathlib import Path

import anthropic
from dotenv import load_dotenv

from llm.tokens import estimate

load_dotenv()
SETTINGS = {"model": "claude-haiku-5-5", "max_tokens": 4000}
RULES = "Answer only from the page, in one short sentence."
MOST = 50_000  # tokens in one request, so a long page can't get expensive
DIARY = Path("logs/chat.jsonl")  # Git ignores logs/ since Day 6
client = anthropic.Anthropic(timeout=60)


def write_down(**facts) -> None:
    """One line for every answer: why it stopped, the tokens, the settings."""
    DIARY.parent.mkdir(exist_ok=True)
    with DIARY.open("a") as file:
        file.write(json.dumps(facts) + "\n")


def answer(talk: list[dict], question: str) -> str:
    """The whole talk goes out every time, or Claude can't look back at it."""
    messages = [*talk, {"role": "user", "content": question}]
    if estimate(RULES + str(messages)) > MOST:
        return "This is too long for one request."
    reply = client.messages.create(messages=messages, system=RULES, **SETTINGS)
    texts = [block.text for block in reply.content if block.type == "text"]
    said, stopped = "".join(texts).strip(), reply.stop_reason
    tokens = {"in": reply.usage.input_tokens, "out": reply.usage.output_tokens}
    write_down(stopped=stopped, tokens=tokens, **SETTINGS)
    if stopped != "end_turn" or not said:
        return f"[not whole: {stopped}] {said}"
    talk += [messages[-1], {"role": "assistant", "content": said}]
    return said


def main(path: str) -> None:
    page = f"<page>\n{Path(path).read_text()}\n</page>"
    talk = [{"role": "user", "content": page}]  # once, at the beginning
    while question := input("\nYou: ").strip():
        try:
            print("Claude:", answer(talk, question))
        except anthropic.AnthropicError as problem:
            print(problem)


if __name__ == "__main__":
    main(sys.argv[1])
