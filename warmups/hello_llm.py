"""Day 6 warm-up: one model call, read what comes back.

Run from the repo root: uv run python -m warmups.hello_llm
"""

import sys

import anthropic

from llm.client import MODEL, TruncatedError, ask

q = "In two sentences, what is a context window?"


def show(reply):
    print(
        f"[{reply.stop_reason}] in={reply.input_tokens} out={reply.output_tokens} "
        f"{reply.latency_ms}ms\n{reply.text}\n"
    )


def reason(e: anthropic.APIStatusError) -> str:
    """The API's own one-line explanation, not the raw JSON body."""
    body = e.body if isinstance(e.body, dict) else {}
    return body.get("error", {}).get("message") or e.message


def main():
    show(ask(q))

    try:
        ask(q, max_tokens=40)  # option C: strict by default
    except TruncatedError as e:
        print(f"Refused a cut-off answer: {e}\n")

    show(ask(q, max_tokens=40, allow_truncated=True))  # opt in to see it anyway
    show(ask(q, output_config={"effort": "low"}))  # effort, where supported

    try:  # a setting this model may not accept: only this call fails
        show(ask(q, extra_body={"temperature": 0.2}))
    except anthropic.BadRequestError as e:
        print(f"Bad request (400): {reason(e)}")


if __name__ == "__main__":
    # Only these three, by name: anything else should crash with a full trace.
    # No retries: a 400, 401 or 404 will fail the same way again.
    try:
        main()
    except anthropic.NotFoundError as e:
        sys.exit(f"Model not found (404): '{MODEL}'. Check LLM_MODEL. {reason(e)}")
    except anthropic.AuthenticationError:
        sys.exit("Authentication failed (401): check ANTHROPIC_API_KEY in .env")
    except anthropic.BadRequestError as e:  # a 400 on any other call
        sys.exit(f"Bad request (400): {reason(e)}")
