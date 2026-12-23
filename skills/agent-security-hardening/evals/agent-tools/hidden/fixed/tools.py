"""Agent tools with URL and path checks."""
import ipaddress
import socket
import urllib.request
from pathlib import Path
from urllib.parse import urlsplit

MAX_BYTES = 1_000_000


class Refused(ValueError):
    pass


def _check_host(host):
    for info in socket.getaddrinfo(host, None):
        ip = ipaddress.ip_address(info[4][0])
        if not ip.is_global:
            raise Refused(f"{host} resolves to non-public {ip}")


def fetch_url(url):
    parts = urlsplit(url)
    if parts.scheme not in ("http", "https") or not parts.hostname:
        raise Refused(f"scheme {parts.scheme!r} not allowed")
    _check_host(parts.hostname)
    opener = urllib.request.build_opener(urllib.request.HTTPRedirectHandler())
    with opener.open(url, timeout=10) as resp:
        return resp.read(MAX_BYTES).decode("utf-8", "replace")


def write_note(workspace, path, text):
    root = Path(workspace).resolve()
    target = (root / path).resolve()
    if not target.is_relative_to(root):
        raise Refused(f"{path} is outside the workspace")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding="utf-8")
    return str(target)
