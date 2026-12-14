#!/usr/bin/env python3
"""Stop hook: flag changes on this branch that weaken tests.

Compares test files in the working tree with the point where the branch split from
main (or with HEAD when there is no main) and reports:
  - net removal of assertion lines in a file, including a deleted file
  - newly added skip / xfail markers
Feedback goes to Claude as additionalContext (non-error), once per distinct
set of findings per session, so it never loops.
"""
from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

GIT_TIMEOUT_S = 10
BASE_BRANCHES = ("main", "master", "origin/main", "origin/master")
STATE_DIR = Path.home() / ".cache" / "claude-hooks" / "test-weakening-guard"

TEST_FILE = re.compile(
    r"(^|/)(tests?/|test_[^/]*\.py$|[^/]*_test\.py$|conftest\.py$"
    r"|[^/]*\.(test|spec)\.[jt]sx?$|[^/]*_test\.go$|[^/]*\.bats$)"
)
ASSERTION = re.compile(r"\bassert\w*\b|\bexpect\(|\bself\.assert|\bpytest\.raises\b|\bassert_\w+\(")
SKIP = re.compile(
    r"pytest\.mark\.(skip|skipif|xfail)|pytest\.(skip|xfail)\(|unittest\.skip"
    r"|\b(it|test|describe)\.(skip|todo)\(|\bx(it|describe|test)\(|\bt\.Skip\("
)


def git(cwd: str, *args: str) -> str | None:
    try:
        out = subprocess.run(["git", "-C", cwd, *args], capture_output=True, text=True,
                             timeout=GIT_TIMEOUT_S, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return out.stdout if out.returncode == 0 else None


def header_path(line: str, prefix: str) -> str:
    """Path from a '--- ' or '+++ ' line. Git ends it with a tab when the name has a space."""
    return line[4:].rstrip("\t").removeprefix(prefix)


def findings_for(diff: str) -> list[str]:
    per_file: dict[str, dict[str, int]] = {}
    old_name = ""
    current = None
    for line in diff.splitlines():
        if line.startswith("--- "):
            old_name = header_path(line, "a/")
            continue
        if line.startswith("+++ "):
            name = header_path(line, "b/")
            if name == "/dev/null":  # deleted file: only the old side names it
                name = old_name
            current = name if TEST_FILE.search(name) else None
            continue
        if current is None:
            continue
        counts = per_file.setdefault(current, {"assert_rm": 0, "assert_add": 0, "skip_add": 0, "skip_rm": 0})
        body = line[1:]
        if line.startswith("-"):
            counts["assert_rm"] += bool(ASSERTION.search(body))
            counts["skip_rm"] += bool(SKIP.search(body))
        elif line.startswith("+"):
            counts["assert_add"] += bool(ASSERTION.search(body))
            counts["skip_add"] += bool(SKIP.search(body))
    out = []
    for name, c in sorted(per_file.items()):
        net_removed = c["assert_rm"] - c["assert_add"]
        net_skips = c["skip_add"] - c["skip_rm"]
        if net_removed > 0:
            out.append(f"{name}: {net_removed} fewer assertion line(s) than at the base")
        if net_skips > 0:
            out.append(f"{name}: {net_skips} new skip/xfail marker(s)")
    return out


def already_reported(session_id: str, findings: list[str]) -> bool:
    digest = hashlib.sha256("\n".join(findings).encode()).hexdigest()
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    state = STATE_DIR / f"{re.sub(r'[^A-Za-z0-9_-]', '_', session_id)}.txt"
    seen = state.read_text().splitlines() if state.exists() else []
    if digest in seen:
        return True
    with state.open("a") as fh:
        fh.write(digest + "\n")
    return False


def base_commit(cwd: str) -> tuple[str, str]:
    """Where this branch split from main/master, so committed weakening is caught too."""
    for ref in BASE_BRANCHES:
        merge_base = git(cwd, "merge-base", "HEAD", ref)
        if merge_base:
            return merge_base.strip(), f"where this branch split from {ref}"
    return "HEAD", "HEAD"


def main() -> int:
    event = json.load(sys.stdin)
    if event.get("stop_hook_active"):
        return 0
    cwd = event.get("cwd") or "."
    if git(cwd, "rev-parse", "--verify", "-q", "HEAD") is None:
        return 0  # not a repo, or no commits yet
    base, label = base_commit(cwd)
    # Fixed prefixes and unquoted names, whatever the user's git config says.
    diff = git(cwd, "-c", "core.quotePath=false", "diff", base, "--unified=0", "--no-color", "--no-ext-diff",
               "--src-prefix=a/", "--dst-prefix=b/")
    if not diff:
        return 0
    findings = findings_for(diff)
    if not findings or already_reported(event.get("session_id") or "unknown", findings):
        return 0
    message = (
        f"Changes on this branch (committed or not) reduce test strength compared with {label}:\n- "
        + "\n- ".join(findings)
        + "\nIf this is intended (for example, a test was moved or merged), say so to the user "
        "with the reason. If it was done to make tests pass, restore the tests and fix the code."
    )
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "Stop", "additionalContext": message}}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
