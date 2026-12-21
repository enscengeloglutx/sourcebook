"""Day 11: one tool, and one round trip by hand.

uv run python -m warmups.tool_call domain-only
"""

import csv
import json
import sys
from pathlib import Path

import yaml

from llm.client import send
from warmups.signatures import NO_NUMBER  # Ines's signature: it names her company

QUESTION = "Which company does the sender of this email work for? Answer in one sentence."
HERE = Path(__file__).parent
COMPANIES = HERE / "companies.csv"
TRIALS = HERE / "trial_emails.yaml"

DOMAIN_ONLY = """\
Thanks, this works. Send the contract over.

Marcus Lindahl
marcus.lindahl@fjordline.example"""

# Nadia's email from the Day 9 trial set: her domain isn't in the customer list.
FIRST_NAME = next(t["email"] for t in yaml.safe_load(TRIALS.read_text()) if t["id"] == "first-name")

EMAILS = {"domain-only": DOMAIN_ONLY, "names-company": NO_NUMBER, "unknown-domain": FIRST_NAME}

TOOL = {
    "name": "lookup_company",
    "strict": True,  # the input always fits the schema below
    "description": (
        "Looks up the company registered for an email domain in our customer list. "
        "Use it when an email gives an address but never names the sender's company. "
        "Don't use it when the text already names the company."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "domain": {"type": "string", "description": "The part of an email address after the @"},
        },
        "required": ["domain"],
        "additionalProperties": False,
    },
}


def lookup_company(domain: str) -> dict:
    """The company on file for an email domain, or the reason there isn't one."""
    with COMPANIES.open() as f:
        companies = {row["domain"]: row["company"] for row in csv.DictReader(f)}
    if domain not in companies:
        return {"ok": False, "error": f"no company on file for {domain}"}
    return {"ok": True, "company": companies[domain]}


def answer(call) -> dict:
    """Runs the tool the model asked for, and wraps what it returned as a tool_result."""
    result = lookup_company(call.input["domain"])
    return {
        "type": "tool_result",
        "tool_use_id": call.id,  # the id the model gave its request
        "content": json.dumps(result),
        "is_error": not result["ok"],  # a failed lookup is still an answer
    }


def ask(text: str) -> list[dict]:
    """One question about one email. Returns the whole conversation."""
    messages = [{"role": "user", "content": f"{QUESTION}\n\n<email>\n{text}\n</email>"}]
    resp = send(messages, tools=[TOOL])
    messages.append({"role": "assistant", "content": resp.content})  # every block, unchanged
    if resp.stop_reason == "tool_use":  # one round trip by hand: an if, not a loop
        results = [answer(block) for block in resp.content if block.type == "tool_use"]
        messages.append({"role": "user", "content": results})
        resp = send(messages, tools=[TOOL])
        messages.append({"role": "assistant", "content": resp.content})
    return messages


def describe(b: dict) -> str:
    """One content block, as one line."""
    if b["type"] == "text":
        return b["text"].split("\n")[0]
    if b["type"] == "tool_use":
        return f"{b['id']} {b['name']} {json.dumps(b['input'])}"
    if b["type"] == "tool_result":
        return f"{b['tool_use_id']} {b['content']}" + (" is_error" if b["is_error"] else "")
    if b["type"] == "thinking":
        return f"signature of {len(b['signature'])} characters"
    return ""


def show(messages: list[dict]) -> None:
    """Prints a conversation: one line for each content block."""
    for n, message in enumerate(messages, 1):
        content = message["content"]
        blocks = [{"type": "text", "text": content}] if isinstance(content, str) else content
        for block in blocks:
            # The SDK's blocks are Pydantic models; the ones you wrote are dicts.
            b = block if isinstance(block, dict) else block.model_dump()
            print(f"{n} {message['role']:<9} {b['type']:<11} {describe(b)}")


def main() -> None:
    for name in sys.argv[1:] or EMAILS:
        print(f"--- {name}")
        show(ask(EMAILS[name]))


if __name__ == "__main__":
    main()
