"""The five chunks nearest to a question, from the Chroma collection, each with its metadata."""

import sys

from sourcebook.embed import embed_query
from sourcebook.ingest import FIELDS, collection

hits = collection().query(query_embeddings=[embed_query(sys.argv[1])], n_results=5)
for chunk_id, distance, facts in zip(
    hits["ids"][0], hits["distances"][0], hits["metadatas"][0], strict=True
):
    print(f"{distance:.3f}  {chunk_id}")
    for field in FIELDS:
        print(f"         {field:8} {(facts or {}).get(field)}")
