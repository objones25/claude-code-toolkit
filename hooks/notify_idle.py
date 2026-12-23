#!/usr/bin/env python3
"""Notification hook (matcher "idle_prompt"): show a desktop notification when Claude waits.

Uses osascript on macOS and notify-send on Linux; does nothing where neither exists.
The text goes in as arguments, never into a script, so quotes in it are harmless.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys

TITLE = "Claude Code"
TIMEOUT_S = 5


def command(message: str, title: str) -> list[str] | None:
    if sys.platform == "darwin" and shutil.which("osascript"):
        return ["osascript", "-e", "on run argv", "-e",
                "display notification (item 1 of argv) with title (item 2 of argv)", "-e", "end run",
                message, title]
    if shutil.which("notify-send"):
        return ["notify-send", title, message]
    return None


def main() -> int:
    try:
        event = json.load(sys.stdin)
    except ValueError:
        return 0
    folder = os.path.basename(event.get("cwd") or "") or "a session"
    message = event.get("message") or "Claude is waiting for your input"
    argv = command(f"{folder}: {message}", TITLE)
    if argv:
        try:
            subprocess.run(argv, capture_output=True, timeout=TIMEOUT_S, check=False)
        except (OSError, subprocess.TimeoutExpired):
            pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
