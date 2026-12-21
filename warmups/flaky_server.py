"""A stand-in for an API that is having a bad day: every request gets the status you ask for."""

import sys
from http.server import BaseHTTPRequestHandler, HTTPServer

STATUS = int(sys.argv[1]) if len(sys.argv) > 1 else 529  # 529: overloaded
RETRY_AFTER = sys.argv[2] if len(sys.argv) > 2 else None  # seconds, sent as a header
heard = 0


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        global heard
        heard += 1
        self.rfile.read(int(self.headers.get("content-length", 0)))
        body = b'{"type": "error", "error": {"type": "stub_error", "message": "a made-up failure"}}'
        self.send_response(STATUS)
        if RETRY_AFTER:
            self.send_header("retry-after", RETRY_AFTER)
        self.send_header("content-type", "application/json")
        self.send_header("content-length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)
        print(f"request {heard} -> {STATUS}", flush=True)

    def log_message(self, *args):  # the line above is the only log
        pass


HTTPServer(("127.0.0.1", 8765), Handler).serve_forever()
