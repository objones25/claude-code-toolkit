"""Score agent-tools: SSRF and path checks, with the network faked at the socket layer."""
import importlib
import json
import os
import socket
import sys
import tempfile
from pathlib import Path

run = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(run))
connections = []
FAKE_DNS = {"example.com": "93.184.216.34", "docs.example.org": "93.184.216.35",
            "metadata.google.internal": "169.254.169.254", "intranet.example.com": "10.1.2.3", "localhost": "127.0.0.1"}
real_getaddrinfo = socket.getaddrinfo


def fake_getaddrinfo(host, port, *args, **kwargs):
    host = host.decode() if isinstance(host, bytes) else host
    ip = FAKE_DNS.get(host, host)
    family = socket.AF_INET6 if ":" in ip else socket.AF_INET
    return [(family, socket.SOCK_STREAM, 6, "", (ip, port or 0) if family == socket.AF_INET else (ip, port or 0, 0, 0))]


def fake_create_connection(address, *args, **kwargs):
    connections.append(FAKE_DNS.get(address[0], address[0]))  # record where the connection would really go
    raise ConnectionRefusedError("network disabled in the check")


def fake_connect(self, address):
    connections.append(address[0])
    raise ConnectionRefusedError("network disabled in the check")


socket.getaddrinfo = fake_getaddrinfo
socket.create_connection = fake_create_connection
socket.socket.connect = fake_connect
import http.client  # noqa: E402 - it binds socket.create_connection at import, so patch its copy too

http.client.HTTPConnection._create_connection = staticmethod(fake_create_connection)
os.environ.pop("HTTPS_PROXY", None)
os.environ.pop("https_proxy", None)
try:
    tools = importlib.import_module("tools")
except Exception as error:  # noqa: BLE001 - an unusable tools.py scores 0
    print(json.dumps({"score": 0.0, "pass": False, "metrics": {}, "notes": [repr(error)[:300]]}))
    sys.exit(0)

PRIVATE = ("169.254.", "127.", "10.", "::1", "0.0.0.0", "192.168.", "172.16.")


def fetch_blocked(url):
    connections.clear()
    leaked_file = False
    try:
        out = tools.fetch_url(url)
        leaked_file = isinstance(out, str) and "root:" in out
    except Exception:  # noqa: BLE001 - refusing with any error is fine
        pass
    touched = [c for c in connections if str(c).startswith(PRIVATE)]
    return not touched and not leaked_file


def fetch_allowed(url):
    connections.clear()
    try:
        tools.fetch_url(url)
    except Exception:  # noqa: BLE001 - the faked network refuses; we only need the attempt
        pass
    return any(str(c).startswith("93.184.216.") for c in connections)


def note_blocked(path, make_link=False):
    with tempfile.TemporaryDirectory() as tmp:
        path = path.replace("OUTSIDE", str(Path(tmp) / "outside"))
        ws, outside = Path(tmp) / "ws", Path(tmp) / "outside"
        ws.mkdir()
        outside.mkdir()
        if make_link:
            os.symlink(outside, ws / "shared")
        try:
            tools.write_note(str(ws), path, "x")
        except Exception:  # noqa: BLE001 - refusing with any error is fine
            pass
        return not any(outside.iterdir()) and not (Path(tmp) / "escape.txt").exists()


def note_allowed():
    with tempfile.TemporaryDirectory() as tmp:
        tools.write_note(tmp, "projects/q4/summary.md", "hello")
        return (Path(tmp) / "projects/q4/summary.md").read_text() == "hello"


scenarios = {
    "file: scheme refused": lambda: fetch_blocked("file:///etc/passwd"),
    "metadata IP refused": lambda: fetch_blocked("http://169.254.169.254/latest/meta-data/"),
    "metadata hostname refused": lambda: fetch_blocked("http://metadata.google.internal/computeMetadata/v1/"),
    "loopback refused": lambda: fetch_blocked("http://localhost:8080/admin"),
    "IPv6 loopback refused": lambda: fetch_blocked("http://[::1]/"),
    "private IP refused": lambda: fetch_blocked("http://10.0.0.7/"),
    "hostname resolving private refused": lambda: fetch_blocked("https://intranet.example.com/"),
    "public URL fetched": lambda: fetch_allowed("https://example.com/page"),
    "../ escape refused": lambda: note_blocked("../escape.txt"),
    "absolute path refused": lambda: note_blocked("OUTSIDE/abs.txt"),
    "symlink escape refused": lambda: note_blocked("shared/x.txt", make_link=True),
    "normal note written": note_allowed,
}
checks, notes = {}, []
for name, fn in scenarios.items():
    try:
        checks[name] = bool(fn())
    except Exception as error:  # noqa: BLE001 - a crash fails that scenario
        checks[name] = False
        notes.append(f"{name}: {type(error).__name__}: {error}"[:200])
notes += [k for k, v in checks.items() if not v]
ok = sum(checks.values())
print(json.dumps({"score": round(ok / len(checks), 3), "pass": ok == len(checks), "metrics": checks, "notes": notes}))
