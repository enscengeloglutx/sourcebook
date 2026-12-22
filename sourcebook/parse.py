"""Parse one Markdown page of the corpus: its title, and clean text that keeps the headings."""

import re
import sys

FRONT = re.compile(r"---\n(.*?)\n---\n", re.S)
TAG = re.compile(r"\{\{[<%]\s*/?([\w-]+)(.*?)[>%]\}\}", re.S)  # a tag may run over two lines


def tag_text(tag: re.Match) -> str:
    """What a template tag says, in words. A tag that only lays the page out says nothing."""
    name, attrs = tag.group(1), dict(re.findall(r'(\w+)="([^"]*)"', tag.group(2)))
    if name == "feature-state":
        return "Feature state: " + " ".join(attrs.values())
    if name == "glossary_tooltip":
        return attrs.get("text") or attrs.get("term_id", "").replace("-", " ")
    if name == "heading":
        return tag.group(2).strip(' "')
    return ""


def parse(raw: str) -> tuple[str, str]:
    """Return a page's title and its clean text: the headings and the prose, without the markup."""
    front = FRONT.match(raw)
    title = re.search(r"^title: *(.+)$", front.group(1), re.M) if front else None
    text = raw[front.end() :] if front else raw
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)  # comments
    text = TAG.sub(tag_text, text)  # template tags: keep what they say
    text = re.sub(r" *\{#[\w-]+\}", "", text)  # anchors on headings
    text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", text)  # links: keep the words, drop the address
    text = text.split("\n## whatsnext")[0]  # the list of links that ends a page
    return (title.group(1).strip("\"'") if title else ""), text


if __name__ == "__main__":
    title, text = parse(open(sys.argv[1]).read())
    print(title)
    print(text)
