"""One email in, one contact record out (Day 10's extractor, a command since Day 13).

uv run python -m warmups.extract samples/domain-only.txt
uv run python -m warmups.extract < samples/domain-only.txt
"""

import json
import sys
from datetime import UTC, datetime
from pathlib import Path

import yaml
from pydantic import BaseModel, ConfigDict, field_validator

from llm.client import send, text_of
from warmups.tool_call import TOOL, answer

ROOT = Path(__file__).resolve().parents[1]
PROMPT = ROOT / "prompts" / "extract_contact.yaml"
FLAGS = ROOT / "logs" / "flags.jsonl"

# Fewer digits than this can't be a whole number to dial (an extension, a fragment).
# A judgement call, not a fact: it has a name so the next reader can argue with it.
MIN_DIGITS = 7
MAX_ROUNDS = 3  # the model decides when it is done; this decides when we are


class Contact(BaseModel):
    """One contact record: the shape every extractor reply must have."""

    model_config = ConfigDict(extra="forbid")  # these five keys and no others

    name: str | None
    title: str | None
    company: str | None
    email: str | None
    phone: str | None

    @field_validator("phone")
    @classmethod
    def dialable(cls, phone: str | None) -> str | None:
        """Decided on Day 14, by a label: an extension on its own is not a phone number."""
        if phone is not None and sum(ch.isdigit() for ch in phone) < MIN_DIGITS:
            return None
        return phone


def settings(cfg: dict) -> dict:
    """What every call sends: the prompt file's settings, and the shape the reply must have."""
    shape = {"type": "json_schema", "schema": Contact.model_json_schema()}
    return {
        "system": cfg["system"],
        "effort": cfg["effort"],
        "max_tokens": cfg["max_tokens"],
        "output_config": {"format": shape},
    }


class NoRecord(Exception):
    """No record: the model refused, was cut off, or never stopped asking for a tool."""


def extract(cfg: dict, text: str) -> Contact:
    """One email in, one validated record out. The model may look the company up on the way."""
    messages = [{"role": "user", "content": cfg["user"].format(email=text)}]
    tool = {**TOOL, "description": cfg["tool_description"]}  # the description is a prompt
    for _ in range(MAX_ROUNDS):
        resp = send(messages, tools=[tool], **settings(cfg))
        if resp.stop_reason in ("refusal", "max_tokens"):
            raise NoRecord(resp.stop_reason)  # there is no whole reply to parse
        if resp.stop_reason != "tool_use":
            return Contact.model_validate_json(text_of(resp))
        messages.append({"role": "assistant", "content": resp.content})  # every block, unchanged
        results = [answer(block) for block in resp.content if block.type == "tool_use"]
        messages.append({"role": "user", "content": results})
    raise NoRecord(f"still asking for a tool in round {MAX_ROUNDS}")


def check(contact: Contact) -> list[str]:
    """What code can judge about meaning. It flags and never fixes: the record stays as
    the email had it, and each flag says why a person should look."""
    flags = []
    if contact.email is not None:
        domain = contact.email.partition("@")[2]
        if contact.email.count("@") != 1 or "." not in domain:
            flags.append(f"email {contact.email!r}: needs one @ and a dot in the domain")
    return flags


def save_flags(name: str, contact: Contact, flags: list[str]) -> None:
    """A flag nobody can find later is no use: keep each one with its record."""
    FLAGS.parent.mkdir(exist_ok=True)
    row = {
        "ts": datetime.now(UTC).isoformat(timespec="seconds"),
        "input": name,  # the file name, or "stdin"
        "record": contact.model_dump(),
        "flags": flags,
    }
    with FLAGS.open("a") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")


def read_input(argv: list[str]) -> str:
    """The email to read: the file named on the command line, or whatever arrives on stdin."""
    if len(argv) > 1:
        return Path(argv[1]).read_text()
    return sys.stdin.read()


def main() -> None:
    cfg = yaml.safe_load(PROMPT.read_text())
    try:
        contact = extract(cfg, read_input(sys.argv))
    except NoRecord as stop:
        sys.exit(f"no record ({stop})")  # the reason goes to stderr, and the exit status is 1
    print(json.dumps(contact.model_dump(), ensure_ascii=False))
    flags = check(contact)
    for flag in flags:
        print(f"flag: {flag}", file=sys.stderr)
    if flags:
        save_flags(" ".join(sys.argv[1:]) or "stdin", contact, flags)


if __name__ == "__main__":
    main()
