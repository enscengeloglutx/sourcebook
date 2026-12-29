"""Keeps the index up to date: what's new comes in, what's changed is replaced, what's gone goes.

uv run python -m sourcebook.ingest
"""

import hashlib
import sys
import time
from functools import cache
from pathlib import Path

import chromadb

import sourcebook.chunks
import sourcebook.clean
import sourcebook.embed
from sourcebook.chunks import DOCS, chunks_of

TEAM = Path("data/team")  # only for my team, and it may be missing
STORE = Path("data/index/chroma")  # built output: git ignores data/index/
EVERY = 20  # pages between two upserts, so that a run that breaks off can go on later
CAREFUL = {
    "hnsw": {"space": "cosine", "ef_construction": 200, "ef_search": 200, "max_neighbors": 32}
}


@cache
def index() -> chromadb.Collection:
    """The collection "chunks", always the same one. The numbers come from embed(), not from Chroma."""
    client = chromadb.PersistentClient(
        path=str(STORE), settings=chromadb.Settings(anonymized_telemetry=False)
    )
    return client.get_or_create_collection("chunks", embedding_function=None, configuration=CAREFUL)


@cache
def code() -> bytes:
    """My files that cut and clean. When one of them changes, every page counts as changed."""
    return b"".join(Path(m.__file__).read_bytes() for m in (sourcebook.chunks, sourcebook.clean))


def version(raw: str, who: str) -> str:
    """A short hash of the page's text, of who may read it, of the model, and of my code."""
    parts = [raw.encode(), who.encode(), sourcebook.embed.MODEL.encode(), code()]
    return hashlib.sha256(b"\0".join(parts)).hexdigest()[:16]


def pages() -> dict[str, tuple[str, str]]:
    """Every page as it is now: its name -> (its text, who may read it)."""
    found = {}
    for folder, who, before in ((DOCS, "everybody", ""), (TEAM, "team", "team/")):
        if folder.is_dir():
            for file in sorted(folder.rglob("*.md")):
                name = before + str(file.relative_to(folder).with_suffix(""))
                found[name] = (file.read_text(), who)
    return found


def stored() -> dict[str, str]:
    """What the index holds now: each page's name -> its version."""
    metadatas = index().get(include=["metadatas"])["metadatas"]
    return {one["page"]: one["version"] for one in metadatas}


def store(batch: list[tuple[str, list[dict], str, str]]) -> None:
    """The old chunks of these pages go first, because a page may be shorter now. Then the new ones."""
    index().delete(where={"page": {"$in": [name for name, *_ in batch]}})
    found = [(chunk, who, ver) for _, chunks, who, ver in batch for chunk in chunks]
    if not found:
        return
    numbers = sourcebook.embed.embed([chunk["text"] for chunk, _, _ in found])
    index().upsert(
        ids=[chunk["id"] for chunk, _, _ in found],
        documents=[chunk["text"] for chunk, _, _ in found],
        embeddings=numbers,
        metadatas=[
            {"page": chunk["page"], "for": who, "version": ver} for chunk, who, ver in found
        ],
    )


def main() -> None:
    start = time.time()
    now, before = pages(), stored()
    todo = {
        name: (raw, who)
        for name, (raw, who) in now.items()
        if before.get(name) != version(raw, who)
    }
    new = changed = done = 0
    gone = [name for name in before if name not in now]
    batch = []
    for name, (raw, who) in todo.items():
        chunks = chunks_of(name, raw)
        # only a title: it doesn't count as new, and if it had text before, it's gone
        if not chunks:
            gone += [name] if name in before else []
        else:
            new, changed = (new, changed + 1) if name in before else (new + 1, changed)
            batch.append((name, chunks, who, version(raw, who)))
        done += 1
        if batch and (len(batch) == EVERY or done == len(todo)):
            store(batch)
            batch = []
        print(f"\r{done:,} of {len(todo):,} pages", end="", flush=True)
    if gone:
        index().delete(where={"page": {"$in": gone}})
    same = len(now) - len(todo)
    print(f"\r{new:,} new, {changed:,} changed, {len(gone):,} gone, {same:,} as before")
    print(f"{time.time() - start:.1f} seconds, {index().count():,} chunks in the index")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit("\nStopped. The next run goes on from here.")
