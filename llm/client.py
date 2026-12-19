"""The one way this project calls a model. Every call is logged to logs/calls.jsonl."""

import json
import os
import time
from dataclasses import dataclass, field
from datetime import UTC, datetime
from functools import cache
from pathlib import Path

import anthropic
from dotenv import load_dotenv

load_dotenv()

MODEL = os.getenv("LLM_MODEL", "claude-haiku-5-5")
# Tied to the repo root, not the current folder, so the log always lands in one place.
LOG_PATH = Path(__file__).resolve().parents[1] / "logs" / "calls.jsonl"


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
    return anthropic.Anthropic()


def ask(prompt: str, **kw) -> Reply:
    """Ask the model once. Raises TruncatedError on a cut-off reply unless allow_truncated."""
    return _call([{"role": "user", "content": prompt}], **kw)


def chat(messages: list[dict], **kw) -> Reply:
    """Send a whole conversation: the API keeps no state, so every turn is re-sent."""
    return _call(messages, **kw)


def _call(
    messages: list[dict],
    max_tokens: int = 400,
    allow_truncated: bool = False,
    effort: str | None = None,
    **options,
) -> Reply:
    # effort: low | medium | high | xhigh | max; None = the model's default (medium on Haiku 5.5)
    if effort:  # merge, so a format sent in output_config is kept beside the effort
        options["output_config"] = {**options.get("output_config", {}), "effort": effort}
    start = time.perf_counter()
    resp = _client().messages.create(
        model=MODEL,
        max_tokens=max_tokens,
        messages=messages,
        **options,
    )
    latency_ms = round((time.perf_counter() - start) * 1000)
    settings = {"max_tokens": max_tokens, **options}  # so each log row says which run it was
    _log(resp, latency_ms, settings)  # before the checks: a rejected reply still cost tokens

    # Read blocks by type, never resp.content[0]: a thinking block can come first.
    text = "".join(b.text for b in resp.content if b.type == "text")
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


def _log(resp, latency_ms: int, settings: dict) -> None:
    LOG_PATH.parent.mkdir(exist_ok=True)
    row = {
        "ts": datetime.now(UTC).isoformat(),
        "model": resp.model,  # what actually ran, not what was requested
        "settings": settings,
        "stop_reason": resp.stop_reason,
        "input_tokens": resp.usage.input_tokens,
        "output_tokens": resp.usage.output_tokens,
        "thinking_tokens": _thinking_tokens(resp),
        "latency_ms": latency_ms,
        "blocks": [b.type for b in resp.content],  # thinking tokens are billed but not shown
    }
    with LOG_PATH.open("a") as f:  # append: never rewrite earlier rows
        f.write(json.dumps(row) + "\n")
