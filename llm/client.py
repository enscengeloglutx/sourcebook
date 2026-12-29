"""The one door to Claude. Every answer leaves a line in the log."""

import json
import os
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

import anthropic
from dotenv import load_dotenv

load_dotenv()  # a variable in front of a command beats .env
MODEL = os.getenv("LLM_MODEL", "claude-haiku-5-5")
LOG = Path("logs/calls.jsonl")
client = anthropic.Anthropic(timeout=60, max_retries=2)  # three tries, 60 s each


class NotWhole(Exception):
    """Claude answered, but this isn't a whole answer."""


def ask(question: str, max_tokens: int = 4000, model: str = MODEL, **options) -> str:
    start = time.perf_counter()
    reply = client.messages.create(
        model=model,
        max_tokens=max_tokens,
        messages=[{"role": "user", "content": question}],
        **options,
    )
    log_call(reply, time.perf_counter() - start)
    texts = [block.text for block in reply.content if block.type == "text"]
    answer = "".join(texts)
    if reply.stop_reason != "end_turn" or not answer.strip():
        raise NotWhole(f"Not whole ({reply.stop_reason}): {answer!r}")
    return answer


def ask_for(form, question: str, max_tokens: int = 4000, model: str = MODEL, **options):
    """Like ask(), but Claude fills in a form (a Pydantic class), and you get an object."""
    options |= {"max_tokens": max_tokens, "model": model, "output_config": as_form(form)}
    return form.model_validate_json(ask(question, **options))


def as_form(form) -> dict:
    """The schema of a form, the way Claude's API wants it."""
    schema = anthropic.transform_schema(form)
    return {"format": {"type": "json_schema", "schema": schema}}


def ask_with_tools(
    form, question: str, tools, max_tokens: int = 4000, model: str = MODEL, **options
):
    """Like ask_for(), but Claude may ask your functions first.

    tools is a list of (card, function). You get the object and the calls.
    """
    functions = {card["name"]: function for card, function in tools}
    messages, calls = [{"role": "user", "content": question}], []
    for _ in range(10):  # Claude may ask several times, but not forever
        start = time.perf_counter()
        reply = client.messages.create(
            model=model,
            max_tokens=max_tokens,
            messages=messages,
            tools=[card for card, _ in tools],
            output_config=as_form(form),
            **options,
        )
        log_call(reply, time.perf_counter() - start)
        if reply.stop_reason != "tool_use":
            break
        asked = [block for block in reply.content if block.type == "tool_use"]
        results = [run_tool(functions, call) for call in asked]
        calls += [(c.name, c.input, r["content"]) for c, r in zip(asked, results)]
        messages.append({"role": "assistant", "content": reply.content})
        messages.append({"role": "user", "content": results})
    answer = "".join(block.text for block in reply.content if block.type == "text")
    if reply.stop_reason != "end_turn" or not answer:
        raise NotWhole(f"Not whole ({reply.stop_reason}): {answer!r}")
    return form.model_validate_json(answer), calls


def run_tool(functions: dict, call) -> dict:
    """Claude only asks. The function runs here, and an error is an answer, too."""
    result = {"type": "tool_result", "tool_use_id": call.id}
    try:
        return result | {"content": str(functions[call.name](**call.input))}
    except Exception as problem:
        return result | {"content": f"Error: {problem}", "is_error": True}


def log_call(reply, seconds: float) -> None:
    """The question stays out of it: what people ask can be private."""
    details = reply.usage.output_tokens_details
    line = {
        "ts": datetime.now(UTC).isoformat(timespec="seconds"),
        "model": reply.model,
        "stop_reason": reply.stop_reason,
        "input_tokens": reply.usage.input_tokens,
        "output_tokens": reply.usage.output_tokens,
        "thinking_tokens": details.thinking_tokens if details else 0,
        "latency_s": round(seconds, 2),
    }
    LOG.parent.mkdir(exist_ok=True)
    with LOG.open("a") as file:
        file.write(json.dumps(line) + "\n")


WHERE_TO_LOOK = {
    anthropic.AuthenticationError: "Your key isn't right. Look at ANTHROPIC_API_KEY in .env.",
    anthropic.NotFoundError: "There's no model with this name. Look at LLM_MODEL in .env.",
    anthropic.APIConnectionError: "You're offline, or something blocks the way to Claude.",
    TypeError: "There's no key. Put it into .env, after ANTHROPIC_API_KEY=.",
}


if __name__ == "__main__":
    question, *limit = sys.argv[1:]
    try:
        print(ask(question, *map(int, limit)))
    except (NotWhole, anthropic.AnthropicError, TypeError) as problem:
        sys.exit(WHERE_TO_LOOK.get(type(problem)) or f"{problem}")
