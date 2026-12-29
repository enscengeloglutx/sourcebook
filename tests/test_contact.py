"""Does an email become a contact that a program can use? Nothing here calls Claude.

The tests run in an empty folder, so every path in contact.py is relative: Path("samples/emails").
"""

import json
import sys
from pathlib import Path

import pytest
from anthropic.resources.messages import Messages
from anthropic.types import Message

from llm import client
from warmups import contact

EMAIL = "Hi, 20 lamps, please.\n\nNoah Kim\nnoah@pinecrest-school.example\n(512) 555-0118\n"
FIELDS = ["name", "company", "email", "phone"]
FULL = {
    "name": "Noah Kim",
    "company": "Pinecrest",
    "email": "noah@pinecrest-school.example",
    "phone": "(512) 555-0118",
}


def only_relative_paths(module):
    """These tests run in an empty folder. A path that begins with __file__ leads out of it."""
    paths = {name: path for name, path in vars(module).items() if isinstance(path, Path)}
    far = [name for name, path in paths.items() if path.is_absolute()]
    why = "Otherwise the tests overwrite your real files"
    assert not far, f"{far[0]}: write Path('samples/...'). {why}"


def seen(capsys, caplog):
    """Everything on the screen, however my program has printed it."""
    screen = capsys.readouterr()
    text = f"{screen.out}\n{screen.err}\n{caplog.text}"
    return text.replace("\r", "\n").replace("←", "<-")


def message(content, stop_reason="end_turn"):
    """What the real Claude would send back."""
    notes = {"thinking_tokens": 0}
    usage = {"input_tokens": 90, "output_tokens": 40, "output_tokens_details": notes}
    reply = {"id": "msg_1", "type": "message", "role": "assistant", "model": "claude-haiku-5-5"}
    reply |= {"stop_reason": stop_reason, "stop_sequence": None, "usage": usage}
    return Message.model_validate(reply | {"content": content})


def digits(phone):
    return "".join(c for c in phone or "" if c.isdigit())


def test_the_form_has_the_four_fields():
    assert list(contact.Contact.model_fields) == FIELDS


@pytest.fixture
def api(monkeypatch, tmp_path):
    """Plays the API: fills in the form, and remembers what it was asked."""
    asked = {"answer": json.dumps(FULL), "stop": "end_turn"}

    def create(self, **request):
        asked.update(request)
        return message([{"type": "text", "text": asked["answer"]}], asked["stop"])

    def parse(self, **_):
        pytest.fail("ask_for() should call ask(), which has the limit and the log")

    monkeypatch.setattr(Messages, "create", create)
    monkeypatch.setattr(Messages, "parse", parse)
    monkeypatch.chdir(tmp_path)
    return asked


def test_ask_for_sends_my_form_and_gives_back_an_object(api, tmp_path):
    got = client.ask_for(contact.Contact, "Who wrote this?", system="Be exact.")
    assert isinstance(got, contact.Contact) and digits(got.phone) == "5125550118"
    form = api["output_config"]["format"]
    assert form["type"] == "json_schema" and list(form["schema"]["properties"]) == FIELDS
    assert api["system"] == "Be exact."
    assert api["messages"] == [{"role": "user", "content": "Who wrote this?"}]
    line = json.loads((tmp_path / "logs/calls.jsonl").read_text())
    assert line["output_tokens"] == 40  # it's in the log, like every call


def test_an_answer_that_was_cut_off_is_not_a_contact(api, tmp_path):
    api |= {"stop": "max_tokens", "answer": '{"name": "Noah K'}
    with pytest.raises(Exception, match="max_tokens"):
        client.ask_for(contact.Contact, "Who wrote this?")
    assert (tmp_path / "logs/calls.jsonl").exists()  # I've paid for it, so it's in the log


@pytest.fixture
def claude(monkeypatch, tmp_path):
    """Plays a Claude that guesses the company."""
    asked = []

    def create(self, **request):
        asked.append(request)
        return message([{"type": "text", "text": json.dumps(FULL)}])

    monkeypatch.setattr(Messages, "create", create)
    monkeypatch.setattr(sys, "argv", ["contact"])
    monkeypatch.chdir(tmp_path)
    only_relative_paths(contact)
    (tmp_path / "prompts").mkdir()
    (tmp_path / "prompts/contact.md").write_text("Who wrote this email?\n")
    (tmp_path / "samples/emails").mkdir(parents=True)
    (tmp_path / "samples/emails/1.txt").write_text(EMAIL)
    (tmp_path / "samples/emails/2.txt").write_text(EMAIL.replace("lamps", "lamps for Pinecrest"))
    return asked


def test_the_email_goes_out_between_my_tags(claude):
    contact.read_contact(EMAIL, "Who wrote this email?")
    [request] = claude
    form = request["output_config"]["format"]["schema"]
    assert list(form["properties"]) == FIELDS and request["system"] == "Who wrote this email?"
    said = request["messages"][-1]["content"]
    assert all(line in said for line in EMAIL.splitlines())
    assert said.strip() != EMAIL.strip(), "your tags from yesterday are missing: wrap()"


def guessed(**change):
    return sorted(contact.not_in_email(contact.Contact(**FULL | change), EMAIL))


def test_it_finds_values_that_are_not_in_the_email():
    assert guessed(company="Kim & Sons", phone="512-555-0177") == ["company", "phone"]
    assert guessed(name="Eve Stone", email="eve@stone.example", company="") == ["email", "name"]
    assert guessed(company="LAMPS") == []  # upper or lower case doesn't matter
    assert guessed(company="") == []  # an empty text isn't a guess


def test_a_word_from_the_address_is_a_guess_too():
    assert guessed(company="Pinecrest") == ["company"]  # it is only in noah@pinecrest-...
    assert guessed(company="", email="noah@pinecrest-school.example") == []


def test_it_shows_every_contact_and_marks_the_guess(claude, tmp_path, capsys, caplog):
    contact.main()
    screen = seen(capsys, caplog)
    assert "Noah Kim" in screen and "5125550118" in digits(screen)
    marked = [line for line in screen.splitlines() if "<-" in line and "Pinecrest" in line]
    assert len(marked) == 1  # the second email names the company
    saved = json.loads((tmp_path / "samples/contacts.json").read_text())
    one, two = saved["1.txt"], saved["2.txt"]
    assert one["not_in_email"] == ["company"] and two["not_in_email"] == []
    assert one["company"] in ("Pinecrest", None)  # you decide what happens with a guess
    assert [two["name"], two["company"], two["email"]] == list(FULL.values())[:3]
    assert digits(two["phone"]) == "5125550118"


def test_with_a_file_it_reads_only_this_email(claude, tmp_path, monkeypatch, capsys, caplog):
    monkeypatch.setattr(sys, "argv", ["contact", "samples/emails/1.txt"])
    contact.main()
    assert len(claude) == 1 and "Noah Kim" in seen(capsys, caplog)
    assert not (tmp_path / "samples/contacts.json").exists()


ALL_TEXT = all(field.annotation is str for field in contact.Contact.model_fields.values())


@pytest.mark.skipif(ALL_TEXT, reason="every field still has to be a text")
@pytest.mark.parametrize("field", FIELDS)
def test_every_field_may_be_none(field):
    without = contact.Contact(**FULL | {"company": "lamps", field: None})
    assert getattr(without, field) is None and not contact.not_in_email(without, EMAIL)
