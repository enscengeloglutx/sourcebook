"""Reads every email in samples/emails, whatever happens. The next run only reads what's still missing.

uv run python -m warmups.inbox
"""

import json
import sys
from pathlib import Path

from warmups.lookup import EMAILS, SYSTEM_PROMPT, read_contact

DONE = Path("samples/inbox.json")
STOP = {401, 402, 403, 404}  # the next email would fail, too


def main() -> None:
    system_prompt = SYSTEM_PROMPT.read_text()
    done = json.loads(DONE.read_text()) if DONE.exists() else {}
    names = sorted(file.name for file in EMAILS.glob("*.txt"))
    missing = []
    for name in names:
        if name in done:
            continue
        try:
            contact, _ = read_contact(name, system_prompt)
        except Exception as problem:
            print(f"{name}  {type(problem).__name__}: {problem}"[:110])
            if getattr(problem, "status_code", None) in STOP:
                sys.exit("Every other email would fail, too, so I stop here.")
            missing.append(name)
            continue
        done[name] = contact.model_dump()
        DONE.write_text(json.dumps(done, indent=1) + "\n")  # after every email
        print(f"{name}  {contact.name}, {contact.company}")
    print(f"{len(done)} of {len(names)} emails are in {DONE}.")
    if missing:
        sys.exit(f"Missing: {', '.join(missing)}. Run it again later.")


if __name__ == "__main__":
    main()
