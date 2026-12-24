"""Retrieve: two ways to find the chunks for a question, and one way to fuse their rankings."""

import re


def tokenize(text: str) -> list[str]:
    """Lowercase words and numbers. A hyphenated code such as e-404 stays one token."""
    return re.findall(r"[a-z0-9]+(?:-[a-z0-9]+)*", text.lower())

