"""An experiment, not a tool: hand Chroma the question as text, and Chroma embeds it with a model of its own."""

import sys

from sourcebook.ingest import collection

hits = collection().query(
    query_texts=[sys.argv[1]], n_results=5
)  # no vector from sourcebook/embed.py
for chunk_id, distance, text in zip(
    hits["ids"][0], hits["distances"][0], hits["documents"][0], strict=True
):
    print(f"{distance:.3f}  {chunk_id}  {text.splitlines()[0][:56]}")
