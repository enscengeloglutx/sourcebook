"""The pages are cut into chunks that make sense alone. No test calls Claude.

The tests run in an empty folder, so every path is relative: Path("data/kubernetes-docs").
"""

import json
import re
from pathlib import Path

import pytest

from sourcebook import chunks
from sourcebook.chunks import chunks_of

PAGE = """---
title: Secrets
weight: 30
---
<!-- a note for the authors -->

A Secret holds a {{< glossary_tooltip text="password" term_id="password" >}}.

## Limits

#### Size limit

One Secret holds 1 MiB. [Read more](/docs/limits/).

```shell
# not a heading
kubectl get secrets
```

## Alternatives

Use a file.
"""
SENTENCES = [f"This sentence says something important about node-{n}." for n in range(1, 301)]
LONG = "# Nodes\n\n" + "\n\n".join(" ".join(SENTENCES[n : n + 5]) for n in range(0, 300, 5))


def texts(raw, page="concepts/secret"):
    return [chunk["text"] for chunk in chunks_of(page, raw)]


def only(found, words):
    those = [text for text in found if words in text]
    assert len(those) == 1, f"{len(those)} chunks have {words!r} in them, and it should be one"
    return those[0]


def test_each_heading_has_its_own_chunk():
    size = only(texts(PAGE), "1 MiB")
    assert "holds a password" not in size and "Use a file" not in size


def test_a_chunk_says_where_it_is_from():
    size = only(texts(PAGE), "1 MiB")
    first = size[: size.index("One Secret holds")]
    places = [first.find(name) for name in ("Secrets", "Limits", "Size limit")]
    assert -1 not in places, f"the title and all the headings belong in front, and I see {first!r}"
    assert places == sorted(places)  # the title, then the headings above it
    assert "Limits" not in only(texts(PAGE), "Use a file")  # that part is over


def test_every_piece_of_a_long_part_says_where_it_is_from():
    for text in texts(LONG):
        assert "Nodes" in text[: text.index("node-")], "not only the first piece"


def test_the_beginning_before_the_first_heading_is_there():
    assert "Secrets" in only(texts(PAGE), "holds a password")


def test_a_page_without_a_title_uses_its_name():
    raw = "### Options\n\n--previous shows the logs of the container before.\n"
    for page in ("reference/kubectl/kubectl_logs", "reference/kubectl/kubectl_logs/_index"):
        [one] = texts(raw, page)
        first = one[: one.index("--previous")]
        assert re.search(r"kubectl[ _]logs.*Options", first, re.DOTALL), "options of which command?"


def test_code_stays_together():
    size = only(texts(PAGE), "1 MiB")
    assert "# not a heading\nkubectl get secrets" in size


def test_code_on_a_single_line_opens_no_block():
    raw = "# Pods\n\n## List\n\n```kubectl get pods```\n\n## Delete\n\nThis one deletes it.\n"
    text = only(texts(raw), "This one deletes it")
    assert "Delete" in text[: text.index("This one")], "the heading after the code is gone"


def test_only_what_a_person_reads():
    everything = "\n".join(texts(PAGE))
    for gone in ("weight: 30", "a note for the authors", "glossary_tooltip", "/docs/limits/"):
        assert gone not in everything


def test_every_chunk_has_an_id_of_its_own_and_its_page():
    found = chunks_of("concepts/secret", PAGE)
    ids = [chunk["id"] for chunk in found]
    assert len(set(ids)) == len(ids) and {chunk["page"] for chunk in found} == {"concepts/secret"}
    assert ids == [chunk["id"] for chunk in chunks_of("concepts/secret", PAGE)]  # always the same
    other = [chunk["id"] for chunk in chunks_of("concepts/nodes", PAGE)]
    assert not set(ids) & set(other), "another page needs other ids: put its name into them"


def test_a_long_part_is_cut_again():
    found = texts(LONG)
    assert 2 < len(found) < 400
    longest = max(len(text.split()) for text in found)
    assert longest < 700, "too long for tomorrow's search model: look at MOST in chunks.py"
    everything = " ".join(" ".join(found).split())
    assert not [one for one in SENTENCES if one not in everything], (
        "every sentence is whole in a chunk"
    )
    ends = [text.rstrip()[-30:] for text in found]
    assert all(end.endswith(".") for end in ends), "cut between two paragraphs"


def test_the_end_of_a_chunk_comes_again_in_the_next_one():
    found = texts(LONG)
    nodes = [set(re.findall(r"node-\d+", text)) for text in found]
    shared = [bool(one & two) for one, two in zip(nodes, nodes[1:])]
    if chunks.AGAIN:
        assert any(shared), "the last words of a chunk come again in the next one"


def test_a_huge_paragraph_is_cut_too():
    found = texts("# A table\n\n" + " ".join(f"cell-{n}" for n in range(5000)))
    assert len(found) > 2 and max(len(text.split()) for text in found) < 700
    assert {f"cell-{n}" for n in range(5000)} <= set(" ".join(found).split()), "nothing is lost"


def test_an_empty_page_has_no_chunks():
    assert not [text for text in texts("---\ntitle: Nothing\n---\n") if text.strip() in ("", ">")]


@pytest.fixture
def docs(monkeypatch, tmp_path):
    absolute = [n for n, v in vars(chunks).items() if isinstance(v, Path) and v.is_absolute()]
    assert not absolute, (
        f"{absolute[0]}: write Path('data/...'), or the tests change your real files"
    )
    folder = tmp_path / "data/kubernetes-docs/concepts"
    folder.mkdir(parents=True)
    (folder / "secret.md").write_text(PAGE)
    (folder / "nodes.md").write_text(LONG)
    monkeypatch.chdir(tmp_path)
    return tmp_path


def test_all_pages_go_into_one_file(docs, capsys):
    chunks.main()
    lines = (docs / "data/index/chunks.jsonl").read_text().splitlines()
    found = [json.loads(line) for line in lines]
    assert {chunk["page"] for chunk in found} == {"concepts/secret", "concepts/nodes"}
    assert chunks_of("concepts/secret", PAGE)[-1] in found
    assert str(len(found)) in capsys.readouterr().out
