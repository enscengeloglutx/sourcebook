"""Day 10: turns messy signatures into contact records.

uv run python -m warmups.extract
"""

import json

from pydantic import BaseModel, ConfigDict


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


if __name__ == "__main__":
    # Temporary: let the class describe itself, so we can read the schema it sends.
    print(json.dumps(Contact.model_json_schema(), indent=2))
