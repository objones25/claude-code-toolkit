"""A local stand-in for the signup site, so tests can count real submissions.

Run it by hand with: python3 fake_site.py [PORT]
"""
from __future__ import annotations

import contextlib
import html
import sys
import threading
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs

FORM = Path(__file__).with_name("fixtures") / "form.html"
SIGN_IN = "<!doctype html><title>Sign in</title><form id='sign-in'><input type='password'></form>"


class FakeSite(ThreadingHTTPServer):
    def __init__(self, port: int = 0) -> None:
        super().__init__(("127.0.0.1", port), _Handler)
        self.url = f"http://127.0.0.1:{self.server_port}"
        self.submissions: list[dict[str, str]] = []
        self.signed_in = True
        self.email_field = "email"


class _Handler(BaseHTTPRequestHandler):
    @property
    def site(self) -> FakeSite:
        assert isinstance(self.server, FakeSite)
        return self.server

    def do_GET(self) -> None:
        if not self.site.signed_in:
            self._send(SIGN_IN)
        elif self.path == "/signup":
            self._send(FORM.read_text(encoding="utf-8").replace("EMAIL_FIELD", self.site.email_field))
        elif self.path == "/signups":
            rows = "".join(f"<li class='signup'>{html.escape(item['email'])}</li>" for item in self.site.submissions)
            self._send(f"<!doctype html><title>Signups</title><ul id='signups'>{rows}</ul>")
        else:
            self._send("not found", 404)

    def do_POST(self) -> None:
        body = self.rfile.read(int(self.headers["Content-Length"])).decode()
        self.site.submissions.append({key: values[0] for key, values in parse_qs(body).items()})
        self._send("<!doctype html><title>Done</title><p id='confirmation'>You are signed up</p>")

    def _send(self, body: str, status: int = 200) -> None:
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(body.encode())

    def log_message(self, format: str, *args: object) -> None:
        pass


@contextlib.contextmanager
def serve(port: int = 0) -> Iterator[FakeSite]:
    site = FakeSite(port)
    threading.Thread(target=site.serve_forever, args=(0.02,), daemon=True).start()
    try:
        yield site
    finally:
        site.shutdown()
        site.server_close()


if __name__ == "__main__":
    fake = FakeSite(int(sys.argv[1]) if len(sys.argv) > 1 else 8765)
    print(f"serving {fake.url}/signup", file=sys.stderr)
    fake.serve_forever()
