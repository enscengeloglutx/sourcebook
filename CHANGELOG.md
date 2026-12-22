# Changelog

One entry per tag, newest first. Say what changed and which number it moved,
so a reviewer can see how the system grew. Copy the v0.1 block for each new tag.

## v0.2 · 2026-12-21

### Added

- `warmups/extract.py`: a command. One email in, from a file or stdin, one validated `Contact`
  out. The model may call `lookup_company` (`warmups/companies.csv`), capped at 3 rounds; no
  record means a reason on stderr and exit status 1. A phone with fewer than 7 digits becomes
  `null` (a `Contact` validator).
- `prompts/extract_contact.yaml` v11: every prompt in one versioned file, including the tool
  description and the `<email>` template.
- `llm/client.py`, hardened: its own retry loop (SDK retries off) on 408/409/429/5xx and lost
  connections, backoff with jitter or exactly `retry-after`, 20 s per try, 45 s per call.
  Every log row now has `cost_usd` and `tools_called`. Status lines go to stderr.
- `warmups/accuracy.py` with 20 hand-labeled emails (`samples/`, `warmups/labeled.jsonl`):
  a score per field, every miss printed.
- Tests: offline ones for the client, the scorer and the phone rule; six that call the model,
  skipped without an API key.
- `data/kubernetes-docs/`: the corpus, 1,726 Markdown files at commit `8a342c5`
  (CC BY 4.0), described in `data/README.md`.

### Measured

- Accuracy, n = 20 (one input is 5 points): first run (v10) name, title, email 20/20,
  company 18/20, phone 17/20. After one fix in the code, one in the customer list and three
  rules in the prompt (v11): 20/20 on all five, in two runs.
- One accuracy run: about 24 calls, 34 s, under half a cent.
- Retries: one call to an overloaded stub made 12 requests with SDK retries on, 4 with them
  off. A dead address gave up after 2 tries at 41 s, inside the 45 s budget.
- The tool: Day 11's three-sentence description cut unneeded lookups from 5/5 to 0/5, and
  cost 5% more than the one-sentence version.

### Known issues

- 20/20 is a best case: the misses were fixed while looking at the same 20 emails.
- Prompt changes are checked on 20 emails only; there is no fresh, unseen set yet.
- Nothing reads the corpus yet (Week 3).

## v0.1 · 2026-12-11

### Added

- `llm/client.py`: the only place that calls the model. `ask()` and `chat()` log every call
  to `logs/calls.jsonl` (model, settings, stop reason, input/output tokens, latency).
- Strict `max_tokens`: a cut-off reply raises `TruncatedError` unless `allow_truncated=True`;
  an empty reply raises `EmptyAnswerError`.
- `warmups/hello_llm.py`: first calls; a 400, 401 or 404 prints one line, not a stack trace.
- `warmups/experiments.py` and `EXPERIMENTS.md`: one setting changed at a time.

### Measured

- Baseline output spread: 79–84 tokens (n = 4, `claude-haiku-5-5`, one prompt).
- `max_tokens=40`: cut at 40 (n = 2). System prompt: 134–176 output tokens for a one-sentence
  answer (n = 3), most likely hidden reasoning, not confirmed.
- Effort low/high and `max_tokens=2000`: within or near the spread (n = 2 each): no effect yet.
- Three-turn chat: input 14 → 382 → 794 tokens (n = 1).
- `temperature`: rejected with a 400 (n = 2).

### Known issues

- One prompt, two runs per setting: observations, not rates.
- Nothing measures answer quality yet.
- No timeout, retries or cost per call (Week 2).
