# Experiments

Every number here is copied from `logs/calls.jsonl`, written by `llm/client.py`. Rejected
requests (400) write no log row, so they are recorded by hand.

## Week 1 · Day 7 · One setting at a time

- **Prompt (word for word):** `In two sentences, what is a context window?`
- **Model:** `claude-haiku-5-5` (from the response, not the setting) · **Date:** 2026-12-11
- **Script:** `uv run python -m warmups.experiments`: 8 settings, the whole set run twice.
- **Baseline:** `max_tokens=400`, no system prompt, default effort.
- **Spread:** the baseline ran 4 times and gave **79, 82, 82, 84** output tokens. A setting
  counts as an effect only if it lands clearly outside **79–84**. Baseline latency was
  996–1606 ms; the slowest was the first call of the run.

### Results (n = 2 per setting, 4 for the baseline)

| Setting | Stop reason | Tokens in | Tokens out | Latency (ms) | Finding |
|---|---|---:|---:|---:|---|
| baseline | end_turn | 20 | 82, 84, 82, 79 | 1606, 1343, 1088, 996 | The spread: 79–84 out. |
| `max_tokens=40` | max_tokens | 20 | 40, 40 | 714, 642 | Cut off at exactly 40, about 40 below the spread. A real effect. |
| `max_tokens=2000` | end_turn | 20 | 76, 75 | 1229, 920 | 3–4 below the spread, n = 2. Nothing yet: a higher cap can't shorten an 80-token answer. |
| system prompt `Answer in one short sentence.` | end_turn | 31 | 162, 134 | 1330, 1026 | 50–78 above the spread, a real effect, but see below: the visible answer got shorter. The system prompt adds 11 input tokens per call. |
| effort low | end_turn | 20 | 81, 79 | 855, 920 | Inside the spread. No effect on this prompt. |
| effort high | end_turn | 20 | 85, 87 | 989, 856 | 1–3 above the spread, n = 2. Nothing yet. |
| `temperature=0.2` (via `extra_body`) | 400 | | | | Rejected both times: `temperature: Extra inputs are not permitted`. The model doesn't accept the setting at all, whatever its value. |

### Which results came back longer, and why?

The system prompt run looked like "answers got longer". One follow-up call printed the text:

| Call | Tokens in | Tokens out | Visible text |
|---|---:|---:|---|
| system prompt, follow-up | 31 | 176 | One sentence, 154 characters (about 57 tokens at the 2.7 chars/token measured on Day 2) |

The visible answer got **shorter** (one sentence instead of two), but output tokens roughly
doubled. About 120 output tokens never reach the text: `ask()` keeps only text blocks, so a
hidden reasoning (thinking) block would be dropped from the text but still counted and billed.
The likely cause is the conflict between the prompt ("two sentences") and the system prompt
("one short sentence"). **Not confirmed:** the block types weren't printed. Confirming takes
one call that lists `b.type` for each content block.

### Conversation: why input grows

Three user turns, each sent with the whole history (`chat()`), `max_tokens=400`:

| Turn | User message | Stop reason | Tokens in | Tokens out | Input = |
|---|---|---|---:|---:|---|
| 1 | What is a context window? | end_turn | 14 | 357 | the question |
| 2 | Why does it have a limit? | max_tokens | 382 | 400 | 14 + 357 + about 11 |
| 3 | How do I work around it? | max_tokens | 794 | 400 | 382 + 400 + about 12 |
| **Total** | | | **1,190** | **1,157** | |

Input grew 14 → 382 → 794: the API keeps no state, so each request re-sends every earlier turn,
and the replies dominate. My guess for turn 3 was about 90; it was 794, because open questions
got 350–400-token answers. Turns 2 and 3 hit the 400 cap, so without it the growth is steeper.

### What I learned

- One number isn't a finding: 4 identical baseline runs already differ by 5 tokens.
- Output tokens are not the visible text. Cost follows output tokens, so conflicting
  instructions can double the cost of a shorter answer.
- In a chat, input cost grows with every turn, mostly from earlier replies.
- **Limits:** one prompt, two runs per setting: observations, not rates. Nothing measures
  answer quality yet.
