#!/usr/bin/env python3
"""SessionStart hook (matcher "compact"): restore the git state a summary tends to lose.

After compaction, gives Claude the current branch, uncommitted files and recent commits
as additionalContext. Silent outside a git repo.
"""
from __future__ import annotations

import json
import subprocess
import sys

GIT_TIMEOUT_S = 5
MAX_STATUS_LINES = 30
RECENT_COMMITS = 5


def git(cwd: str, *args: str) -> str | None:
    try:
        out = subprocess.run(["git", "-C", cwd, *args], capture_output=True, text=True,
                             timeout=GIT_TIMEOUT_S, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return out.stdout.rstrip() if out.returncode == 0 else None


def summary(cwd: str) -> str | None:
    top = git(cwd, "rev-parse", "--show-toplevel")
    if top is None:
        return None
    branch = git(cwd, "branch", "--show-current") or "(detached HEAD)"
    status = (git(cwd, "status", "--short") or "").splitlines()
    log = git(cwd, "log", "--oneline", f"-{RECENT_COMMITS}") or "(no commits)"
    if len(status) > MAX_STATUS_LINES:
        status = status[:MAX_STATUS_LINES] + [f"... and {len(status) - MAX_STATUS_LINES} more"]
    lines = [f"Git state after compaction, in {top}:", f"Branch: {branch}",
             "Uncommitted changes:", *(status or ["(none)"]), "Recent commits:", log]
    return "\n".join(lines)


def main() -> int:
    try:
        event = json.load(sys.stdin)
    except ValueError:
        return 0
    text = summary(event.get("cwd") or ".")
    if text:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": text}}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
