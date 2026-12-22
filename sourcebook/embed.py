"""Embed chunks and questions with one local model: every vector in an index comes from here."""

import functools
import json
import time

import numpy as np
from sentence_transformers import SentenceTransformer

from sourcebook.chunk import CHUNKS

MODEL = "BAAI/bge-small-en-v1.5"  # 384 numbers a text; reads at most 512 tokens
QUERY_PREFIX = "Represent this sentence for searching relevant passages: "
VECTORS = CHUNKS.with_name("vectors.npy")


@functools.cache
def model() -> SentenceTransformer:
    return SentenceTransformer(MODEL)


def embed_chunks(texts: list[str]) -> np.ndarray:
    """One row a chunk, each of length 1, so a dot product is the cosine similarity."""
    return model().encode(texts, normalize_embeddings=True)


def embed_query(question: str) -> np.ndarray:
    """A question gets the prefix the model card asks for. A chunk never does."""
    return model().encode(QUERY_PREFIX + question, normalize_embeddings=True)


def cut_short(texts: list[str]) -> list[int]:
    """Which texts are longer than the model reads. It embeds their first tokens, with no error."""
    tokenized = model().tokenizer(texts, truncation=False, verbose=False)["input_ids"]
    return [i for i, ids in enumerate(tokenized) if len(ids) > model().max_seq_length]


if __name__ == "__main__":
    chunks = [json.loads(line) for line in CHUNKS.open()]
    texts = [chunk["text"] for chunk in chunks]
    start = time.perf_counter()
    vectors = embed_chunks(texts)
    np.save(VECTORS, vectors)
    secs = time.perf_counter() - start
    print(f"{len(chunks)} chunks -> {vectors.shape} in {secs:.1f} s, saved to {VECTORS}")
    for i in cut_short(texts):
        print(
            f"over {model().max_seq_length} tokens, so the model read only its start: {chunks[i]['id']}"
        )
