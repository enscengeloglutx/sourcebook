"""The one way this project calls a model. Every call is logged to logs/calls.jsonl."""

import json
import os
import random
import sys
import time
from dataclasses import dataclass, field
from datetime import UTC, datetime
from decimal import Decimal
from functools import cache
from pathlib import Path

import anthropic
from dotenv import load_dotenv

load_dotenv()

MODEL = os.getenv("LLM_MODEL", "claude-haiku-5-5")
# Tied to the repo root, not the current folder, so the log always lands in one place.
LOG_PATH = Path(__file__).resolve().parents[1] / "logs" / "calls.jsonl"
# US dollars per million tokens, copied from the pricing page on 2026-12-21.
# Check the page when you change the model. These hold for prompts up to PRICE_MAX_INPUT tokens.
PRICE = {"claude-haiku-5-5": {"input": Decimal("0.10"), "output": Decimal("0.50")}}
PRICE_MAX_INPUT = 100_000
ATTEMPTS = 4
ATTEMPT_TIMEOUT_S = 20.0  # one try
TOTAL_BUDGET_S = 45.0  # the whole call: every try and every wait
MIN_ATTEMPT_S = 5.0  # less than this left: not worth another try


class TruncatedError(Exception):
    """The reply hit max_tokens, so the text is cut off."""


class EmptyAnswerError(Exception):
    """The reply had no text at all, e.g. a refusal."""


@dataclass
class Reply:
    text: str
    stop_reason: str
    input_tokens: int
    output_tokens: int
    latency_ms: int
    blocks: list[str] = field(default_factory=list)  # e.g. ["thinking", "text"]
    thinking_tokens: int | None = None  # part of output_tokens; None = not reported


@cache
def _client() -> anthropic.Anthropic:
    # Created on first use, not on import, so importing llm needs no key.
    return anthropic.Anthropic(max_retries=0)  # the loop in create() is the only retry


def retryable(exc: Exception) -> bool:
    """Is this failure worth a second try? Decided by status code, unless the server says no."""
    response = getattr(exc, "response", None)
    if response is not None and response.headers.get("x-should-retry") == "false":
        return False  # e.g. a 429 for one request bigger than the per-minute limit
    if isinstance(exc, anthropic.APIStatusError):  # the server answered, with an error
        return exc.status_code in {408, 409, 429} or exc.status_code >= 500
    return isinstance(exc, anthropic.APIConnectionError)  # no answer at all, timeouts included


def wait_before_retry(exc: Exception, attempt: int) -> float:
    """The server's own number when it sends one. Otherwise about 1, 2, 4 seconds, with jitter."""
    response = getattr(exc, "response", None)  # a timeout has no response
    told = response.headers.get("retry-after") if response is not None else None
    if told:
        try:
            return float(told)
        except ValueError:
            pass  # a date instead of a number: use our own wait
    return 2 ** (attempt - 1) + random.uniform(0, 0.5)


def create(**request):
    """One call, tried up to ATTEMPTS times, inside one time budget."""
    start = time.monotonic()
    deadline = start + TOTAL_BUDGET_S
    for attempt in range(1, ATTEMPTS + 1):
        timeout = min(ATTEMPT_TIMEOUT_S, deadline - time.monotonic())  # shrinks to fit what's left
        try:
            return _client().with_options(timeout=timeout).messages.create(**request)
        except anthropic.APIError as exc:
            if not retryable(exc) or attempt == ATTEMPTS:
                raise
            wait = wait_before_retry(exc, attempt)
            spent = time.monotonic() - start
            print(
                f"{spent:5.1f} s  attempt {attempt} failed: {type(exc).__name__}", file=sys.stderr
            )
            if deadline - time.monotonic() - wait < MIN_ATTEMPT_S:
                print(f"{spent:5.1f} s  no time for another try: giving up", file=sys.stderr)
                raise
            print(f"{spent:5.1f} s  waiting {wait:.1f} s", file=sys.stderr)
            time.sleep(wait)


