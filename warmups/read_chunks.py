"""Twenty chunks picked at random, to read before anything is built on them."""

import json
import random

from sourcebook.chunk import CHUNKS

chunks = [json.loads(line) for line in CHUNKS.open()]
random.seed(16)
for chunk in random.sample(chunks, 20):
    print(f"--- {chunk['id']} · {len(chunk['text'].split())} words")
    print(chunk["text"], end="\n\n")
