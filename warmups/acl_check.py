"""Does acl() agree with data/README.md? Count every document of the corpus by its access group."""

import collections

from sourcebook.chunk import DOCS
from sourcebook.ingest import acl

doc_ids = [str(page.relative_to(DOCS).with_suffix("")) for page in DOCS.rglob("*.md")]
print(len(doc_ids), "documents:", dict(collections.Counter(acl(doc_id) for doc_id in doc_ids)))
