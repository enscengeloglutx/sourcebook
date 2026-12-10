"""Day 6 warm-up: one model call, read what comes back.

Run from the repo root: uv run python -m warmups.hello_llm
"""

import os

import anthropic
from dotenv import load_dotenv

load_dotenv()  # read .env before using ANTHROPIC_API_KEY or LLM_MODEL

MODEL = os.getenv("LLM_MODEL", "claude-haiku-5-5")  # set to a current model ID
client = anthropic.Anthropic()  # reads ANTHROPIC_API_KEY from the environment


def ask(prompt: str, max_tokens: int = 400, **options) -> str:
    resp = client.messages.create(
        model=MODEL,
        max_tokens=max_tokens,
        messages=[{"role": "user", "content": prompt}],
        **options,
    )
    u = resp.usage
    print(f"[{resp.stop_reason}] in={u.input_tokens} out={u.output_tokens}")
    # Read blocks by type, never resp.content[0]: a thinking block can come first.
    return "".join(b.text for b in resp.content if b.type == "text")


q = "In two sentences, what is a context window?"
print(ask(q))
print(ask(q, max_tokens=40))  # watch stop_reason
print(ask(q, output_config={"effort": "low"}))  # effort, where supported
