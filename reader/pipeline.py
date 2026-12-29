"""One email, step by step: ask Claude, then check. Out comes a row for the table."""

import json
from hashlib import sha1
from pathlib import Path

from warmups.compare import PRICES
from warmups.contact import Contact, not_in_email
from warmups.lookup import EMAILS, read_contact

COLUMNS = ["file", "name", "company", "email", "phone", "please check", "prompt", "cents"]
LOG = Path("logs/calls.jsonl")


def read_one(name: str, system_prompt: str) -> dict:
    """An email goes in, a row comes out."""
    before = len(calls_so_far())
    contact, calls = read_contact(name, system_prompt)
    email = (EMAILS / name).read_text()
    return {
        "file": name,
        **contact.model_dump(),
        "please check": " ".join(please_check(contact, email, calls)),
        "prompt": version_of(system_prompt),
        "cents": cents(calls_so_far()[before:]),
    }


def please_check(contact: Contact, email: str, calls: list) -> list[str]:
    """Every value needs a source: the email, or my own customer list."""
    from_my_list = [result for tool, _, result in calls if tool == "lookup_company"]
    return not_in_email(contact, "\n".join([email, *from_my_list]))


def version_of(prompt: str) -> str:
    """The ID that Git gives this text. "git show" and the ID print the prompt of a row."""
    text = prompt.encode()
    return sha1(b"blob %d\0" % len(text) + text).hexdigest()[:8]


def calls_so_far() -> list[dict]:
    """My client writes one line into the log for every call to Claude."""
    return [json.loads(line) for line in LOG.read_text().splitlines()] if LOG.exists() else []


def cents(calls: list[dict]) -> float:
    dollars = 0
    for call in calls:
        cost_in, cost_out = PRICES[call["model"]]  # for a million tokens
        dollars += (call["input_tokens"] * cost_in + call["output_tokens"] * cost_out) / 1_000_000
    return round(dollars * 100, 3)
