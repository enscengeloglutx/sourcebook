"""Day 10: turns messy signatures into contact records.

uv run python -m warmups.extract
"""

import json
from pathlib import Path

import yaml
from pydantic import BaseModel, ConfigDict

from llm.client import send, text_of
from warmups.signatures import SIGNATURES

PROMPT = Path(__file__).resolve().parents[1] / "prompts" / "extract_contact.yaml"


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


def main() -> None:
    cfg = yaml.safe_load(PROMPT.read_text())
    for name, text in SIGNATURES.items():
        try:
            contact = extract(cfg, text)
        except NoRecord as stop:
            print(f"{name}: no record ({stop})")
            continue
        print(f"{name}: {json.dumps(contact.model_dump(), ensure_ascii=False)}")


if __name__ == "__main__":
    main()
