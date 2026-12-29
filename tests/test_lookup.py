"""Can Claude ask my own code? Nothing here calls the real one.

The tests run in an empty folder with a customer list of their own. So every path in lookup.py is
relative, and lookup_company() reads samples/customers.json each time.
"""

import json
import sys
from inspect import signature
from pathlib import Path
from types import SimpleNamespace

import pytest
from anthropic.resources.messages import Messages
from anthropic.types import Message

from llm import client
from warmups import lookup
from warmups.contact import Contact

FULL = {
    "name": "Noah Kim",
    "company": "Pinecrest Elementary School",
    "email": "noah@pinecrest.example",
    "phone": None,
}
EMAIL = "20 lamps, please.\n\nNoah Kim\nnoah@pinecrest.example\n"
CARD = {"name": "double", "description": "Doubles a number.", "input_schema": {}}
later = pytest.mark.skipif(
    not hasattr(lookup, "read_email"), reason="read_email() isn't written yet"
)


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


def wants(tool, arguments, call_id="toolu_1"):
    """What Claude's answer has in it when it wants to use a tool."""
    return {"type": "tool_use", "id": call_id, "name": tool, "input": arguments}


@pytest.fixture
def api(monkeypatch, tmp_path):
    """Plays the API: first it wants what is in api.calls, then it fills in the form."""
    played = SimpleNamespace(calls=[], asked=[])

    def create(self, **request):
        played.asked.append(request | {"messages": list(request["messages"])})
        if played.calls:
            return message(played.calls.pop(0), "tool_use")
        return message([{"type": "text", "text": json.dumps(FULL)}])

    monkeypatch.setattr(Messages, "create", create)
    monkeypatch.chdir(tmp_path)
    return played


def double(number):
    return number * 2


def test_claude_asks_and_my_function_answers(api, tmp_path):
    api.calls = [[wants("double", {"number": 21})]]
    contact, calls = client.ask_with_tools(Contact, "Who?", [(CARD, double)], system="Be exact.")
    assert contact.name == "Noah Kim"
    assert [tuple(call) for call in calls] == [("double", {"number": 21}, "42")]
    first, second = api.asked
    assert first["tools"] == [CARD] and first["system"] == "Be exact."
    question, asked, answered = second["messages"]
    assert question == {"role": "user", "content": "Who?"}
    assert asked["role"] == "assistant" and "toolu_1" in str(asked["content"][0])
    assert answered["role"] == "user"
    [result] = answered["content"]
    assert result["type"] == "tool_result" and result["tool_use_id"] == "toolu_1"
    assert result["content"] == "42"
    assert len((tmp_path / "logs/calls.jsonl").read_text().splitlines()) == 2


def test_two_questions_at_once_get_two_answers_in_one_message(api):
    both = wants("double", {"number": 1}, "toolu_1"), wants("double", {"number": 2}, "toolu_2")
    api.calls = [list(both)]
    client.ask_with_tools(Contact, "Who?", [(CARD, double)])
    results = api.asked[1]["messages"][-1]["content"]
    assert [r["tool_use_id"] for r in results] == ["toolu_1", "toolu_2"]


def test_an_error_in_my_function_goes_back_to_claude(api):
    api.calls = [[wants("double", {})]]  # without the number
    contact, _ = client.ask_with_tools(Contact, "Who?", [(CARD, double)])
    [result] = api.asked[1]["messages"][-1]["content"]
    assert result["is_error"] is True and "number" in result["content"]
    assert contact.name == "Noah Kim"  # and my program goes on


def test_it_does_not_go_on_forever(api):
    api.calls = [[wants("double", {"number": 1})] for _ in range(50)]
    with pytest.raises(Exception, match="tool_use"):
        client.ask_with_tools(Contact, "Who?", [(CARD, double)])
    assert len(api.asked) <= 20


