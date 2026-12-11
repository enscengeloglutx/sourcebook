# Learning log

One entry per week, written before you tag. Keep it short and specific: it
feeds your Day 43 README and the stories you tell in interviews.

- **What I built:** what runs now that didn't last week.
- **One decision + evidence:** the options, your choice, and the number or
  observation behind it.
- **One thing that broke:** what failed, how you found it, and the fix (or why
  it's still open).

Notes the days ask for, such as the Day 2 token table or the Day 4 sentences
on attention, go under that week's three lines.

## Week 1 · v0.1 · How LLMs work, and your first call

**What I built:** Repo set up with uv; tests and lint pass; the API key loads from .env. An
`llm/` client that logs every call to JSONL, strict `max_tokens`, one-line API errors, and
controlled experiments in `EXPERIMENTS.md`.

**One decision + evidence:** API key instead of identity federation, because the code runs on my laptop

**One thing that broke:** Key loaded: False, because I passed the key's value instead of the name ANTHROPIC_API_KEY. I fixed it and rotated the exposed key.

### Day 2 · Tokens

Counted with Anthropic's token counter (`messages.count_tokens`, model `claude-haiku-5-5`),
since that's the provider I'm budgeting for.

| Text | Characters | Tokens | Characters per token |
|---|---:|---:|---:|
| English paragraph (README intro) | 329 | 121 | 2.7 |
| Python function (`files_at_tag` + helpers in `scripts/precheck.py`, 24 lines) | 1,119 | 467 | 2.4 |
| Turkish translation of the same paragraph | 320 | 167 | 1.9 |

Awkward strings:

| String | Characters | Tokens | Note |
|---|---:|---:|---|
| UUID `3f2b8c1e-9a4d-4e7b-b2c6-0d81f5a9e3c7` | 36 | 35 | almost one token per character: IDs are expensive and fragile |
| 20-digit number | 20 | 7 | split into chunks, so the model never "sees" single digits |
| `E-404` | 5 | 3 | |
| `strawberry` | 10 | 4 | the model gets 4 token IDs, not 10 letters, so counting r's is a guess |
| `s t r a w b e r r y` | 19 | 10 | spelling it out puts each letter in the input |

What surprised me: Turkish costs about 40% more tokens than English for the same meaning, and
Claude's counts are higher than the course's OpenAI numbers (English 2.7 chars/token here vs ~4–5
there), so one tokenizer's numbers aren't universal.

Why long chats cost more per turn: the model has no memory, so every request re-sends the whole
conversation so far. At ~200 tokens per exchange, request 10 carries ~1,800 tokens of history
before my new message, so each turn costs more than the last.

### Day 6 · First calls, a logged client, readable errors

`llm/client.py` is now the only place that calls the API; every call appends one JSON row
(timestamp, model, stop reason, input/output tokens, latency) to `logs/calls.jsonl`.

**Decision: strict `max_tokens` by default (raise `TruncatedError`, opt out with
`allow_truncated=True`).** Options were raise, return text + stop reason, or strict with a switch.
Evidence: with `max_tokens=40` the reply ended "…including both the input it receives and the";
nothing in the text shows it's cut off, only `stop_reason: max_tokens` does. A cut-off answer that
looks complete is worse than an error, and the switch keeps the demo possible. Empty text also
raises (`EmptyAnswerError`).

Numbers from the log (Haiku, same 20-token prompt):

| Call | stop_reason | out tokens | latency |
|---|---|---:|---:|
| default | end_turn | 74–87 | 1192–1223 ms |
| max_tokens=40 | max_tokens | 40 | 737–1023 ms |
| effort low | end_turn | 79–84 | 921–1048 ms |
| temperature=0.2 | 400: "Extra inputs are not permitted" | (no row) | |

- Same prompt, different lengths (74–93 tokens across runs): the model samples.
- Same request, ~280 ms apart in latency: one number isn't a measurement; I'll need p50/p95.
- Effort low changed nothing on a two-sentence answer: there was no thinking to cut.
- A rejected call (400/401/404) writes no row: there's no stop reason or token count to log.

**What broke:** `ModuleNotFoundError: No module named 'warmups'`. I ran from the main folder
instead of the worktree; `python -m` looks in the current folder, so run from the repo root.
My own first error handler also leaked a stack trace when a 400 hit a call outside its `try`;
testing the failure path found it, and a 400 is now caught for the whole run.

### Day 7 · Experiments

**Decision: the client records each call's settings in its log row.** The Day 6 log showed
tokens and latency but not which run was which, so I couldn't build the results table from it.
`_call()` fills `settings` itself, so no caller can forget.

My guesses vs the log (details in `EXPERIMENTS.md`):
- Turn 3 of a chat: I guessed ~90 input tokens, it was 794. History is re-sent, and the
  350–400-token replies dominate it.
- Effort high: I guessed more output; 85 and 87 vs a 79–84 spread is "nothing yet" at n = 2.
- System prompt "one short sentence": I guessed shorter; the visible answer was one sentence,
  but output tokens doubled (134–176). About 120 tokens never reached the text, most likely
  hidden reasoning from the conflict with "two sentences" in the prompt (not confirmed).

**What surprised me:** output tokens aren't the text I see, and cost follows output tokens.

## Week 2 · v0.2 · Prompts, schemas and tools

**What I built:**

**One decision + evidence:**

**One thing that broke:**

### Day 8 · Prompt basics (tutorial chapters 1–3)

Three reusable rules, one per chapter, each from a prediction that turned out wrong:

1. **Structure: read the reply by block type, never `content[0]`.** Rules for the whole
   conversation go in the system prompt, turns go in `messages` as `{role, content}`. I didn't
   predict that some system prompts make this model think first: the tutorial's
   `content[0].text` crashed with `'ThinkingBlock' object has no attribute 'text'`.
2. **Clarity: say exactly the output you need, in the words a program will check.** "Act like a
   3-year-old" gave "SO big" and failed a grader looking for "soo"; naming the words passed 3/3.
   "Only the full name, no punctuation" got exactly `Michael Jordan` 3/3. Leave room in
   `max_tokens`: a 1,815-word story used 3,870 of 4,000 tokens, most of it thinking.
3. **Roles: a role gives context, so use it to pick the meaning you want.** My old prompt
   answered "temperature" as physics 6/6; the system prompt's role ("explains AI concepts to
   developers") made it the LLM setting 6/6. A role doesn't make the model smarter: the logic
   puzzle was right with or without "logic bot", and "careful math teacher" alone opened with
   the wrong verdict before correcting itself. Ask for the reasoning before the verdict.

**What else surprised me:** a grader can be wrong both ways. In exercise 3.1, an answer that
opened "Yes, the solution is correct" passed (the word "incorrect" came later), and a right
answer starting "**Incorrect.**" failed (capital I). Read the outputs, not just the score.

## Week 3 · v0.3 · RAG

**What I built:**

**One decision + evidence:**

**One thing that broke:**

## Week 4 · v0.4 · Agents

**What I built:**

**One decision + evidence:**

**One thing that broke:**

## Week 5 · v0.5 · Evaluation and ops

**What I built:**

**One decision + evidence:**

**One thing that broke:**

## Week 6 · v0.6 · Safety, ML and the ship gate

**What I built:**

**One decision + evidence:**

**One thing that broke:**
