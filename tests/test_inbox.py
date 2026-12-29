"""Does my program get through a bad night? Nothing here calls Claude.

The tests run in an empty folder, so every path in inbox.py is relative: Path("samples/inbox.json").
"""

import json
import sys
from pathlib import Path
from types import SimpleNamespace

import anthropic
import pytest

from llm.client import client
from warmups import inbox, lookup
from warmups.contact import Contact

THREE = ("1.txt", "2.txt", "3.txt")


def trouble(number=None):
    """An error as the real package raises it. Without internet it has no number at all."""
    if number is None:
        return anthropic.APIConnectionError(message="on purpose", request=None)
    response = SimpleNamespace(status_code=number, headers={}, request=None)
    return anthropic.APIStatusError(f"on purpose ({number})", response=response, body=None)


def only_relative_paths(module):
    """These tests run in an empty folder. A path that begins with __file__ leads out of it."""
    paths = {name: path for name, path in vars(module).items() if isinstance(path, Path)}
    far = [name for name, path in paths.items() if path.is_absolute()]
    why = "Otherwise the tests overwrite your real files"
    assert not far, f"{far[0]}: write Path('samples/...'). {why}"


@pytest.fixture
def night(monkeypatch, tmp_path):
    """Three emails, and a Claude that fails where night.fails says so."""

    class Night:
        fails, asked, saved = {}, [], tmp_path / "samples/inbox.json"

        def contacts(self):
            return sorted(json.loads(self.saved.read_text())) if self.saved.exists() else []

    night = Night()

    def read_contact(name, system_prompt):
        night.asked.append(name)
        if name in night.fails:
            raise night.fails[name]
        return Contact(name="Noah Kim", company=None, email=None, phone=None), []

    for place in (lookup, inbox):  # however inbox.py imports it
        monkeypatch.setattr(place, "read_contact", read_contact, raising=False)
    monkeypatch.setattr(sys, "argv", ["inbox"])
    monkeypatch.chdir(tmp_path)
    only_relative_paths(inbox)
    (tmp_path / "samples/emails").mkdir(parents=True)
    (tmp_path / "prompts").mkdir()
    (tmp_path / "prompts/contact.md").write_text("Who wrote this?\n")
    for name in THREE:
        (tmp_path / "samples/emails" / name).write_text("20 lamps, please.\n")
    night.fails, night.asked = {}, []
    return night


def run(capsys, caplog):
    """Runs my program. Gives back all it said, and whether it says that everything went well."""
    try:
        code = inbox.main()
    except SystemExit as end:
        code = end.code
    screen = capsys.readouterr()
    goodbye = code if isinstance(code, str) else ""
    return f"{screen.out}{screen.err}{caplog.text}{goodbye}", not code


def test_every_email_becomes_a_contact(night):
    inbox.main()
    assert night.contacts() == list(THREE)
    noah = {"name": "Noah Kim", "company": None, "email": None, "phone": None}
    assert json.loads(night.saved.read_text())["1.txt"] == noah


def test_one_email_that_fails_does_not_stop_the_others(night, capsys, caplog):
    night.fails = {"2.txt": trouble(529)}
    said, well = run(capsys, caplog)
    assert night.contacts() == ["1.txt", "3.txt"]
    assert "2.txt" in said and "on purpose" in said  # I see what's missing, and why
    assert not well, "end with sys.exit() and a sentence, because an email is missing"


def test_without_internet_there_is_no_number(night, capsys, caplog):
    night.fails = {"1.txt": trouble()}
    run(capsys, caplog)
    assert night.contacts() == ["2.txt", "3.txt"]


def test_the_next_run_only_reads_what_is_missing(night, capsys, caplog):
    night.fails = {"2.txt": trouble(500)}
    run(capsys, caplog)
    night.fails, night.asked = {}, []
    run(capsys, caplog)
    assert night.asked == ["2.txt"] and night.contacts() == list(THREE)


def test_what_is_done_is_saved_at_once(night):
    night.fails = {"3.txt": KeyboardInterrupt()}  # I press Ctrl+C
    with pytest.raises(KeyboardInterrupt):
        inbox.main()
    assert night.contacts() == ["1.txt", "2.txt"]


def test_an_error_from_my_list_stops_everything(night, monkeypatch, capsys, caplog):
    monkeypatch.setattr(inbox, "STOP", {418: "a teapot"} if isinstance(inbox.STOP, dict) else {418})
    night.fails = {name: trouble(418) for name in THREE}
    said, well = run(capsys, caplog)
    assert night.asked == ["1.txt"]
    assert said.strip() and not well, "end with sys.exit() and a sentence"


@pytest.mark.skipif(
    client.timeout == anthropic.Anthropic(api_key="made-up").timeout,
    reason="my client still waits ten minutes for an answer",
)
def test_my_client_gives_up_after_a_while():
    seconds = getattr(client.timeout, "read", client.timeout)
    assert 10 < seconds <= 300, "long enough for a real answer, and not for a whole evening"
    assert 1 <= client.max_retries <= 9, "a second try helps, a tenth one doesn't"
    minutes = seconds * (1 + client.max_retries) / 60
    assert minutes <= 15, f"when no answer comes, it only gives up after {minutes:.0f} minutes"
