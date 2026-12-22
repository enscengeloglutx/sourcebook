"""Cut parsed pages into chunks: on headings, then by paragraph, with the title and section on each."""

import json
import pathlib
import re
import sys

from sourcebook.parse import parse

DOCS = pathlib.Path("data/kubernetes-docs")
CHUNKS = pathlib.Path("data/index/chunks.jsonl")
MAX_WORDS, OVERLAP = 180, 30  # was 220, 40: two chunks ran over the embedding model's 512 tokens


def sections(text: str):
    """Yield (section path, body) for each heading's part of a page."""
    path: dict[int, str] = {}
    body: list[str] = []
    fenced = False
    for line in text.splitlines():
        fenced ^= line.lstrip().startswith("```")
        head = None if fenced else re.match(r"(#{1,6}) +(.+)", line)
        if not head:
            body.append(line)
            continue
        yield " > ".join(path.values()), "\n".join(body)
        level = len(head.group(1))
        path = {n: h for n, h in path.items() if n < level} | {level: head.group(2).strip()}
        body = []
    yield " > ".join(path.values()), "\n".join(body)


def pack(body: str) -> list[str]:
    """Pack a section's paragraphs into pieces of about MAX_WORDS, carrying the last OVERLAP words."""
    out: list[str] = []
    buf: list[str] = []
    for para in re.split(r"\n\s*\n", body.strip("\n")):
        if buf and len(" ".join(buf).split()) + len(para.split()) > MAX_WORDS:
            out.append("\n\n".join(buf))
            buf = [" ".join(out[-1].split()[-OVERLAP:])]  # the overlap
        buf.append(para)
    return out + ["\n\n".join(buf)] if body.strip() else []


def chunk_doc(doc_id: str, title: str, text: str) -> list[dict]:
    """One dict a chunk: a stable id, where it came from, and the text with title and section on top."""
    chunks: list[dict] = []
    for section, body in sections(text):
        where = f"{title} > {section}" if section else title
        for piece in pack(body):
            chunk = {"id": f"{doc_id}#{len(chunks)}", "doc_id": doc_id, "title": title}
            chunks.append(chunk | {"section": section, "text": f"{where}\n\n{piece}"})
    return chunks


if __name__ == "__main__":
    pages = sorted(page for arg in sys.argv[1:] for page in pathlib.Path(arg).rglob("*.md"))
    CHUNKS.parent.mkdir(parents=True, exist_ok=True)
    total = 0
    with CHUNKS.open("w") as out:
        for page in pages:
            title, text = parse(page.read_text())
            for chunk in chunk_doc(str(page.relative_to(DOCS).with_suffix("")), title, text):
                out.write(json.dumps(chunk, ensure_ascii=False) + "\n")
                total += 1
    print(f"{len(pages)} pages -> {total} chunks in {CHUNKS}")
