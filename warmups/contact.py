"""Reads emails and gives back contacts: name, company, email and phone in fixed fields.

uv run python -m warmups.contact -> all emails in samples/emails
uv run python -m warmups.contact samples/emails/5.txt -> only this one
"""

import json
import re
import sys
from pathlib import Path

from pydantic import BaseModel

from llm.client import ask_for
from warmups.reader import wrap

SYSTEM_PROMPT, EMAILS = Path("prompts/contact.md"), Path("samples/emails")
CONTACTS = Path("samples/contacts.json")


class Contact(BaseModel):  # without a docstring: Claude would read it
    name: str | None
    company: str | None
    email: str | None
    phone: str | None


def read_contact(email: str, system_prompt: str) -> Contact:
    return ask_for(Contact, wrap(email), system=system_prompt)


def not_in_email(contact: Contact, email: str) -> list[str]:
    """The form guarantees the fields, not what's in them. Which values has Claude guessed?"""
    text = email.lower()
    without_addresses = re.sub(r"\S+@\S+", "", text)  # an address doesn't name the company
    guessed = []
    for field, value in contact:
        place = text if field == "email" else without_addresses
        if value and value.lower() not in place:
            guessed.append(field)
    return guessed


def show(file: Path, contact: Contact, guessed: list[str]) -> None:
    print(file)
    for field, value in contact:
        mark = "   <- not in the email" if field in guessed else ""
        print(f"  {field:8} {value!r}{mark}")


def main() -> None:
    system_prompt, saved = SYSTEM_PROMPT.read_text(), {}
    one = [Path(name) for name in sys.argv[1:]]
    for file in one or sorted(EMAILS.glob("*.txt")):
        email = file.read_text()
        contact = read_contact(email, system_prompt)
        guessed = not_in_email(contact, email)
        show(file, contact, guessed)
        saved[file.name] = contact.model_dump() | {"not_in_email": guessed}
    if not one:
        CONTACTS.write_text(json.dumps(saved, indent=1) + "\n")
        print(f"All of them are in {CONTACTS}.")


if __name__ == "__main__":
    main()
