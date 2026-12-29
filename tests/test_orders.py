"""The tests that came with orders.py. All of them are green. Nothing here calls Claude."""

import copy
import csv
import json
from pathlib import Path
from types import SimpleNamespace

import anthropic
import pytest
from anthropic.resources.messages import Messages
from anthropic.types import Message

from warmups import orders

ERRORS = {  # the ones that the real package raises
    400: anthropic.BadRequestError,
    401: anthropic.AuthenticationError,
    429: anthropic.RateLimitError,
    529: anthropic.OverloadedError,
}
LAMPS = {"customer": "Hillside Dental", "item": "L-210", "quantity": 12}


@pytest.fixture
def shop(monkeypatch, tmp_path, capsys):
    """shop({"1.txt": "12 desk lamps, please."}) runs the program once, with these orders.
    It gives back every request that Claude got, the rows of orders.csv, and the screen.
    In a CSV file everything is text: "12" for a number, and "" for None.
    Call it twice in one test, and the second run finds the table of the first one.

    says: Claude's answer, for example {"quantity": None}. The rest is from LAMPS.
    wants: an item that Claude looks up in the catalog first, for example "desk lamp".
    error: the server refuses every question with this number, 400, 401, 429 or 529."""
    monkeypatch.chdir(tmp_path)
    (tmp_path / "samples/orders").mkdir(parents=True)
    (tmp_path / "samples/catalog.json").write_text(json.dumps({"desk lamp": "L-210"}))
    monkeypatch.setattr("time.sleep", lambda _: None)

    def run(emails, says=None, wants=None, error=None):
        for name, text in emails.items():
            (tmp_path / "samples/orders" / name).write_text(text)
        requests = []

        def create(self, **request):
            requests.append(copy.deepcopy(request))
            if len(requests) > 20:
                pytest.fail("Claude was asked more than 20 times")
            if error:
                answer = SimpleNamespace(status_code=error, headers={}, request=None)
                raise ERRORS[error](f"{error} on purpose", response=answer, body=None)
            reply = {"id": "msg_1", "type": "message", "role": "assistant"}
            reply |= {"model": request["model"], "stop_reason": "end_turn"}
            reply |= {"usage": {"input_tokens": 9, "output_tokens": 9}}
            if wants and "tool_result" not in str(request["messages"]):
                call = {"type": "tool_use", "id": "toolu_1", "name": "item_number"}
                block = call | {"input": {"item": wants}}
                return Message.model_validate(
                    reply | {"stop_reason": "tool_use", "content": [block]}
                )
            order = LAMPS | (says or {})
            fields = request["output_config"]["format"]["schema"]["properties"]
            # like the real Claude: None comes only where the form allows it
            for field, value in order.items():
                if value is None and "null" not in json.dumps(fields[field]):
                    order[field] = 1 if "integer" in json.dumps(fields[field]) else "Unknown"
            content = [{"type": "text", "text": json.dumps(order)}]
            return Message.model_validate(reply | {"content": content})

        monkeypatch.setattr(Messages, "create", create)
        goodbye = ""
        try:
            orders.main()
        except SystemExit as end:
            goodbye = str(end.code or "")
        except anthropic.APIError:
            pass
        rows = []
        if Path("orders.csv").exists():
            with open("orders.csv", newline="") as file:
                rows = list(csv.DictReader(file))
        return requests, rows, capsys.readouterr().out + goodbye

    return run


def test_an_order_becomes_a_row(shop):
    requests, rows, screen = shop({"1.txt": "12 desk lamps, please."})
    assert rows == [{"file": "1.txt"} | {field: str(value) for field, value in LAMPS.items()}]
    assert "1.txt" in screen and "L-210" in screen


def test_claude_gets_the_order(shop):
    requests, rows, screen = shop({"1.txt": "12 desk lamps, please."})
    assert "12 desk lamps, please." in str(requests[0])


def test_claude_can_look_into_the_catalog(shop):
    requests, rows, screen = shop({"1.txt": "12 desk lamps, please."}, wants="desk lamp")
    assert len(requests) == 2 and "L-210" in str(requests[1]["messages"][-1])


def test_two_orders_two_rows(shop):
    both = {"1.txt": "12 desk lamps, please.", "2.txt": "12 more, please."}
    requests, rows, screen = shop(both)
    assert [row["file"] for row in rows] == ["1.txt", "2.txt"]


def test_how_often_is_it_right(shop, tmp_path, capsys):
    shop({"1.txt": "12 desk lamps, please.", "2.txt": "13 desk lamps, please."})
    labels = {"1.txt": LAMPS, "2.txt": LAMPS | {"quantity": 13}}
    (tmp_path / "samples/order_labels.json").write_text(json.dumps(labels))
    orders.check()
    assert "quantity  1 of 2" in capsys.readouterr().out
def test_a_missing_quantity_stays_empty(shop):
    """Day 10: when the email doesn't say how many, Claude must not invent a number."""
    requests, rows, screen = shop({"1.txt": "Some desk lamps, please."}, says={"quantity": None})
    assert rows[0]["quantity"] == "", "the form has to allow None, or Claude makes up a quantity"
