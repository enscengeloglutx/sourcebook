"""Three Claudes and one question. Nothing here calls Claude."""

import json

import pytest
from anthropic.types import Message

from llm import client
from warmups.compare import compare, right

HAIKU, SONNET, OPUS = "claude-haiku-5-5", "claude-sonnet-5-6", "claude-opus-5-6"


class ThreeClaudes:
    """Each one always gives the same answer."""

    def __init__(self, cut_off="", **answers):
        self.messages, self.answers, self.asked, self.cut_off = self, answers, [], cut_off

    def create(self, **asked):
        self.asked.append(asked["model"])
        name = asked["model"].split("-")[1]
        stop_reason = "max_tokens" if name == self.cut_off else "end_turn"
        reply = {"id": "msg_1", "type": "message", "role": "assistant", "model": asked["model"]}
        usage = {"input_tokens": 1000, "output_tokens": 100}
        content = [{"type": "text", "text": self.answers[name]}]
        return Message(**reply, content=content, stop_reason=stop_reason, usage=usage)


@pytest.fixture
def claudes(monkeypatch, tmp_path):
    """claudes(haiku="40", ...): what each of them says in this test. Log and notebook go into an empty folder."""
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(client, "LOG", tmp_path / "logs" / "calls.jsonl")

    def say(haiku="40 seconds.", sonnet="50 seconds.", opus="After 50 seconds.", cut_off=""):
        three = ThreeClaudes(cut_off, haiku=haiku, sonnet=sonnet, opus=opus)
        monkeypatch.setattr(client, "client", three)
        return three

    return say


def test_ask_can_ask_any_model(claudes):
    three = claudes()
    client.ask("How many seconds?", model=OPUS)
    client.ask("How many seconds?")
    assert three.asked == [OPUS, client.MODEL]
    logged = [json.loads(line)["model"] for line in client.LOG.read_text().splitlines()]
    assert logged == [OPUS, client.MODEL], "the log should name the model that answered"


@pytest.mark.parametrize("answer", ["50", "After 50 seconds.", "It's **50** seconds.", "It takes 50.", "It's `50`."])
def test_a_right_answer(answer):
    assert right(answer, "50")


def test_words_count_too_big_or_small():
    assert right("Restart the Pods.", "restart")
    assert right("You need the Metrics-Server first.", "metrics-server")
    assert right("You need the Metrics Server first.", "metrics server")
    assert right("The newest one is Python 3.15.2.", "3.15.2")


def test_it_may_end_with_a_sign():
    assert right("It's written in C++ and Rust.", "C++")
    assert right("The F.N.B. Stadium.", "F.N.B.")


@pytest.mark.parametrize("answer", ["After 40 seconds.", "After 150 seconds.", "After 500 ms."])
def test_a_wrong_answer(answer):
    assert not right(answer, "50")


def test_it_asks_each_of_them_and_counts(claudes):
    three = claudes()
    assert compare("How many seconds?", "50", times=3) == {HAIKU: 0, SONNET: 3, OPUS: 3}
    assert [three.asked.count(model) for model in (HAIKU, SONNET, OPUS)] == [3, 3, 3]


def test_an_incomplete_answer_does_not_count_and_the_others_go_on(claudes, tmp_path):
    claudes(haiku="After 50 seconds, but only", cut_off="haiku")
    assert compare("How many seconds?", "50", times=2) == {HAIKU: 0, SONNET: 2, OPUS: 2}
    assert "| no answer | 2 of 2 | 2 of 2 |" in (tmp_path / "EXPERIMENTS.md").read_text()


def test_claude_writes_big_numbers_with_a_comma(claudes):
    claudes(haiku="500 nodes.", sonnet="Up to 5,000 nodes.", opus="5000.")
    assert compare("How many nodes?", "5000", times=2) == {HAIKU: 0, SONNET: 2, OPUS: 2}


def test_you_can_read_all_the_answers(claudes, tmp_path):
    claudes(opus="Fifty, I think.")
    compare("How many seconds?", "50", times=2)
    assert (tmp_path / "logs" / "answers.txt").read_text().count("Fifty, I think.") == 2


def test_it_says_what_a_thousand_questions_cost(claudes, capsys):
    claudes()
    compare("How many seconds?", "50", times=2)
    shown = capsys.readouterr().out  # each call here had 1,000 tokens in and 100 out
    assert "$0.15" in shown and "$3.00" in shown and "$6.00" in shown


def test_every_question_gets_its_row(claudes, tmp_path):
    claudes()
    compare("How many\nseconds?", "50", times=2)
    book = tmp_path / "EXPERIMENTS.md"
    book.write_text(book.read_text().rstrip())  # somebody has deleted the last line break
    compare("Is it a|b?", "50", times=2)
    lines = book.read_text().splitlines()
    assert lines[-2] == "| How many seconds? | 50 | 0 of 2 | 2 of 2 | 2 of 2 |"
    assert r"a\|b" in lines[-1] and len(lines) >= 4
