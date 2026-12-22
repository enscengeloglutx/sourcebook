"""One record of the collection, as Chroma stores it: the first one, or the one whose id you pass."""

import sys

from sourcebook.ingest import collection

found = collection().get(
    ids=sys.argv[1:] or None, limit=1, include=["embeddings", "metadatas", "documents"]
)
vector = found["embeddings"][0]
print("id        ", found["ids"][0])
print("embedding ", len(vector), "numbers, starting", ", ".join(f"{x:.4f}" for x in vector[:4]))
print("metadata  ", found["metadatas"][0])
print("document  ", found["documents"][0])
