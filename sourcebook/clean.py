"""Takes out what only the website needs: settings, comments, templates and the addresses of links. What a person reads stays."""

import html
import re

VERSION = 37  # our docs are about Kubernetes 1.37
SETTINGS = re.compile(r"---\n(.*?)\n--- *(?:\n|$)", re.S)  # at the top of each page, with its title
TAGS = """a b br caption code col colgroup dd div dl dt em figure h1 h2 h3 h4 h5 h6 hr i img li ol p
pre small span strong sup table tbody td th thead tr tt u ul"""
HTML = re.compile(
    rf"(?:</?(?:{'|'.join(TAGS.split())}|B)(?=[\s/>])[^<>]*>|<label class[^<>]*>|</label>)+"
)
TEMPLATE = re.compile(r"\{\{[<%]\s*(/?)\s*([\w-]+)(.*?)[>%]\}\}", re.S)
HEADINGS = {
    "whatsnext": "What's next",
    "prerequisites": "Before you begin",
    "cleanup": "Cleaning up",
    "parentoptions": "Options inherited from parent commands",
    "seealso": "See also",
    "envvars": "Environment variables",
}


def words_of(template: re.Match) -> str:
    """{{< glossary_tooltip text="node" term_id="node" >}} says "node". Many templates say nothing."""
    end, name, rest = template[1], template[2], template[3].strip()
    values = dict(re.findall(r'(\w+)="([^"]*)"', rest))
    if end:  # {{< /note >}}
        return ""
    if name == "glossary_tooltip":
        return values.get("text") or values.get("term_id", "").replace("-", " ")
    if name == "heading":
        return HEADINGS.get(rest.strip('"'), rest.strip('"').capitalize())
    if name == "feature-state":
        return "Feature state: " + " ".join(values.values())
    if name in ("code_sample", "example"):  # the website shows the whole file here
        return f"(the file {values.get('file')})"
    if name == "tab":
        return f"{values.get('name')}:"
    if name in ("skew", "param"):  # a version of Kubernetes
        step = re.search(r"AddMinor (-?\d+)", rest)
        other = {"nextMinorVersion": 1, "prevMinorVersion": -1}.get(rest.strip('"'), 0)
        number = f"1.{VERSION + (int(step[1]) if step else other)}"
        return f"v{number}" if name == "param" else number + ".0" * ("Patch" in rest)
    return ""


def stages(settings: str) -> str:
    """The pages about feature gates say in their settings which version has what. The website shows a table."""
    lines = []
    for stage in settings.split("- stage:")[1:]:
        now, facts = stage.split()[0], dict(re.findall(r'(\w+): "?([\w.]+)"?', stage))
        until = f" until {facts['toVersion']}" if "toVersion" in facts else ""
        default = "on" if facts.get("defaultValue") == "true" else "off"
        lines.append(f"{now} since {facts.get('fromVersion')}{until}, {default} by default")
    return "\n".join(lines)


def clean(raw: str) -> tuple[str, str]:
    """The title of a page, and its text."""
    settings = SETTINGS.match(raw)
    title = re.search(r"^title: *(.+)$", settings[1], re.M) if settings else None
    text = raw[settings.end() :] if settings else raw
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    text = TEMPLATE.sub(words_of, text)
    text = re.sub(r" *\{#[\w-]+\}", "", text)  # {#names-for-links} behind a heading
    # <td>, <code> and so on, but not <your-name> in a command. Two in a row stood between two words
    text = HTML.sub(lambda tags: " " if "><" in tags[0] else "", text)
    text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", text)  # [words](address)
    text = html.unescape(text)  # &lt; means <, and &nbsp; means a space
    text = re.sub(r" *\xa0[ \xa0]*", " ", text)
    text = f"{text.strip()}\n\n{stages(settings[1]) if settings else ''}".strip()
    return title[1].strip("\"'") if title else "", text