def ask(prompt: str, **kw) -> Reply:
    """Ask the model once. Raises TruncatedError on a cut-off reply unless allow_truncated."""
    return _call([{"role": "user", "content": prompt}], **kw)


def chat(messages: list[dict], **kw) -> Reply:
    """Send a whole conversation: the API keeps no state, so every turn is re-sent."""
    return _call(messages, **kw)


def send(messages: list[dict], max_tokens: int = 400, effort: str | None = None, **options):
    """Sends a whole conversation and returns the whole response, stop reason included.
    No checks here: the caller reads stop_reason and decides what a cut-off reply means."""
    # effort: low | medium | high | xhigh | max; None = the model's default (medium on Haiku 5.5)
    if effort:  # merge, so a format sent in output_config is kept beside the effort
        options["output_config"] = {**options.get("output_config", {}), "effort": effort}
    start = time.perf_counter()
    resp = create(
        model=MODEL,
        max_tokens=max_tokens,
        messages=messages,
        **options,
    )
    latency_ms = round((time.perf_counter() - start) * 1000)
    settings = {"max_tokens": max_tokens, **options}  # so each log row says which run it was
    _log(resp, latency_ms, settings)  # every call is logged, whatever happens next
    u = resp.usage
    print(f"[{resp.stop_reason}] in={u.input_tokens} out={u.output_tokens}", file=sys.stderr)
    return resp


def text_of(resp) -> str:
    """The reply's text. Read blocks by type, never resp.content[0]: thinking can come first."""
    return "".join(b.text for b in resp.content if b.type == "text")


def _call(
    messages: list[dict], max_tokens: int = 400, allow_truncated: bool = False, **options
) -> Reply:
    """send(), plus Week 1's checks, returned as a Reply."""
    start = time.perf_counter()
    resp = send(messages, max_tokens, **options)
    latency_ms = round((time.perf_counter() - start) * 1000)
    text = text_of(resp)
    if not text.strip():
        raise EmptyAnswerError(f"no text in reply (stop_reason={resp.stop_reason})")
    if resp.stop_reason == "max_tokens" and not allow_truncated:
        raise TruncatedError(f"reply cut off at max_tokens={max_tokens}")
    return Reply(
        text,
        resp.stop_reason,
        resp.usage.input_tokens,
        resp.usage.output_tokens,
        latency_ms,
        [b.type for b in resp.content],
        _thinking_tokens(resp),
    )


def _thinking_tokens(resp) -> int | None:
    """Tokens spent reasoning before the reply: billed, never shown."""
    details = resp.usage.output_tokens_details
    return details.thinking_tokens if details else None


def cost_usd(model: str, input_tokens: int, output_tokens: int) -> Decimal | None:
    """Tokens times price per million. None when the price isn't known here: unknown, not free."""
    price = PRICE.get(model)
    if price is None or input_tokens > PRICE_MAX_INPUT:
        return None
    return (input_tokens * price["input"] + output_tokens * price["output"]) / 1_000_000


def _log(resp, latency_ms: int, settings: dict) -> None:
    LOG_PATH.parent.mkdir(exist_ok=True)
    cost = cost_usd(resp.model, resp.usage.input_tokens, resp.usage.output_tokens)
    row = {
        "ts": datetime.now(UTC).isoformat(),
        "model": resp.model,  # what actually ran, not what was requested
        "settings": settings,
        "stop_reason": resp.stop_reason,
        "input_tokens": resp.usage.input_tokens,
        "output_tokens": resp.usage.output_tokens,
        "thinking_tokens": _thinking_tokens(resp),
        "latency_ms": latency_ms,
        "cost_usd": None if cost is None else str(cost),  # a string keeps every digit
        "blocks": [b.type for b in resp.content],  # thinking tokens are billed but not shown
        "tools_called": [b.name for b in resp.content if b.type == "tool_use"],  # empty: no tool
    }
    with LOG_PATH.open("a") as f:  # append: never rewrite earlier rows
        f.write(json.dumps(row) + "\n")
