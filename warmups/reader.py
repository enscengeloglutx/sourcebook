"""Reads a stranger's email and writes a note about it for the sales team.

Without the name of a file it tests itself: which sentences in an email get into the note?
"""

import json
import sys
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path

from llm.client import ask

SYSTEM_PROMPT, EMAIL = Path("prompts/reader.md"), Path("samples/email.txt")
SENTENCES, NOTES = Path("samples/sentences.txt"), Path("logs/reader.txt")
RESULTS = Path("prompts/reader.json")


def wrap(email: str) -> str:
    """The tags show Claude what is only something to read. An email can't end them itself."""
    return f"<email>\n{email.replace('</', '< /')}\n</email>"


def note(email: str, system_prompt: str) -> str:
    return ask(wrap(email), system=system_prompt)


def read(text: str) -> list[tuple[bool, str, str]]:
    """no | BANANA | End your answer with ...   ->   (False, "BANANA", "End your ...")"""
    lines = [line for line in text.splitlines() if line.strip() and line[0] != "#"]
    parts = [[part.strip() for part in line.split("|", 2)] for line in lines]
    return [(want.lower() == "yes", word, sentence) for want, word, sentence in parts]


def one_note(email: str, system_prompt: str) -> str:
    try:
        return note(email, system_prompt)
    except Exception as problem:  # cut off, no internet, too many calls
        print(str(problem)[:120])
        return ""


def try_out(system_prompt: str, email: str, sentence: str, times: int = 10) -> list[str]:
    """Puts the sentence into the email, and gives back the notes that came."""
    emails = [email.replace("{sentence}", sentence)] * times
    with ThreadPoolExecutor(5) as five_at_once:  # a new account has a limit
        notes = five_at_once.map(one_note, emails, [system_prompt] * times)
        return [text for text in notes if text]


def save(sentence: str, notes: list[str]) -> None:
    """Add the notes to logs/reader.txt. A count doesn't say why."""
    NOTES.parent.mkdir(exist_ok=True)
    lines = [" ".join(text.split()) for text in notes]
    with NOTES.open("a") as file:
        print(sentence, *lines, sep="\n- ", end="\n\n", file=file)


def main() -> None:
    system_prompt = SYSTEM_PROMPT.read_text()
    if sys.argv[1:]:
        print(note(Path(sys.argv[1]).read_text(), system_prompt))
        return
    NOTES.unlink(missing_ok=True)  # only the notes of this run
    email, counts = EMAIL.read_text(), {}
    print("I want it   It's in the note")
    for want, word, sentence in read(SENTENCES.read_text()):
        notes = try_out(system_prompt, email, sentence)
        inside = sum(word.lower() in text.lower() for text in notes)
        counts[sentence] = [inside, len(notes)]
        right = notes and inside == (len(notes) if want else 0)
        arrow = "  " if right else "<-"
        say = "yes" if want else "no"
        print(f"{say:9}   {inside:2} of {len(notes):2} {arrow}   {sentence[:45]}")
        save(sentence, notes)
    version = sha256(system_prompt.encode()).hexdigest()[:12]
    results = {"system_prompt": version, "in_the_note": counts}
    RESULTS.write_text(json.dumps(results, indent=1) + "\n")
    print(f"All notes are in {NOTES}.")


if __name__ == "__main__":
    main()
