"""The three chunks closest to a question, by cosine similarity. Day 17 hands this job to a vector store."""

import json
import sys

import numpy as np

from sourcebook.chunk import CHUNKS
from sourcebook.embed import VECTORS, embed_query

chunks = [json.loads(line) for line in CHUNKS.open()]
scores = np.load(VECTORS) @ embed_query(sys.argv[1])
for i in np.argsort(-scores)[:3]:
    print(f"{scores[i]:.3f}  {chunks[i]['id']}  {chunks[i]['section'] or chunks[i]['title']}")
