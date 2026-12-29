"""Turns a text into 384 numbers. Texts that mean nearly the same get nearly the same numbers.

uv run python -m sourcebook.embed (all my chunks. This takes some minutes)
uv run python -m sourcebook.embed "a dog" "a puppy" (how similar are these two texts?)
"""

import hashlib
import json
import os
import sys
import time
from functools import cache
from pathlib import Path

import numpy as np

from sourcebook.chunks import CHUNKS

MODEL = "BAAI/bge-small-en-v1.5"  # 64 MB. It runs on this computer, and reads at most 512 tokens
VECTORS, DOWNLOADS = Path("data/index/vectors.npz"), Path("data/cache")
PART = Path("data/index/vectors-part.npz")  # what the long run has done so far


@cache
def model():
    os.environ.setdefault(
        "HF_HUB_VERBOSITY", "error"
    )  # no advice about an account, we don't need one
    from fastembed import TextEmbedding  # it takes a moment, so only when somebody needs it

    return TextEmbedding(MODEL, cache_dir=str(DOWNLOADS))


@cache
def known() -> dict[str, np.ndarray]:
    """What the long run of Day 17 has done already, so that nobody has to wait for it twice."""
    if not VECTORS.exists() or not CHUNKS.exists():
        return {}
    saved = np.load(VECTORS)
    if str(saved["version"]) != version():
        return {}
    texts = [json.loads(line)["text"] for line in CHUNKS.read_text().splitlines()]
    return dict(zip(texts, saved["vectors"]))


def embed(texts: list[str]) -> np.ndarray:
    """One row of 384 numbers for each text. Every row has the length 1."""
    new = [text for text in dict.fromkeys(texts) if text not in known()]
    rows = dict(zip(new, model().embed(new, batch_size=32))) if new else {}
    return np.array([known()[t] if t in known() else rows[t] for t in texts], dtype=np.float32)


def version() -> str:
    """Changes as soon as a single letter in my chunks changes."""
    return hashlib.sha256(CHUNKS.read_bytes()).hexdigest()


def vectors() -> np.ndarray:
    """The numbers of all my chunks, in the same order as in data/index/chunks.jsonl."""
    saved = np.load(VECTORS) if VECTORS.exists() else {"version": ""}
    if str(saved["version"]) != version():
        sys.exit("Your chunks have no numbers yet, or old ones: uv run python -m sourcebook.embed")
    return saved["vectors"]


def save(done: list[np.ndarray]) -> None:
    half = PART.with_name("vectors-half.npz")
    np.savez(half, vectors=np.concatenate(done), version=version())
    half.replace(PART)  # a stop in the middle of saving does no harm


def main() -> None:
    if len(sys.argv) == 3:
        one, two = embed(sys.argv[1:])
        print(f"{one @ two:.2f}")  # both have the length 1, so this is the cosine similarity
        return
    texts = [json.loads(line)["text"] for line in CHUNKS.read_text().splitlines()]
    part = np.load(PART) if PART.exists() else {"version": ""}
    done = [part["vectors"]] if str(part["version"]) == version() else []
    ready = before = sum(map(len, done))
    start = time.time()
    while ready < len(texts):
        done.append(embed(texts[ready : ready + 512]))
        save(done)  # so when somebody stops the run, the next one goes on from here
        ready += len(done[-1])
        left = (time.time() - start) / (ready - before) * (len(texts) - ready) / 60
        print(
            f"\r{ready:,} of {len(texts):,} chunks, {left:.0f} minutes left   ", end="", flush=True
        )
    PART.replace(VECTORS)
    print(f"\nAll of them are in {VECTORS}.")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit("\nStopped. The next start goes on from here.")
