"""Day 13: what the extractor promises, checked against the real model. Every test here makes model calls.

uv run python -m pytest
"""

import os

import pytest
import yaml
from dotenv import load_dotenv

from warmups.extract import PROMPT, Contact, extract
from warmups.signatures import NO_NUMBER, SIGNATURES

load_dotenv()
# GitHub has no key: these are skipped there, not failed.
pytestmark = pytest.mark.skipif(not os.getenv("ANTHROPIC_API_KEY"), reason="calls the model")

CFG = yaml.safe_load(PROMPT.read_text())  # the prompt file the command loads


def test_a_missing_phone_is_none():
    contact = extract(CFG, NO_NUMBER)  # Ines's signature gives no phone number
    assert contact.phone is None  # null, never a number the model made up


@pytest.mark.parametrize("name", SIGNATURES)  # one test per signature
def test_every_output_validates(name):
    contact = extract(CFG, SIGNATURES[name])  # raises when the reply doesn't fit Contact
    assert isinstance(contact, Contact)
