import re


def estimate(text: str) -> int:
    """How many tokens Claude would count, without asking it."""
    if not text:
        return 0
    small = len(re.findall(r"[a-z]", text))
    other = len(re.findall(r"[^\sa-z]", text))
    return max(1, round(small / 2.5 + other * 0.8))
