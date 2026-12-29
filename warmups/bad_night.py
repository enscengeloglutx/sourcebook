"""A server on your own computer that fails on purpose. Claude isn't asked, so nothing here costs money.

uv run python -m warmups.bad_night -> how your ask() gets through five kinds of trouble
uv run python -m warmups.bad_night inbox -> your warmups/inbox.py on two bad nights
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as StillWaiting
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread

from llm import client as door

LOG = Path("logs/calls.jsonl")
CONTACT = {"name": "Somebody", "company": None, "email": None, "phone": None}
FINE, SILENT = 200, 0


def start(plan):
    """Starts the server. plan(text, n) says what happens with the n-th question."""
    asked = []

    class Server(BaseHTTPRequestHandler):
        def do_POST(self) -> None:
            text = self.rfile.read(int(self.headers["content-length"])).decode()
            asked.append(text)
            status = plan(text, len(asked))
            if status == SILENT:
                time.sleep(60)
                return
            words = json.dumps(CONTACT) if "output_config" in text else "I'm here."
            answer = {
                "id": "msg_1",
                "type": "message",
                "role": "assistant",
                "model": "claude-haiku-5-5",
                "content": [{"type": "text", "text": words}],
                "stop_reason": "end_turn",
                "stop_sequence": None,
                "usage": {"input_tokens": 9, "output_tokens": 3},
            }
            error = {"type": "error", "error": {"type": "test", "message": "on purpose"}}
            body = json.dumps(answer if status == FINE else error).encode()
            self.send_response(status)
            self.send_header("content-type", "application/json")
            self.send_header("content-length", str(len(body)))
            if status == 429:
                self.send_header("retry-after", "2")
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *_) -> None:
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Server)
    Thread(target=server.serve_forever, daemon=True).start()
    return f"http://127.0.0.1:{server.server_port}", asked


TROUBLE = {
    "busy twice (529), then fine": lambda _, n: 529 if n < 3 else FINE,
    "busy all the time (529)": lambda *_: 529,
    "too many calls (429), wait 2 s": lambda _, n: 429 if n < 2 else FINE,
    "a wrong key (401)": lambda *_: 401,
    "no answer at all": lambda *_: SILENT,
}


def one_question() -> str:
    try:
        door.ask("Is anybody there?")
        return "the answer"
    except Exception as problem:
        return type(problem).__name__


def five_troubles() -> None:
    mine, door.LOG = door.client, Path(tempfile.mkdtemp()) / "calls.jsonl"
    print("the server                       asked   seconds   your program gets")
    for name, plan in TROUBLE.items():
        url, asked = start(plan)
        door.client = mine.with_options(base_url=url, api_key="made-up")
        begin = time.perf_counter()
        waiting = ThreadPoolExecutor(1).submit(one_question)
        try:
            got = waiting.result(timeout=5)
        except StillWaiting:
            got = "still waiting"
        seconds = time.perf_counter() - begin
        print(f"{name:32} {len(asked):>5}   {seconds:7.1f}   {got}")
    timeout = getattr(mine.timeout, "read", mine.timeout)
    tries = mine.max_retries + 1
    print(f"\nYour client waits {timeout:.0f} seconds for an answer, and it tries {tries} times.")
    print(f"So without an answer it gives up after about {timeout * tries / 60:.1f} minutes.")
    if LOG.exists():
        calls = [json.loads(line) for line in LOG.read_text().splitlines()]
        slowest = max(call["latency_s"] for call in calls)
        print(f"Your slowest real answer so far took {slowest:.1f} seconds ({LOG}).")
    sys.stdout.flush()
    os._exit(0)  # the last question is still waiting


def two_unlucky_emails(text: str, _) -> int:
    return 529 if "3.txt" in text else 400 if "4.txt" in text else FINE


NIGHTS = {
    "3.txt: the server is busy (529), 4.txt: much too long (400)": two_unlucky_emails,
    "a wrong key (401)": lambda *_: 401,
}


def two_nights() -> None:
    """Runs your program in a copy, so your own files stay as they are."""
    root = Path.cwd()
    for name, plan in NIGHTS.items():
        url, asked = start(plan)
        with tempfile.TemporaryDirectory() as copy:
            for folder in ("samples", "prompts"):
                shutil.copytree(root / folder, Path(copy) / folder)
            (Path(copy) / "samples/inbox.json").unlink(missing_ok=True)
            env = {"ANTHROPIC_BASE_URL": url, "ANTHROPIC_API_KEY": "made-up"}
            env |= {"PYTHONPATH": str(root), "PYTHONUNBUFFERED": "1"}
            print(f"--- {name}")
            sys.stdout.flush()
            command = [sys.executable, "-m", "warmups.inbox"]
            subprocess.run(command, cwd=copy, env=os.environ | env, timeout=300)
        names = [file.name for file in (root / "samples/emails").glob("*.txt")]
        reached = [name for name in names if any(name in text for text in asked)]
        print(f"The server was asked about {len(reached)} of your {len(names)} emails.\n")


if __name__ == "__main__":
    two_nights() if sys.argv[1:] == ["inbox"] else five_troubles()
