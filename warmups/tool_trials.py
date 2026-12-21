"""Day 11: does the model call the tool when it should, and only then? Five runs per email.

uv run python -m warmups.tool_trials
"""

from warmups.tool_call import EMAILS, ask

RUNS = 5


def main() -> None:
    lines = []
    for name, text in EMAILS.items():
        calls = sum(len(ask(text)) > 2 for _ in range(RUNS))  # more than a question and an answer
        lines.append(f"{name:<16}tool called {calls}/{RUNS}")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
