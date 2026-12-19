"""Day 10: turns messy signatures into contact records.

uv run python -m warmups.extract
"""

import json
from datetime import UTC, datetime
from pathlib import Path

import yaml
from pydantic import BaseModel, ConfigDict

from llm.client import send, text_of
from warmups.signatures import SIGNATURES

ROOT = Path(__file__).resolve().parents[1]
PROMPT = ROOT / "prompts" / "extract_contact.yaml"
FLAGS = ROOT / "logs" / "flags.jsonl"

# Fewer digits than this can't be a whole number to dial (an extension, a fragment).
# A judgement call, not a fact: it has a name so the next reader can argue with it.
MIN_DIGITS = 7


class Contact(BaseModel):
    """One contact record: the shape every extractor reply must have."""

    model_config = ConfigDict(extra="forbid")  # these five keys and no others

    name: str | None
    title: str | None
    company: str | None
    email: str | None
    phone: str | None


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
    """The reply holds no whole record: the model refused, or it was cut off."""


def extract(cfg: dict, text: str) -> Contact:
    """One email in, one validated record out."""
    message = {"role": "user", "content": f"<email>\n{text}\n</email>"}
    resp = send([message], **settings(cfg))
    if resp.stop_reason in ("refusal", "max_tokens"):
        raise NoRecord(resp.stop_reason)  # there is no whole reply to parse
    return Contact.model_validate_json(text_of(resp))


def check(contact: Contact) -> list[str]:
    """What code can judge about meaning. It flags and never fixes: the record stays as
    the email had it, and each flag says why a person should look."""
    flags = []
    if contact.email is not None:
        domain = contact.email.partition("@")[2]
        if contact.email.count("@") != 1 or "." not in domain:
            flags.append(f"email {contact.email!r}: needs one @ and a dot in the domain")
    if contact.phone is not None:
        digits = sum(ch.isdigit() for ch in contact.phone)
        if digits < MIN_DIGITS:
            flags.append(f"phone {contact.phone!r}: {digits} digits, fewer than {MIN_DIGITS}")
    return flags


def save_flags(name: str, contact: Contact, flags: list[str]) -> None:
    """A flag nobody can find later is no use: keep each one with its record."""
    FLAGS.parent.mkdir(exist_ok=True)
    row = {
        "ts": datetime.now(UTC).isoformat(timespec="seconds"),
        "signature": name,
        "record": contact.model_dump(),
        "flags": flags,
    }
    with FLAGS.open("a") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")


def main() -> None:
    cfg = yaml.safe_load(PROMPT.read_text())
    for name, text in SIGNATURES.items():
        try:
            contact = extract(cfg, text)
        except NoRecord as stop:
            print(f"{name}: no record ({stop})")
            continue
        print(f"{name}: {json.dumps(contact.model_dump(), ensure_ascii=False)}")
        flags = check(contact)
        for flag in flags:
            print(f"  flag: {flag}")
        if flags:
            save_flags(name, contact, flags)


if __name__ == "__main__":
    main()