@pytest.fixture
def inbox(monkeypatch, tmp_path):
    """A small customer list and three emails."""
    monkeypatch.chdir(tmp_path)
    only_relative_paths(lookup)
    (tmp_path / "samples/emails").mkdir(parents=True)
    (tmp_path / "prompts").mkdir()
    (tmp_path / "prompts/contact.md").write_text("Who wrote this?\n")
    customers = {"pinecrest.example": "Pinecrest Elementary School"}
    (tmp_path / "samples/customers.json").write_text(json.dumps(customers))
    companies = {"1.txt": "Pinecrest Elementary School", "2.txt": None}
    (tmp_path / "samples/companies.json").write_text(json.dumps(companies))
    for name in ("1.txt", "2.txt", "3.txt"):
        (tmp_path / "samples/emails" / name).write_text(EMAIL)
    return tmp_path


def test_my_customer_list_answers(inbox):
    assert lookup.lookup_company("pinecrest.example") == "Pinecrest Elementary School"
    unknown = lookup.lookup_company("nobody.example")
    assert len(unknown.split()) > 2, "tell Claude in a sentence that it isn't in the list"


def test_the_next_days_need_these_two_names():
    assert lookup.SYSTEM_PROMPT == Path("prompts/contact.md")
    assert lookup.EMAILS == Path("samples/emails")


def test_every_card_fits_its_function():
    for card, function in lookup.TOOLS:
        arguments = list(signature(function).parameters)
        assert card["name"] == function.__name__
        assert list(card["input_schema"]["properties"]) == arguments
        assert card["input_schema"]["required"] == arguments
        assert len(card["description"].split()) > 3, "what does this tool do?"


def claude_says(monkeypatch, calls):
    for place in (client, lookup):  # however lookup.py imports it
        found = lambda *_, **__: (Contact(**FULL), calls)  # noqa: E731
        monkeypatch.setattr(place, "ask_with_tools", found, raising=False)


def test_all_emails_three_times(inbox, monkeypatch, capsys, caplog):
    claude_says(monkeypatch, [("lookup_company", {"domain": "pinecrest.example"}, "...")])
    monkeypatch.setattr(sys, "argv", ["lookup"])
    lookup.main()
    lines = [line for line in seen(capsys, caplog).splitlines() if "of 3" in line]
    one, two, three = (next(line for line in lines if f"{n}.txt" in line) for n in (1, 2, 3))
    assert "3 of 3" in one and "Pinecrest Elementary School 3" in one and "<-" not in one
    assert "<-" in two  # my list says None there
    assert "<-" not in three  # that one isn't in companies.json, so nobody knows
    saved = json.loads((inbox / "samples/lookups.json").read_text())
    assert saved["1.txt"] == {"asked": 3, "companies": [["Pinecrest Elementary School", 3]]}


def test_one_email_shows_every_call(inbox, monkeypatch, capsys, caplog):
    call = ("lookup_company", {"domain": "pinecrest.example"}, "Pinecrest Elementary School")
    claude_says(monkeypatch, [call])
    monkeypatch.setattr(sys, "argv", ["lookup", "1.txt"])
    lookup.main()
    screen = seen(capsys, caplog)
    assert "lookup_company" in screen and "pinecrest.example" in screen
    assert "noah@pinecrest.example" in screen
    assert not (inbox / "samples/lookups.json").exists()


@later
def test_claude_gets_the_email_through_my_tool(inbox):
    email = lookup.read_email("1.txt")
    assert "20 lamps, please." in email
    assert email.strip() != EMAIL.strip(), "your tags from Day 9 are missing: wrap()"
    assert "read_email" in [card["name"] for card, _ in lookup.TOOLS]
    question = lookup.question_about("1.txt")
    assert "1.txt" in question and "20 lamps" not in question


@later
def test_it_only_opens_my_emails(inbox):
    secret = inbox / ".env"
    secret.write_text("A_SECRET=1\n")
    (inbox / "samples/notes.txt").write_text("Not an email. ada@example.com\n")
    sly = ("../notes.txt", "./../../.env", "....//....//.env")  # what a stranger could think of
    for name in ("../../.env", str(secret), "../customers.json", "4.txt", *sly):
        with pytest.raises(Exception, match="."):  # any error, with a sentence for Claude
            print("this must not open:", name, lookup.read_email(name))
