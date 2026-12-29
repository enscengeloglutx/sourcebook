"""Search by meaning. The model is played here, so nothing is downloaded, and no test calls Claude.

My pretend model knows four topics. Each text gets one number for each topic, and an ID like
CVE-2021-25741 means nothing to it, as in real life.
"""

import importlib
import re
import runpy
import sys
from types import SimpleNamespace

import numpy as np
import pytest
from chromadb.api.shared_system_client import SharedSystemClient

TOPICS = [
    {"crash", "crashes", "crashing", "fails", "restart", "restarts", "delay", "longer"},
    {"password", "secret", "secrets", "hide", "confidential"},
    {"node", "nodes", "machine", "machines"},
    {"money", "price", "cost"},
]
PAGES = {
    "pods": "# Pod Lifecycle\n\nThe kubelet restarts it after a delay of 10 s, then 20 s, then 40 s.",
    "homes": "# Homes\n\nMy container is my castle, and it keeps the rain out.",
    "secrets": "# Secrets\n\nPut confidential data here.",
    "security": "# Security\n\nThis one repairs CVE-2021-25741.",
    "nodes": "# Nodes\n\nTwo machines are better than one.",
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
    """Five pages in the index, and the pretend model."""
    app = SimpleNamespace(asked=[])
    monkeypatch.chdir(tmp_path)
    for name in [name for name in sys.modules if name.split(".")[0] == "sourcebook"]:
        monkeypatch.delitem(sys.modules, name)  # every test begins with fresh files, yours too
    SharedSystemClient.clear_system_cache()  # or the database is the one of the test before
    folder = tmp_path / "data/kubernetes-docs"
    folder.mkdir(parents=True)
    for name, text in PAGES.items():
        (folder / f"{name}.md").write_text(text)
    embed = importlib.reload(importlib.import_module("sourcebook.embed"))

    def played(texts):
        app.asked += list(texts)
        return pretend(texts)

    monkeypatch.setattr(embed, "embed", played)
    importlib.reload(importlib.import_module("sourcebook.ingest")).main()
    app.search = importlib.reload(importlib.import_module("sourcebook.search"))
    app.asked.clear()
    return app


def names(found):
    return [one["page"] for one in found]


QUESTION = "My container keeps crashing"


def test_it_finds_a_chunk_that_says_it_in_other_words(app):
    assert names(app.search.by_meaning(QUESTION))[0] == "pods"
    assert names(app.search.by_words(QUESTION))[0] == "homes"  # the same words, and no answer


def test_it_loses_an_id_that_the_words_find(app):
    question = "What is CVE-2021-25741?"
    assert names(app.search.by_words(question))[0] == "security"


def test_the_best_one_comes_first(app):
    found = app.search.by_meaning("How do I hide a password?", 3)
    assert len(found) == 3, "k=3 asks for three chunks"
    assert names(found)[0] == "secrets", "the most similar chunk comes first"
    assert found[0]["id"] and "confidential" in found[0]["text"]


def test_the_score_is_the_similarity(app):
    question = "How do I hide a password?"
    found = app.search.by_meaning(question, 3)
    scores = [one["score"] for one in found]
    assert scores == sorted(scores, reverse=True), "from the best one to the worst one"
    right = [
        float(a @ b) for a, b in zip(pretend([question] * 3), pretend([f["text"] for f in found]))
    ]
    assert scores == pytest.approx(right, abs=0.01), "1 minus the cosine distance"


def test_only_the_question_is_embedded(app):
    app.search.by_meaning(QUESTION)
    app.search.by_meaning("How do I hide a password?")
    assert len(app.asked) == 2, "one text for each question, and not all the chunks again"
    assert QUESTION in app.asked[0]  # some models want a sentence in front of it, and that's fine


def test_sourcebook_finds_it_now(app):
    assert "pods" in names(app.search.search(QUESTION, 2)), "search has to look for the meaning"
    first = {name: names(app.search.SEARCHES[name](QUESTION))[0] for name in ("words", "meaning")}
    assert first["words"] == "homes" and first["meaning"] == "pods", "SEARCHES: two searches"


def test_you_see_both_lists(app, monkeypatch, capsys):
    monkeypatch.setattr("sys.argv", ["search", QUESTION])
    monkeypatch.delitem(sys.modules, "sourcebook.search")
    runpy.run_module("sourcebook.search", run_name="__main__")
    assert capsys.readouterr().out.count("homes#") >= 2, "once by words, and once by meaning"
