"""Day 6 warm-up: one model call, read what comes back.

Run from the repo root: uv run python -m warmups.hello_llm
"""

from llm.client import TruncatedError, ask

q = "In two sentences, what is a context window?"


def show(reply):
    print(
        f"[{reply.stop_reason}] in={reply.input_tokens} out={reply.output_tokens} "
        f"{reply.latency_ms}ms\n{reply.text}\n"
    )


show(ask(q))

try:
    ask(q, max_tokens=40)  # option C: strict by default
except TruncatedError as e:
    print(f"Refused a cut-off answer: {e}\n")

show(ask(q, max_tokens=40, allow_truncated=True))  # opt in to see it anyway
show(ask(q, output_config={"effort": "low"}))  # effort, where supported
