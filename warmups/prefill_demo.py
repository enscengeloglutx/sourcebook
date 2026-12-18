"""Day 9: the tutorial's prefill (chapter 5), sent through our own client.

A prefill ends the conversation with an assistant message, so the model would continue
from those first characters. Current models refuse it: this shows the 400 on purpose.
Run from the repo root: uv run python -m warmups.prefill_demo
"""

import anthropic

from llm.client import chat

messages = [
    {"role": "user", "content": "Give me a JSON object with one field, city, set to Paris."},
    {"role": "assistant", "content": "{"},  # the prefill: the reply would start here
]

try:
    reply = chat(messages)
    print("accepted:", reply.text)
except anthropic.BadRequestError as e:
    print(f"{e.status_code} Bad Request")
    print(e.message)
    print()
    print("Fix: drop the prefill and state the format in words, as extract_contact v2 does.")
