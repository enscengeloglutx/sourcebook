"""Day 14: how often is the extractor right? Twenty labeled inputs, one score per field.

uv run python -m warmups.accuracy 2> /dev/null
"""

import json

import yaml

from warmups.extract import PROMPT, ROOT, NoRecord, extract

LABELS = ROOT / "warmups" / "labeled.jsonl"
FIELDS = ["name", "title", "company", "email", "phone"]


def norm(value: str | None) -> str | None:
    """Capitals and spacing aren't mistakes. Anything else is."""
    return None if value is None else " ".join(value.split()).casefold()


def main() -> None:
    cfg = yaml.safe_load(PROMPT.read_text())
    labels = [json.loads(line) for line in LABELS.read_text().splitlines() if line.strip()]
    hits = dict.fromkeys(FIELDS, 0)
    for label in labels:
        try:
            got = extract(cfg, (ROOT / label["input"]).read_text()).model_dump()
        except NoRecord as stop:
            print(f"NO RECORD  {label['input']}  ({stop})")  # five misses: nothing came back
            continue
        for field in FIELDS:
            if norm(got[field]) == norm(label[field]):
                hits[field] += 1
            else:
                print(
                    f"MISS  {label['input']}  {field}: expected {label[field]!r}, got {got[field]!r}"
                )
    print()
    for field in FIELDS:
        print(f"{field:<8}{hits[field]}/{len(labels)}")


if __name__ == "__main__":
    main()
