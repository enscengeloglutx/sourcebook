"""Sourcebook: the search finds chunks, and Claude answers from them. No test calls Claude.

The model for the meaning is played, too: here two texts are similar when they share words.

The tests run in an empty folder, so every path is relative: Path("data/kubernetes-docs").
They import sourcebook/__main__.py and groundtruth/retrieval.py, so main() only starts by itself behind
if __name__ == "__main__":
"""

import importlib
import json
import re
import sys
import zlib
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
from anthropic.resources.messages import Messages
from anthropic.types import Message

ZOO = "Every zebra sleeps in the zoo. "
PAGES = {
    "concepts/nodes": "# Nodes\n\nA node is healthy when it's ready. After 50 seconds it's unhealthy.\n",
    "concepts/pods": "# Pods\n\nA pod runs on a node. Pods come and go: pod, pod, pod, pod.\n",
    "tasks/secrets": "# Secrets\n\nKeep your PASSWORD in a Secret.\n",
    "reference/zoo": "# The zoo\n\n" + ZOO * 5_000,  # as long as a book
} | {f"reference/zoo-{n}": f"# Zoo {n}\n\n{ZOO}\n" for n in range(1, 8)}
ADDRESSES = {"concepts/nodes": "https://kubernetes.io/docs/concepts/architecture/nodes/"}
QUESTIONS = """# my questions

concepts/nodes, tasks/secrets | When is a node healthy?
concepts/nodes | Which zebra sleeps in the zoo?
"""


def only_relative_paths(module):
    """These tests run in an empty folder. A path that begins with __file__ leads out of it."""
    far = [
        n for n, value in vars(module).items() if isinstance(value, Path) and value.is_absolute()
    ]
    why = "Otherwise the tests would write over your real files."
    assert not far, f"{far[0]}: write Path('data/...'). {why}"


def pretend(texts):
    """384 numbers for each text: every word lights one of them."""
    rows = np.zeros((len(texts), 384), dtype=np.float32)
    for row, text in zip(rows, texts):
        for word in set(re.findall(r"[a-z0-9]+", text.lower())) | {"a"}:
            row[zlib.crc32(word.encode()) % 384] = 1
    return rows / np.linalg.norm(rows, axis=1, keepdims=True)


@pytest.fixture
def app(monkeypatch, tmp_path):
    """Four pages, two questions, and a Claude that remembers what it was asked."""
    app = SimpleNamespace(asked=[], results=tmp_path / "groundtruth/retrieval.json")

    def create(self, **request):
        app.asked.append(request)
        reply = {"id": "msg_1", "type": "message", "role": "assistant", "model": "claude-haiku-5-5"}
        reply |= {"content": [{"type": "text", "text": "After 50 seconds."}]}
        reply |= {"stop_reason": "end_turn", "stop_sequence": None}
        usage = {"input_tokens": 900, "output_tokens": 9}
        return Message.model_validate(reply | {"usage": usage})

    for name, text in PAGES.items():
        file = tmp_path / f"data/kubernetes-docs/{name}.md"
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(text)
    for name, text in {
        "prompts/answer.md": "Be exact.\n",
        "groundtruth/questions.txt": QUESTIONS,
        "data/addresses.json": json.dumps(ADDRESSES),
    }.items():
        (tmp_path / name).parent.mkdir(exist_ok=True)
        (tmp_path / name).write_text(text)
    monkeypatch.setattr(Messages, "create", create)
    monkeypatch.setattr(sys, "argv", ["sourcebook"])
    monkeypatch.chdir(tmp_path)
    for name in [name for name in sys.modules if name.split(".")[0] == "sourcebook"]:
        monkeypatch.delitem(sys.modules, name)  # every test begins with fresh files, yours too
    importlib.reload(importlib.import_module("sourcebook.chunks")).main()
    embed = importlib.reload(importlib.import_module("sourcebook.embed"))
    monkeypatch.setattr(embed, "embed", pretend)
    embed.main()
    for name in ("search", "main", "retrieval"):  # new for every test: they remember the pages
        module = {"main": "sourcebook.__main__", "retrieval": "groundtruth.retrieval"}
        found = importlib.import_module(module.get(name, "sourcebook.search"))
        setattr(app, name, importlib.reload(found))
        only_relative_paths(found)
    return app


def names(found):
    return [one["page"] for one in found]


def test_words_are_small_letters_and_digits(app):
    assert set(app.search.words("Is a Pod ready? A pod, or 2!")) == {
        "is",
        "a",
        "pod",
        "ready",
        "or",
        "2",
    }


def test_the_chunk_that_shares_the_most_words_wins(app):
    [best] = app.search.by_words("When is a node healthy?", 1)
    assert best["page"] == "concepts/nodes" and "50 seconds" in best["text"]
    assert names(app.search.by_words("my password", 1)) == ["tasks/secrets"]  # PASSWORD is the same


def test_a_page_does_not_win_with_one_word_said_often(app):
    assert names(app.search.by_words("Is this pod healthy when ready?", 1)) == ["concepts/nodes"]


def test_claude_gets_the_page_the_question_and_my_system_prompt(app):
    said, pages = app.main.answer("When is a node healthy?")
    assert said == "After 50 seconds." and pages[0] == "concepts/nodes"
    [request] = app.asked
    text = request["messages"][-1]["content"]
    assert "Be exact." in request["system"]
    assert text.index("After 50 seconds") < text.index("When is a node healthy?")
    before = text[: text.index("A node is healthy")]
    assert before.strip(" \n#Nodes"), (
        "show Claude where the page begins and ends: <page> and </page>"
    )


def test_a_page_as_long_as_a_book_is_cut(app):
    app.main.answer("Which zebra sleeps in the zoo?")
    sent = len(app.asked[0]["messages"][-1]["content"])
    assert sent < 150_000, "at most the first 100,000 letters of a page"


def test_it_prints_the_answer_and_where_it_is_from(app, monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["sourcebook", "When is a node healthy?"])
    app.main.main()
    screen = capsys.readouterr().out
    assert "After 50 seconds." in screen
    assert "concepts/nodes" in screen
    assert ADDRESSES["concepts/nodes"] in screen, "the addresses are in data/addresses.json"


def test_without_a_question_it_asks_nothing(app):
    with pytest.raises(SystemExit):
        app.main.main()
    assert not app.asked


def test_it_counts_for_every_search_how_often_the_right_page_was_found(app, capsys):
    app.retrieval.main()
    screen, saved = capsys.readouterr().out, json.loads(app.results.read_text())
    searches = list(saved["found"])
    assert set(searches) >= set(app.search.SEARCHES)
    assert all(f"{name} 1 of 2" in screen for name in searches)
    zebra = next(line for line in screen.splitlines() if "zebra" in line)
    assert zebra.count("<-") == screen.count("<-") == len(searches), "<- marks a wrong one"
    assert saved["of"] == 2 and saved["found"] == dict.fromkeys(searches, 1)
    assert saved["questions"] == {
        "When is a node healthy?": dict.fromkeys(searches, True),
        "Which zebra sleeps in the zoo?": dict.fromkeys(searches, False),
    }
    assert not app.asked  # Claude isn't asked, so this costs nothing
