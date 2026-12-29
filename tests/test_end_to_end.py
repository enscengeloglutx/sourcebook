"""From the emails to the finished table. All my pieces are real here, only Claude is played.

The tests run in an empty folder, so every path in reader/ is relative: Path("contacts.csv").
They import main() from reader/__main__.py, so it only starts by itself behind
if __name__ == "__main__":
"""

import csv
import json
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import anthropic
import pytest
from anthropic.resources.messages import Messages
from anthropic.types import Message

from reader import pipeline
from reader.__main__ import main

EMAILS = {
    "1.txt": "40 desks, please.\n\nDana Reyes\nHillside Dental\ndana@hillside.example\n",
    "2.txt": "A price list, please.\n\nPriya Shah\npriya@brightwater.example\n",
    "5.txt": "20 lamps, please.\n\nNoah Kim\nnoah@pinecrest.example\n",
    "7.txt": "30 lamps, please.\n\nSam Ortiz\nsam@northwind.example\n",
}
MY_LIST = "from my customer list"
PEOPLE = {  # what my Claude writes. It guesses twice: in 5.txt my list said something else
    "1.txt": ("Dana Reyes", "Hillside Dental", "dana@hillside.example"),
    "2.txt": ("Priya Shah", MY_LIST, "priya@brightwater.example"),
    "5.txt": ("Noah Kim", "Pinecrest School", "noah@pinecrest.example"),
    "7.txt": ("Sam Ortiz", "Northwind Trading", "sam@northwind.example"),  # and here nothing
}


def offline():
    """The error that the real package raises without internet. It has no number at all."""
    return anthropic.APIConnectionError(message="no internet", request=None)


def message(stop_reason, block):
    """What the real Claude would send back."""
    notes = {"thinking_tokens": 0}
    usage = {"input_tokens": 1000, "output_tokens": 100, "output_tokens_details": notes}
    reply = {"id": "msg_1", "type": "message", "role": "assistant", "model": "claude-haiku-5-5"}
    reply |= {"stop_reason": stop_reason, "stop_sequence": None, "usage": usage}
    return Message.model_validate(reply | {"content": [block]})


def only_relative_paths(module):
    """These tests run in an empty folder. A path that begins with __file__ leads out of it."""
    paths = {name: path for name, path in vars(module).items() if isinstance(path, Path)}
    far = [name for name, path in paths.items() if path.is_absolute()]
    why = "Otherwise the tests overwrite your real files"
    assert not far, f"{far[0]}: write Path('contacts.csv'). {why}"


@pytest.fixture
def office(monkeypatch, tmp_path):
    """Four emails, a customer list, and a Claude that asks for both."""
    table = tmp_path / "contacts.csv"
    office = SimpleNamespace(fails=set(), error=None, asked=[], table=table)

    def create(self, **request):
        said = str([getattr(m, "content", m) for m in request["messages"]])
        name = next(n for n in EMAILS if n in said or EMAILS[n].split(",")[0] in said)
        office.asked.append(name)
        if name in office.fails:
            raise office.error or offline()
        results = [
            block["content"]
            for message in request["messages"]
            if isinstance(message["content"], list)
            for block in message["content"]
            if isinstance(block, dict) and block.get("type") == "tool_result"
        ]
        person, company, email = PEOPLE[name]
        calls = [
            ("read_email", {"name": name}),
            ("lookup_company", {"domain": email.split("@")[1]}),
        ]
        if len(results) < 2:
            wanted, arguments = calls[len(results)]
            call = {"type": "tool_use", "id": f"toolu_{len(results)}"}
            return message("tool_use", call | {"name": wanted, "input": arguments})
        company = results[1] if company == MY_LIST else company
        contact = {"name": person, "company": company, "email": email, "phone": None}
        return message("end_turn", {"type": "text", "text": json.dumps(contact)})

    monkeypatch.setattr(Messages, "create", create)
    monkeypatch.chdir(tmp_path)
    only_relative_paths(sys.modules["reader.__main__"])
    only_relative_paths(pipeline)
    monkeypatch.setattr(sys, "argv", ["reader"])
    (tmp_path / "samples/emails").mkdir(parents=True)
    for name, text in EMAILS.items():
        (tmp_path / "samples/emails" / name).write_text(text)
    customers = {
        "brightwater.example": "Brightwater Legal Group",
        "pinecrest.example": "Pinecrest Elementary School",
    }
    (tmp_path / "samples/customers.json").write_text(json.dumps(customers))
    (tmp_path / "prompts").mkdir()
    (tmp_path / "prompts/contact.md").write_text("Who wrote this?\n")
    return office


def run(capsys, caplog):
    """Runs my program. Gives back all it said, and whether it says that everything went well."""
    try:
        code = main()
    except SystemExit as end:
        code = end.code
    screen = capsys.readouterr()
    goodbye = code if isinstance(code, str) else ""
    return f"{screen.out}{screen.err}{caplog.text}{goodbye}", not code


def table(office):
    with office.table.open(newline="", encoding="utf-8-sig") as file:
        return {row["file"]: row for row in csv.DictReader(file)}


def test_four_emails_become_a_table(office, capsys, caplog):
    said, well = run(capsys, caplog)
    rows = table(office)
    assert list(rows) == ["1.txt", "2.txt", "5.txt", "7.txt"]
    columns = ["file", "name", "company", "email", "phone", "please check", "prompt", "cents"]
    assert [column for column in rows["1.txt"] if column in columns] == columns
    assert rows["1.txt"]["company"] == "Hillside Dental" and rows["1.txt"]["phone"] == ""
    assert "4 of 4" in said.replace("/", " of ") and well


def test_every_row_is_saved_at_once(office):
    office.fails, office.error = {"5.txt"}, KeyboardInterrupt()  # I press Ctrl+C
    with pytest.raises(KeyboardInterrupt):
        main()
    assert list(table(office)) == ["1.txt", "2.txt"]


def test_a_guess_is_marked(office):
    main()
    rows = table(office)
    assert rows["1.txt"]["please check"] == ""
    assert rows["7.txt"]["please check"] == "company"
    assert rows["5.txt"]["please check"] == "company", "my list has another name for this address"


def test_a_company_from_my_customer_list_is_not_marked(office):
    main()
    priya = table(office)["2.txt"]
    assert priya["company"] == "Brightwater Legal Group"
    assert priya["please check"] == "", "the company is right, it's from my own customer list"


def test_every_row_has_its_price_and_its_prompt(office, tmp_path):
    prompt = tmp_path / "prompts/contact.md"
    for text in ("Who wrote this?\n", "Who wrote this email?\n"):
        prompt.write_text(text)
        office.table.unlink(missing_ok=True)
        main()
        row = table(office)["1.txt"]
        assert float(row["cents"]) == pytest.approx(0.045)  # three calls
        assert row["prompt"][:8] == git_id(text)


def git_id(text):
    """The ID that Git gives a text, like: git hash-object prompts/contact.md"""
    git = ["git", "hash-object", "--stdin"]
    return subprocess.run(git, input=text, capture_output=True, text=True, check=True).stdout[:8]


def test_a_failed_email_is_missing_and_the_next_run_reads_only_this_one(office, capsys, caplog):
    office.fails = {"2.txt"}
    said, well = run(capsys, caplog)
    assert sorted(table(office)) == ["1.txt", "5.txt", "7.txt"]
    assert "2.txt" in said and not well, "end with sys.exit() and a sentence, 2.txt is missing"
    office.fails, office.asked = set(), []
    main()
    assert set(office.asked) == {"2.txt"} and len(table(office)) == 4
