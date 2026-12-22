"""An experiment, not a tool: the question embedded with a different model than the chunks were."""

import json
import sys

import numpy as np
from sentence_transformers import SentenceTransformer

from sourcebook.chunk import CHUNKS
from sourcebook.embed import VECTORS

other = SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2")  # also 384 numbers a text
chunks = [json.loads(line) for line in CHUNKS.open()]
scores = np.load(VECTORS) @ other.encode(sys.argv[1], normalize_embeddings=True)
for i in np.argsort(-scores)[:3]:
    print(f"{scores[i]:.3f}  {chunks[i]['id']}  {chunks[i]['section'] or chunks[i]['title']}")
