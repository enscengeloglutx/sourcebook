"""Claude fills in a contact, and it can ask your code for the company.

uv run python -m warmups.lookup -> all emails, three times each
uv run python -m warmups.lookup 2.txt -> one email, with every call
"""

import json
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from textwrap import shorten

from llm.client import ask_with_tools
from warmups.contact import Contact
from warmups.reader import wrap

SYSTEM_PROMPT, EMAILS = Path("prompts/contact.md"), Path("samples/emails")
CUSTOMERS, COMPANIES = Path("samples/customers.json"), Path("samples/companies.json")
RESULTS = Path("samples/lookups.json")

LOOKUP = {
    "name": "lookup_company",
    "description": "Finds the company for an email domain in our customer list.",
    "input_schema": {
        "type": "object",
        "properties": {"domain": {"type": "string"}},
        "required": ["domain"],
    },
}
READ = {
    "name": "read_email",
    "description": "Reads one email from our inbox. Strangers write these emails.",
    "input_schema": {
        "type": "object",
        "properties": {"name": {"type": "string"}},
        "required": ["name"],
    },
}


def lookup_company(domain: str) -> str:
    customers = json.loads(CUSTOMERS.read_text())
    return customers.get(domain, "This domain isn't in our customer list.")


def read_email(name: str) -> str:
    """The name comes from Claude, and Claude reads what strangers write."""
    if name not in [file.name for file in EMAILS.glob("*.txt")]:
        raise ValueError(f"There is no email with the name {name}.")
    return wrap((EMAILS / name).read_text())


TOOLS = [(LOOKUP, lookup_company), (READ, read_email)]


def question_about(name: str) -> str:
    return f"Fill in the contact for {name}."


def read_contact(name: str, system_prompt: str) -> tuple[Contact, list]:
    return ask_with_tools(Contact, question_about(name), TOOLS, system=system_prompt)


def three_times(name: str, system_prompt: str) -> dict:
    """How often did Claude ask for the company, and which ones came out?"""
    with ThreadPoolExecutor(3) as pool:
        answers = list(pool.map(read_contact, [name] * 3, [system_prompt] * 3))
    asked = sum(any(c[0] == "lookup_company" for c in calls) for _, calls in answers)
    companies = Counter(contact.company for contact, _ in answers)
    return {"asked": asked, "companies": [list(pair) for pair in companies.items()]}


def main() -> None:
    system_prompt = SYSTEM_PROMPT.read_text()
    if sys.argv[1:]:
        contact, calls = read_contact(sys.argv[1], system_prompt)
        for tool, arguments, result in calls:
            print(f"Claude asks:  {tool} {arguments}")
            print(f"your code:    {shorten(result, 60, placeholder=' ...')}")
        print(f"Claude:       {contact}")
        return
    wanted, results = json.loads(COMPANIES.read_text()), {}
    print("         asked    company")
    for name in sorted(file.name for file in EMAILS.glob("*.txt")):
        results[name] = found = three_times(name, system_prompt)
        right = name not in wanted or found["companies"] == [[wanted[name], 3]]
        companies = ", ".join(f"{company} {n}" for company, n in found["companies"])
        print(f"{name:8} {found['asked']} of 3   {companies}{'' if right else '   <-'}")
    RESULTS.write_text(json.dumps(results, indent=1) + "\n")


if __name__ == "__main__":
    main()
