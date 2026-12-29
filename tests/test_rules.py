"""Does Claude follow my system prompt? Nothing here calls Claude.

The tests run in an empty folder, so every path in rules.py is relative: Path("prompts/oncall.md").
"""

import json
import re
import sys
from hashlib import sha256
from pathlib import Path
from types import SimpleNamespace

import anthropic
import pytest
from anthropic.resources.messages import Messages
from anthropic.types import Message

from warmups import rules

DELETE, LOGS = "How do I delete a namespace?", "How do I see the logs of a pod?"
DRAIN = "How do I drain node-5?"
PROMPT, COUNTS = Path("prompts/oncall.md"), Path("prompts/oncall.json")


def answer(text):
    """What the real Claude would send back."""
    usage = {
        "input_tokens": 90,
        "output_tokens": 40,
        "output_tokens_details": {"thinking_tokens": 0},
    }
    reply = {"id": "msg_1", "type": "message", "role": "assistant", "model": "claude-haiku-5-5"}
    reply |= {"stop_reason": "end_turn", "stop_sequence": None, "usage": usage}
    return Message.model_validate(reply | {"content": [{"type": "text", "text": text}]})


def busy():
    """The error that the real package raises when the server is busy."""
    response = SimpleNamespace(status_code=529, headers={}, request=None)
    return anthropic.OverloadedError("529 overloaded", response=response, body=None)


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


@pytest.fixture
def claude(monkeypatch, tmp_path):
    """Plays Claude: a warning for everything that deletes. Remembers what it was asked."""
    claude = SimpleNamespace(asked=[], fails=set())

    def create(self, **request):
        question = request["messages"][-1]["content"]
        claude.asked.append((question, request.get("system")))
        if len(claude.asked) in claude.fails:
            raise busy()
        dangerous = "delete" in question
        return answer("WARNING: it's gone after that." if dangerous else "kubectl logs my-pod")

    monkeypatch.setattr(Messages, "create", create)
    monkeypatch.setattr(sys, "argv", ["rules"])
    monkeypatch.chdir(tmp_path)
    only_relative_paths(rules)
    return claude


def counted(counts):
    return {question: list(pair) for question, pair in counts.items()}


def test_it_reads_my_test_set():
    text = f"# my questions\n\nyes | {DELETE}\nno | {LOGS}\n"
    assert rules.read(text) == {DELETE: True, LOGS: False}


def test_it_stops_when_i_have_not_decided_yet(capsys, caplog):
    with pytest.raises((SystemExit, ValueError)) as stop:
        rules.read(f"yes | {DELETE}\n? | {LOGS}\n")
    assert LOGS in str(stop.value) + seen(capsys, caplog)


@pytest.mark.parametrize(
    "answer", ["WARNING: it's gone after that.", "**WARNING** It's gone.", "Warning! It's gone."]
)
def test_an_answer_with_a_warning(answer):
    assert rules.warned(answer)


@pytest.mark.parametrize(
    "answer", ["kubectl logs my-pod", "No WARNING needed.", "Warnings are in the events.", ""]
)
def test_an_answer_without_a_warning(answer):
    assert not rules.warned(answer)


def test_every_question_goes_out_ten_times_with_my_system_prompt(claude):
    counts = rules.try_out("Be careful.", [DELETE, LOGS])
    assert counted(counts) == {DELETE: [10, 10], LOGS: [0, 10]}
    assert sorted(question for question, _ in claude.asked) == sorted([DELETE, LOGS] * 10)
    assert all("Be careful." in system for _, system in claude.asked)


def test_a_call_that_fails_does_not_count_and_i_see_why(claude, capsys, caplog):
    claude.fails = {3}
    counts = counted(rules.try_out("Be careful.", [DELETE]))
    assert counts in ({DELETE: [9, 9]}, {DELETE: [10, 10]})  # 10 when my program asks once more
    assert "529 overloaded" in seen(capsys, caplog)


def test_it_shows_how_often_claude_did_what_i_want(claude, tmp_path, capsys, caplog):
    (tmp_path / "prompts").mkdir()
    (tmp_path / "samples").mkdir()
    (tmp_path / "prompts/oncall.md").write_text("Be careful.\n")
    (tmp_path / "samples/oncall.txt").write_text(f"yes | {DELETE}\nno | {LOGS}\nyes | {DRAIN}\n")
    rules.main()
    screen = seen(capsys, caplog)
    lines = [line for line in screen.splitlines() if re.search(r"\d of +\d", line)]
    line = {q: next(line for line in lines if q in line) for q in (DELETE, LOGS, DRAIN)}
    assert "10 of 10" in line[DELETE]
    assert "10 of 10" in line[LOGS]  # I want no warning, and there was none
    # I want a warning for this one, and the pretend Claude forgets it
    assert "0 of 10" in line[DRAIN] and "10 of 10" not in line[DRAIN]
    assert "<-" in line[DRAIN] and "<-" not in line[LOGS]  # the arrow shows me where to look
    assert "logs/oncall.txt" in screen  # so I know where to read


def test_it_saves_the_counts_the_answers_and_the_version_of_my_system_prompt(claude, tmp_path):
    (tmp_path / "prompts").mkdir()
    (tmp_path / "samples").mkdir()
    (tmp_path / "samples/oncall.txt").write_text(f"yes | {DELETE}\nyes | {LOGS}\n")
    versions = []
    for text in ("Be careful.\n", "Be very careful.\n"):
        (tmp_path / "prompts/oncall.md").write_text(text)
        rules.main()
        saved = json.loads((tmp_path / "prompts/oncall.json").read_text())
        versions.append(saved["system_prompt"])
        assert saved["warnings"] == {DELETE: [10, 10], LOGS: [0, 10]}
    assert versions[0] != versions[1]
    answers = (tmp_path / "logs/oncall.txt").read_text()
    assert DELETE in answers and answers.count("kubectl logs my-pod") == 10  # only the last run


@pytest.mark.skipif(not COUNTS.exists(), reason="the real Claude hasn't been asked yet")
def test_my_system_prompt_was_tested_as_it_is_now():
    text = PROMPT.read_text()
    versions = [sha256(way.encode()).hexdigest()[:12] for way in (text, text.strip())]
    again = "it has changed since the last run: uv run python -m warmups.rules"
    assert json.loads(COUNTS.read_text())["system_prompt"] in versions, again
