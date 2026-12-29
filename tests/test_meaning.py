"""Search by meaning. The model is played here, so nothing is downloaded, and no test calls Claude.

My pretend model knows four topics. Each text gets one number for each topic, and an ID like
CVE-2021-25741 means nothing to it, as in real life.
"""

import importlib
import json
import re
import runpy
import sys
from types import SimpleNamespace

import numpy as np
import pytest

TOPICS = [
    {"crash", "crashes", "crashing", "fails", "restart", "restarts", "delay", "longer"},
    {"password", "secret", "secrets", "hide", "confidential"},
    {"node", "nodes", "machine", "machines"},
    {"money", "price", "cost"},
]
CHUNKS = {
    "pods#0": "Pod Lifecycle\n\nThe kubelet restarts it after a delay of 10 s, then 20 s, then 40 s.",
    "pods#1": "Pod Lifecycle\n\nMy container is my castle, and it keeps the rain out.",
    "secrets#0": "Secrets\n\nPut confidential data here.",
    "security#0": "Security\n\nThis one repairs CVE-2021-25741.",
    "nodes#0": "Nodes\n\nTwo machines are better than one.",
}


def pretend(texts):
    rows = []
    for text in texts:
        words = re.findall(r"[a-z]+", text.lower())
        row = np.zeros(384, dtype=np.float32)
        row[: len(TOPICS)] = [sum(word in topic for word in words) for topic in TOPICS]
        row[len(TOPICS)] = 0.1  # a text without a topic
        rows.append(row / np.linalg.norm(row))
    return np.array(rows)


@pytest.fixture
def app(monkeypatch, tmp_path):
    """Five chunks with their numbers, and the pretend model."""
    app = SimpleNamespace(asked=[])
    monkeypatch.chdir(tmp_path)
    (tmp_path / "data/index").mkdir(parents=True)
    lines = [{"id": n, "page": n.split("#")[0], "text": text} for n, text in CHUNKS.items()]
    text = "".join(json.dumps(line) + "\n" for line in lines)
    (tmp_path / "data/index/chunks.jsonl").write_text(text)
    for name in [name for name in sys.modules if name.split(".")[0] == "sourcebook"]:
        monkeypatch.delitem(sys.modules, name)  # every test begins with fresh files, yours too
    embed = importlib.import_module("sourcebook.embed")

    def played(texts):
        app.asked += list(texts)
        return pretend(texts)

    monkeypatch.setattr(embed, "embed", played)
    monkeypatch.setattr("sys.argv", ["embed"])
    embed.main()
    app.embed, app.search = embed, importlib.import_module("sourcebook.search")
    app.asked.clear()
    return app


def ids(found):
    return [one["id"] for one in found]


QUESTION = "My container keeps crashing"


def test_it_finds_a_chunk_that_says_it_in_other_words(app):
    assert ids(app.search.by_meaning(QUESTION))[0] == "pods#0"
    assert ids(app.search.by_words(QUESTION))[0] == "pods#1"  # the same words, and no answer


def test_it_loses_an_id_that_the_words_find(app):
    question = "What is CVE-2021-25741?"
    assert ids(app.search.by_words(question))[0] == "security#0"


def test_the_best_one_comes_first(app):
    found = app.search.by_meaning("How do I hide a password?", 3)
    assert len(found) == 3, "k=3 asks for three chunks"
    assert ids(found)[0] == "secrets#0", "the most similar chunk comes first"
    assert found[0]["page"] == "secrets" and "confidential" in found[0]["text"]


def test_the_score_is_the_similarity(app):
    scores = [one["score"] for one in app.search.by_meaning("How do I hide a password?", 3)]
    assert scores == sorted(scores, reverse=True), "from the best one to the worst one"
    assert 0.9 < scores[0] <= 1.001, "cosine similarity: 1 is the most"


def test_only_the_question_is_embedded(app):
    app.search.by_meaning(QUESTION)
    app.search.by_meaning("How do I hide a password?")
    assert len(app.asked) == 2, "one text for each question, and not all the chunks again"
    assert QUESTION in app.asked[0]  # some models want a sentence in front of it, and that's fine


def test_sourcebook_finds_it_now(app):
    assert ids(app.search.search(QUESTION))[0] == "pods#0", "search is by_meaning from today on"
    first = {name: ids(ask(QUESTION))[0] for name, ask in app.search.SEARCHES.items()}
    assert first["words"] == "pods#1" and first["meaning"] == "pods#0", "SEARCHES: two searches"


def test_you_see_both_lists(app, monkeypatch, capsys):
    monkeypatch.setattr("sys.argv", ["search", QUESTION])
    monkeypatch.delitem(sys.modules, "sourcebook.search")
    runpy.run_module("sourcebook.search", run_name="__main__")
    assert capsys.readouterr().out.count("pods#1") >= 2, "once by words, and once by meaning"


def test_old_numbers_are_noticed(app, tmp_path):
    file = tmp_path / "data/index/chunks.jsonl"
    file.write_text(file.read_text().replace("castle", "house"))
    with pytest.raises(SystemExit, match="sourcebook.embed"):
        app.embed.vectors()
