# Learning log

A few lines a day are plenty: what works now,
what surprised you, what broke.

## Week 1

## Week 2

## Week 3

- Day 15: I asked "What is CVE-2021-25741?", and the search by meaning found four API reference pages instead of user-namespaces. Claude said the answer wasn't there, so the mistake was in the search, not in the answer. groundtruth.retrieval shows it for free: words 3 of 5, meaning 3 of 5.
- Day 16: my chunks have up to 180 words (median 96, longest 246 with the headings, none over 300), with 30 words again at the start of the next one. Much shorter, like 60 words, and an answer of three sentences is cut into halves; much longer, and the model reads only its first 512 tokens.
- Day 17: only the search by meaning finds why my container keeps crashing and takes longer to come back (pod-lifecycle#15, 0.74), because the docs say back-off, not crashing. Only the search by words finds CVE-2021-25741 (user-namespaces#10), because the model doesn't know this number and puts an API page first.
- Day 18: I changed Maria to Joe in my team's on-call page and then deleted it, and Sourcebook still answered Joe because nobody had updated the index. One `uv run python -m sourcebook.ingest` brought it up to date (1 changed, then 1 gone, in under a second).

## Week 4

## Week 5

## Week 6

## Week 7
