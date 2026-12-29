"""The tests that came with chat.py. All of them are green. Nothing here calls Claude."""

import copy

import pytest
from anthropic.resources.messages import Messages
from anthropic.types import Message, MessageTokensCount

from warmups import chat

KEY = "made-up-key-for-the-tests"  # so that no test ever prints your real one


@pytest.fixture
def talk(monkeypatch, tmp_path, capsys):
    """talk("the page", "a question", "one more", says="50.") gives back two things:
    every request that Claude got, and everything that stood on the screen."""
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("ANTHROPIC_API_KEY", KEY)
    if hasattr(chat, "ACCOUNT"):
        monkeypatch.setitem(chat.ACCOUNT, "api_key", KEY)

    def run(page, *questions, says="After 50 seconds.", stop_reason="end_turn"):
        requests, typed = [], iter([*questions, ""])

        def create(self, **request):
            requests.append(copy.deepcopy(request))
            if len(requests) > 20:
                pytest.fail("Claude was asked more than 20 times, and you'd have paid for it")
            reply = {"id": "msg_1", "type": "message", "role": "assistant"}
            reply |= {"model": request["model"], "content": [{"type": "text", "text": says}]}
            reply |= {"stop_reason": stop_reason, "usage": {"input_tokens": 9, "output_tokens": 9}}
            return Message.model_validate(reply)

        def count_tokens(self, **request):
            words = str(request.get("system", "")) + str(request["messages"])
            return MessageTokensCount(input_tokens=len(words) // 3)

        monkeypatch.setattr(Messages, "create", create)
        monkeypatch.setattr(Messages, "count_tokens", count_tokens)
        monkeypatch.setattr("builtins.input", lambda *_: next(typed))
        (tmp_path / "page.md").write_text(page)
        chat.main("page.md")
        return requests, capsys.readouterr().out

    return run


def test_it_shows_the_answer(talk):
    requests, screen = talk("Nodes send heartbeats.", "After how many seconds?")
    assert "After 50 seconds." in screen


def test_claude_gets_the_page_and_the_question(talk):
    requests, screen = talk("Nodes send heartbeats.", "After how many seconds?")
    assert "Nodes send heartbeats." in str(requests[0])
    assert "After how many seconds?" in str(requests[0])


def test_two_questions_two_answers(talk):
    requests, screen = talk("Nodes send heartbeats.", "After how many seconds?", "Why?")
    assert screen.count("After 50 seconds.") == 2


def test_an_empty_line_ends_it(talk):
    requests, screen = talk("Nodes send heartbeats.")
    assert requests == []


def test_a_page_that_is_much_too_long_costs_nothing(talk):
    requests, screen = talk("word " * 100_000, "What is this about?")
    assert requests == []


def test_every_answer_leaves_a_line(talk, tmp_path):
    talk("Nodes send heartbeats.", "After how many seconds?", "Why?")
    lines = [line for file in tmp_path.rglob("*.jsonl") for line in file.read_text().splitlines()]
    assert len(lines) >= 2


def test_half_an_answer_is_not_shown_as_a_whole_one(talk):
    _, whole = talk("Nodes send heartbeats.", "After how many seconds?")
    _, half = talk("Nodes send heartbeats.", "After how many seconds?", stop_reason="max_tokens")
    assert half != whole
