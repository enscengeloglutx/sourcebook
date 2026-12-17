"""Day 9: run the contact-extractor prompt on the trial set and count what works.

Run from the repo root: uv run python -m warmups.extract_runner
"""

import json
import time
from pathlib import Path

import yaml

from llm import client
from llm.client import EmptyAnswerError, TruncatedError, ask

ROOT = Path(__file__).resolve().parents[1]
PROMPT = ROOT / "prompts" / "extract_contact.yaml"
TRIALS = ROOT / "warmups" / "trial_emails.yaml"
RUNS = 5


def load(path: Path):
    return yaml.safe_load(path.read_text())


def parse(reply: str) -> dict | None:
    """The record, only if the whole reply is one JSON object. A fence or a stray
    sentence means a program couldn't read it, so: None."""
    try:
        value = json.loads(reply)
    except json.JSONDecodeError:
        return None
    return value if isinstance(value, dict) else None


def wrap(email: str) -> str:
    """Mark where the supplied email starts and ends, so it can't blend into instructions."""
    return f"<email>\n{email.strip()}\n</email>"


def matches(record: dict | None, expected: dict) -> bool:
    """Equal field for field: same five keys, same values. null and "" are different."""
    return record == expected


def run() -> None:
    cfg = load(PROMPT)
    if cfg["model"] != client.MODEL:  # the file is the record, so it must be what runs
        raise SystemExit(f"prompt says {cfg['model']}, client uses {client.MODEL}")
    totals = {"out": 0, "thinking": 0, "calls": 0}
    start = time.perf_counter()
    print(f"extract_contact v{cfg['version']}  effort={cfg['effort']}  runs={RUNS}")
    for trial in load(TRIALS):
        parsed = matched = 0
        sample = None  # one failing reply, so you can see why
        for _ in range(RUNS):
            try:
                reply = ask(
                    wrap(trial["email"]),
                    system=cfg["system"],
                    effort=cfg["effort"],
                    max_tokens=cfg["max_tokens"],
                )
            except (TruncatedError, EmptyAnswerError) as e:
                sample = sample or f"[{type(e).__name__}] {e}"
                continue
            totals["out"] += reply.output_tokens
            totals["thinking"] += reply.thinking_tokens or 0
            totals["calls"] += 1
            record = parse(reply.text)
            parsed += record is not None
            if matches(record, trial["expected"]):
                matched += 1
            elif sample is None:
                sample = reply.text
        print(f"  {trial['id']:<13} parses {parsed}/{RUNS}  matches {matched}/{RUNS}")
        if sample:
            print("      e.g. " + sample.replace("\n", " ⏎ ")[:300])
    secs = time.perf_counter() - start
    print(
        f"  calls {totals['calls']}  output tokens {totals['out']}"
        f"  (thinking {totals['thinking']})  {secs:.0f}s"
    )


if __name__ == "__main__":
    run()
