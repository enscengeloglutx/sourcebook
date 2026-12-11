"""Day 7: change one setting at a time on the same prompt. Run twice to see the spread.

Run from the repo root: uv run python -m warmups.experiments
"""

import anthropic

from llm.client import ask, chat
from warmups.hello_llm import reason

PROMPT = "In two sentences, what is a context window?"

RUNS = [
    ("baseline", {}),
    ("baseline", {}),
    ("max_tokens=40", {"max_tokens": 40}),
    ("max_tokens=2000", {"max_tokens": 2000}),
    ("system prompt", {"system": "Answer in one short sentence."}),
    ("effort low", {"output_config": {"effort": "low"}}),
    ("effort high", {"output_config": {"effort": "high"}}),
    ("temperature=0.2", {"extra_body": {"temperature": 0.2}}),
]

for repeat in (1, 2):  # the whole set twice
    print(f"--- repeat {repeat}")
    for label, settings in RUNS:
        try:  # inside the loop: one rejected request doesn't stop the rest
            r = ask(PROMPT, allow_truncated=True, **settings)
            print(
                f"{label:16} [{r.stop_reason}] in={r.input_tokens} "
                f"out={r.output_tokens} {r.latency_ms}ms"
            )
        except anthropic.BadRequestError as e:
            print(f"{label:16} 400: {reason(e)}")

# Three-turn conversation: watch input tokens grow
print("--- conversation")
messages = []
for turn in ["What is a context window?", "Why does it have a limit?", "How do I work around it?"]:
    messages.append({"role": "user", "content": turn})
    r = chat(messages, allow_truncated=True)
    messages.append({"role": "assistant", "content": r.text})  # the reply becomes history
    print(f"turn {len(messages) // 2}: [{r.stop_reason}] in={r.input_tokens} out={r.output_tokens}")
