"""What does ask() do with a reply? Nothing here calls Claude, so it's free, and it needs no key."""

import json

import pytest
from anthropic.types import Message

from llm import client

WHOLE = "It deletes the Pods, too. The volumes stay."
HALF = "It deletes the Pods, too."


class FakeClaude:
    """Gives the reply you put in, and remembers what it was asked."""

    def __init__(self, text: str, stop_reason: str):
        self.messages = self
        notes = {"type": "thinking", "thinking": "", "signature": "x"}
        content = [notes, {"type": "text", "text": text}] if text else [notes]
        usage = {"input_tokens": 12, "output_tokens": 40}
        reply = {"id": "msg_1", "type": "message", "role": "assistant", "model": "claude-haiku-5-5"}
        self.reply = Message(**reply, content=content, stop_reason=stop_reason, usage=usage)

    def create(self, **asked):
        self.asked = asked
        return self.reply


@pytest.fixture
def claude(monkeypatch, tmp_path):
    """claude("some text", "end_turn") is what the next question gets."""
    monkeypatch.setattr(client, "LOG", tmp_path / "logs" / "calls.jsonl")

    def replies(text, stop_reason):
        fake = FakeClaude(text, stop_reason)
        monkeypatch.setattr(client, "client", fake)
        return fake

    return replies


def handed_over(question="How do I delete a StatefulSet?"):
    """What the rest of your app gets to see. An error counts as a clear answer."""
    try:
        return client.ask(question)
    except Exception as problem:
        return problem


def test_a_complete_answer_comes_back_as_plain_text(claude):
    claude(WHOLE, "end_turn")
    assert client.ask("How do I delete a StatefulSet?") == WHOLE


def test_it_asks_what_you_asked(claude):
    fake = claude(WHOLE, "end_turn")
    client.ask("What is a Pod?", max_tokens=300, system="Be brief.")
    assert fake.asked["messages"] == [{"role": "user", "content": "What is a Pod?"}]
    assert fake.asked["max_tokens"] == 300
    assert fake.asked["system"] == "Be brief."
    assert fake.asked["model"] == client.MODEL


def test_every_answer_leaves_a_line_in_the_log(claude):
    claude(WHOLE, "end_turn")
    handed_over()
    claude(HALF, "max_tokens")
    handed_over()
    lines = [json.loads(line) for line in client.LOG.read_text().splitlines()]
    stops = [line["stop_reason"] for line in lines]
    assert stops[0] == "end_turn" and "max_tokens" in stops[1:]
    assert lines[0]["input_tokens"] == 12 and lines[0]["output_tokens"] == 40


def test_a_cut_off_answer_does_not_count_as_complete(claude):
    claude(HALF, "max_tokens")
    assert handed_over() != HALF


def test_an_empty_answer_does_not_count_as_complete(claude):
    claude("", "max_tokens")
    assert handed_over() != ""


def test_a_refusal_does_not_count_as_an_answer(claude):
    claude("I'd rather not.", "refusal")
    assert handed_over() != "I'd rather not."
