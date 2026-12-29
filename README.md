# Sourcebook

Your project for the next 45 days. When it's done, you can ask it a question
about 1,700 pages of documentation, and it answers and names the pages the
answer comes from. Right now it's mostly empty folders.

## Start

```bash
uv sync
uv run pytest
```

The first line installs everything the project needs, Python included. The
second runs eleven tests, and they should all be green.

What to do next is on the page for Day 1 of [the course](https://pixiolab.com).

## What goes where

| Folder | When | What it does |
|---|---|---|
| `llm/`, `prompts/` | Weeks 1 and 2 | talks to a model, and copes when the model doesn't answer |
| `sourcebook/` | Week 3 | finds the right page and answers from it |
| `sourcebook/agent/` | Week 4 | searches again when one search isn't enough |
| `groundtruth/` | Week 5 | measures how often all of this is right |
| `.github/` | now, and Week 6 | runs the tests on every push, and later stops a change that makes things worse |

`LEARNING.md` is your notebook. `CHANGELOG.md` gets a few lines at the end of a
week. Some of the folders don't exist yet: you make them when their week comes.

## Commands you'll use a lot

| Command | What it does |
|---|---|
| `uv run start 2` | brings the files for that day. The number is the day |
| `uv run check 2` | does that day's work do what it should? |
| `uv run ours 2` | you're stuck: brings our finished files for that day, and keeps yours beside them |
| `uv run pytest` | your tests |
| `uv run ruff check .` | finds unused imports and other small slips |
| `uv add NAME` | adds a package |

## Working with AI

Use an assistant as much as you like. The one rule: own every line. If you
can't explain it, it isn't yours yet.

## License

MIT. Your code is yours, so put your own name into `LICENSE`.
Texts by other people keep their own license. The README in their folder names it.
