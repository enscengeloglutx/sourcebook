"""The index follows the documents: what's new comes in, what's changed is replaced, what's gone goes.

The database is the real one, in an empty folder. The model for the numbers is played, and no test calls Claude.
"""

import importlib
import sys
from types import SimpleNamespace

import numpy as np
import pytest
from chromadb.api.shared_system_client import SharedSystemClient

NODES = "# Nodes\n\nA node is unhealthy after 40 seconds.\n"
LONG = "# Jobs\n\n" + "\n\n".join(f"## Step {n}\n\nDo number {n}." for n in range(1, 31))


@pytest.fixture
def app(monkeypatch, tmp_path):
    """Two pages for everybody, one for the team, and a list of all the texts that got numbers."""
    app = SimpleNamespace(
        embedded=[], docs=tmp_path / "data/kubernetes-docs", team=tmp_path / "data/team"
    )
    monkeypatch.chdir(tmp_path)
    for name in [name for name in sys.modules if name.split(".")[0] == "sourcebook"]:
        monkeypatch.delitem(sys.modules, name)  # every test begins with fresh files, yours too
    SharedSystemClient.clear_system_cache()  # or the database is the one of the test before
    for folder in (app.docs, app.team):
        folder.mkdir(parents=True)
    (app.docs / "nodes.md").write_text(NODES)
    (app.docs / "jobs.md").write_text(LONG)
    (app.team / "on-call.md").write_text("# On call\n\nMaria is on call this week.\n")

    def played(texts):
        app.embedded += list(texts)
        rows = np.array([[len(text) % 7 + 1, len(text) % 5 + 1, 1] + [0] * 381 for text in texts])
        return (rows / np.linalg.norm(rows, axis=1, keepdims=True)).astype(np.float32)

    embed = importlib.reload(importlib.import_module("sourcebook.embed"))
    monkeypatch.setattr(embed, "embed", played)
    app.ingest = importlib.reload(importlib.import_module("sourcebook.ingest"))
    app.search = importlib.reload(importlib.import_module("sourcebook.search"))
    app.ingest.main()
    return app


def texts(app, page):
    return app.ingest.index().get(where={"page": page}, include=["documents"])["documents"]


def test_twice_is_the_same_as_once(app):
    before, app.embedded[:] = app.ingest.index().count(), []
    app.ingest.main()
    assert app.ingest.index().count() == before, "nothing is stored twice"
    assert not app.embedded, "nothing has changed, so nothing gets new numbers"


def test_only_the_changed_page_is_done_again(app):
    app.embedded.clear()
    (app.docs / "nodes.md").write_text(NODES.replace("40", "50"))
    app.ingest.main()
    assert len(app.embedded) == 1, "only the changed page gets new numbers"
    now = texts(app, "nodes")
    assert len(now) == 1 and "50 seconds" in now[0], f"the index has {now!r}"
    app.embedded.clear()
    app.ingest.main()
    assert not app.embedded, "in the next run this page is as before"


def test_a_page_that_got_shorter_leaves_nothing_behind(app):
    assert len(texts(app, "jobs")) == 30
    (app.docs / "jobs.md").write_text("# Jobs\n\n## Step 1\n\nDo it all at once.\n")
    app.ingest.main()
    left = len(texts(app, "jobs")) - 1
    assert left == 0, f"{left} old chunks are still there: delete the page's chunks first"


def test_a_deleted_page_is_gone(app):
    (app.docs / "nodes.md").unlink()
    app.ingest.main()
    assert not texts(app, "nodes") and texts(app, "jobs")


def test_it_says_what_it_did(app, capsys):
    (app.docs / "nodes.md").unlink()
    (app.docs / "pods.md").write_text("# Pods\n\nA pod runs on a node.\n")
    capsys.readouterr()
    app.ingest.main()
    assert "1 new, 0 changed, 1 gone, 2 as before" in capsys.readouterr().out


def test_a_page_that_moves_to_the_team_is_no_longer_for_everybody(app):
    """First it was in the wrong folder. Its text stays the same, but not the people who may read it."""
    wrong = app.docs / "team/plan.md"
    wrong.parent.mkdir()
    wrong.write_text("# Plan\n\nThe plan is secret.\n")
    app.ingest.main()
    wrong.rename(app.team / "plan.md")
    app.ingest.main()
    everybody = [one["page"] for one in app.search.by_meaning("What is the plan?", 40)]
    assert "team/plan" not in everybody, "it's in data/team now, and everybody still gets it"


def test_a_page_of_the_team_is_only_for_the_team(app):
    for name, search in app.search.SEARCHES.items():
        everybody = [one["page"] for one in search("Who is on call this week?", 40)]
        team = [one["page"] for one in search("Who is on call this week?", 40, team=True)]
        if name in ("words", "meaning"):  # a search of your own may look for something else
            assert "team/on-call" in team, f"the search by {name} doesn't find it with team=True"
        assert "team/on-call" not in everybody, f"the search by {name} shows it to everybody"
        best = search("Who is on call this week?", 1)
        assert len(best) == 1, f"{name}: leave out the team first, and then take the k best"
    assert len(app.search.by_meaning("Who?", 40)) == 31, "all the others are still there"


def test_an_empty_index_says_what_to_do(app):
    for file in [*app.docs.glob("*.md"), *app.team.glob("*.md")]:
        file.unlink()
    app.ingest.main()
    for name in ("words", "meaning"):
        with pytest.raises(SystemExit, match="ingest"):
            app.search.SEARCHES[name]("Who is on call?")
