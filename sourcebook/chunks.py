"""Cuts the docs into chunks: at the headings, and a long part once more between its paragraphs.

uv run python -m sourcebook.chunks (cuts all pages, and shows three chunks)
"""

import json
import random
import re
from pathlib import Path

from sourcebook.clean import clean

DOCS, CHUNKS = Path("data/kubernetes-docs"), Path("data/index/chunks.jsonl")
MOST = 180  # words in one chunk
AGAIN = 30  # the last words of a chunk come again at the beginning of the next one


def parts(text: str) -> list[tuple[str, str]]:
    """Each heading with the text under it: ("Conditions > Ready", "The node is healthy ...")"""
    path, found, in_code = {}, [("", [])], False
    for line in text.splitlines():
        in_code ^= bool(re.match(r"\s*```[^`]*$", line))  # ```ls``` on one line opens nothing
        heading = None if in_code else re.match(r"(#{1,6}) +(.+)", line)  # in code, # is a comment
        if heading:
            level = len(heading[1])
            above = {n: words for n, words in path.items() if n < level}
            path = above | {level: heading[2].strip()}
            found.append((" > ".join(path.values()), []))
        else:
            found[-1][1].append(line)
    return [(where, "\n".join(lines).strip()) for where, lines in found]


def cut(text: str) -> list[str]:
    """About MOST words each, and a paragraph stays whole when it can."""
    chunks, now = [], []
    for paragraph in re.split(r"\n\s*\n", text):
        words = paragraph.split(" ")  # a table can be one huge paragraph, so it's cut, too
        for some in (" ".join(words[n : n + MOST]) for n in range(0, len(words), MOST)):
            if now and len(" ".join([*now, some]).split()) > MOST:
                chunks.append("\n\n".join(now))
                now = [" ".join(chunks[-1].split()[-AGAIN:])] if AGAIN else []
            now.append(some)
    return [*chunks, "\n\n".join(now)] if text else []


def chunks_of(page: str, raw: str) -> list[dict]:
    """All chunks of one page. Title and headings stand in front, so that each one makes sense alone."""
    title, text = clean(raw)
    title = title or page.removesuffix("/_index").split("/")[-1].replace("_", " ")
    found = [(where, chunk) for where, part in parts(text) for chunk in cut(part)]
    names = [" > ".join(filter(None, [title, where])) for where, _ in found]
    texts = [f"{name}\n\n{chunk}" for name, (_, chunk) in zip(names, found)]
    return [{"id": f"{page}#{n}", "page": page, "text": text} for n, text in enumerate(texts)]


def main() -> None:
    files = sorted(DOCS.rglob("*.md"))
    names = [str(file.relative_to(DOCS).with_suffix("")) for file in files]
    found = [c for name, file in zip(names, files) for c in chunks_of(name, file.read_text())]
    CHUNKS.parent.mkdir(parents=True, exist_ok=True)
    CHUNKS.write_text("".join(json.dumps(chunk) + "\n" for chunk in found))
    for chunk in random.sample(found, min(3, len(found))):
        print(f"--- {chunk['id']}\n{chunk['text']}\n")
    print(f"{len(files):,} pages, {len(found):,} chunks in {CHUNKS}")


if __name__ == "__main__":
    main()
