"""Ingest: read pages, cut them into chunks, embed the chunks, and store them in one Chroma collection."""

import pathlib
import sys

import chromadb

from sourcebook.chunk import CHUNKS, DOCS, chunk_doc
from sourcebook.embed import embed_chunks
from sourcebook.parse import parse

STORE = CHUNKS.with_name("chroma")  # data/index/chroma: built output, ignored by git
FINANCE = "reference/setup-tools/"  # data/README.md: the documents under this folder are "finance"
FIELDS = ("doc_id", "title", "section", "source", "acl")  # stored beside every chunk


def collection() -> chromadb.Collection:
    """The one collection every chunk lives in. Its folder is made the first time this runs."""
    client = chromadb.PersistentClient(path=str(STORE))
    return client.get_or_create_collection("chunks")


def acl(doc_id: str) -> str:
    """Who may read a document. Every chunk gets a value: "public" is written down, never assumed."""
    return "finance" if doc_id.startswith(FINANCE) else "public"


def read(folders: list[str]) -> list[dict]:
    """Every chunk of every page under the folders, with the file it came from and who may read it."""
    chunks: list[dict] = []
    for page in sorted(page for folder in folders for page in pathlib.Path(folder).rglob("*.md")):
        title, text = parse(page.read_text())
        doc_id = str(page.relative_to(DOCS).with_suffix(""))
        for chunk in chunk_doc(doc_id, title, text):
            chunks.append(chunk | {"source": str(page), "acl": acl(doc_id)})
    return chunks


def ingest(folders: list[str]) -> None:
    """Make the collection hold exactly the chunks of these folders. Safe to run twice."""
    chunks = read(folders)
    texts = [chunk["text"] for chunk in chunks]
    col = collection()
    col.upsert(  # write what is new, replace what is already there
        # the page's path and the chunk's position: the same every run
        ids=[chunk["id"] for chunk in chunks],
        embeddings=embed_chunks(texts),  # your vectors, from sourcebook/embed.py
        documents=texts,
        metadatas=[{field: chunk[field] for field in FIELDS} for chunk in chunks],
    )
    # stored, but not read this run: its page was deleted, or now has fewer chunks
    stale = set(col.get(include=[])["ids"]) - {chunk["id"] for chunk in chunks}
    if stale:
        col.delete(ids=sorted(stale))
    print(
        f"{len(chunks)} chunks read, {len(stale)} stale deleted, collection.count() = {col.count()}"
    )


if __name__ == "__main__":
    ingest(sys.argv[1:])
