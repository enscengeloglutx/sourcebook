"""Day 6 warm-up: one model call, read what comes back. Day 8: the prompt is a system prompt.

Run from the repo root: uv run python -m warmups.hello_llm
"""

import sys

import anthropic

from llm.client import MODEL, EmptyAnswerError, TruncatedError, ask

# Day 8: role, rules and output format live in the system prompt; the user turn is the question.
# The format is stated once, here, so nothing in the question can contradict it (Day 7 lesson).
SYSTEM_PROMPT = """\
You are a patient teacher who explains AI concepts to software developers who are new to
large language models.

Rules:
- Answer only the question asked: no greeting, no preamble, no closing offer.
- Use plain words. If you use a technical term, explain it in the same sentence.
- Do not use markdown: no headings, bold text or lists.

Output format: exactly two sentences. Sentence 1 says what the concept is. Sentence 2 gives one
concrete consequence for a developer who calls an LLM API."""

# Day 6/7 prompt, kept so warmups.prompt_compare can run old against new.
OLD_PROMPT = "In two sentences, what is {concept}?"

q = "What is a context window?"


def show(reply):
    print(
        f"[{reply.stop_reason}] in={reply.input_tokens} out={reply.output_tokens} "
        f"{reply.latency_ms}ms {reply.blocks}\n{reply.text}\n"
    )


def reason(e: anthropic.APIStatusError) -> str:
    """The API's own one-line explanation, not the raw JSON body."""
    body = e.body if isinstance(e.body, dict) else {}
    return body.get("error", {}).get("message") or e.message


def main():
    s = {"system": SYSTEM_PROMPT}
    show(ask(q, **s))

    try:
        ask(q, max_tokens=40, **s)  # option C: strict by default
    except TruncatedError as e:
        print(f"Refused a cut-off answer: {e}\n")
    except EmptyAnswerError as e:  # thinking can use all 40 tokens before any text
        print(f"Refused an empty answer: {e}\n")

    try:
        show(ask(q, max_tokens=40, allow_truncated=True, **s))  # opt in to see it anyway
    except EmptyAnswerError as e:
        print(f"Refused an empty answer: {e}\n")
    show(ask(q, output_config={"effort": "low"}, **s))  # effort, where supported

    try:  # a setting this model may not accept: only this call fails
        show(ask(q, extra_body={"temperature": 0.2}, **s))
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
