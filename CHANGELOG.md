# Changelog

One entry per tag, newest first. Say what changed and which number it moved,
so a reviewer can see how the system grew. Copy the v0.1 block for each new tag.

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
