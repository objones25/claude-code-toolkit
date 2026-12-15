#!/usr/bin/env python3
"""Stop hook: flag changes on this branch that weaken tests.

Compares test files in the working tree with the point where the branch split from
main (or with HEAD when there is no main) and reports:
  - net removal of assertion lines in a file, including a deleted file
  - newly added skip / xfail markers
  - for Python, what pytest-expert's diff_guard finds, such as a loosened assertion or a
    changed expected value
Feedback goes to Claude as additionalContext (non-error), once per distinct
set of findings per session, so it never loops.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

from guard_common import (
    TEST_FILE,
    DetectorUnavailable,
    base_commit,
    bullets,
    git,
    git_bytes,
    is_python_check,
    load_diff_guard,
    once_per_session,
)

ASSERTION = re.compile(r"\bassert\w*\b|\bexpect\(|\bself\.assert|\bpytest\.raises\b|\bassert_\w+\(")
SKIP = re.compile(
    r"pytest\.mark\.(skip|skipif|xfail)|pytest\.(skip|xfail)\(|unittest\.skip"
    r"|\b(it|test|describe)\.(skip|todo)\(|\bx(it|describe|test)\(|\bt\.Skip\("
)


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


def python_findings(root: str, base: str) -> list[str]:
    """diff_guard on the Python tests and configs that changed, so a large repo stays fast.

    Raises DetectorUnavailable.
    """
    changed = git(root, "diff", "--name-only", "--no-renames", "-z", base) or ""
    untracked = git(root, "ls-files", "--others", "--exclude-standard", "-z") or ""
    names = {n for n in (changed + untracked).split("\0") if is_python_check(n)}
    if not names:
        return []
    detector = load_diff_guard()
    old, new = {}, {}
    for name in names:
        blob = git_bytes(root, "cat-file", "blob", f"{base}:{name}")
        if blob is not None:
            old[name] = blob
        if (Path(root) / name).is_file():
            new[name] = (Path(root) / name).read_bytes()
    renamed = detector.pair_renames({n: d for n, d in old.items() if n not in new},
                                    {n: d for n, d in new.items() if n not in old})
    found = detector.compare({renamed.get(n, n): d for n, d in old.items()}, new)
    return [f.render() for f in found if f.severity == "error" or f.code == "EXPECTATION_CHANGED"]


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
    session_id = event.get("session_id") or "unknown"
    output: dict = {}
    try:
        findings += python_findings((git(cwd, "rev-parse", "--show-toplevel") or cwd).rstrip("\n"), base)
    except DetectorUnavailable as error:
        if once_per_session("test-weakening-guard", session_id, str(error)):
            output["systemMessage"] = f"test_weakening_guard: {error}"
    except Exception as error:  # noqa: BLE001 - keep the findings above, and say what is missing
        findings.append(f"Python tests could not be checked by diff_guard ({type(error).__name__}: {error})")
    if findings and once_per_session("test-weakening-guard", session_id, "\n".join(findings)):
        output["hookSpecificOutput"] = {"hookEventName": "Stop", "additionalContext": explain(label, findings)}
    if output:
        print(json.dumps(output))
    return 0


def explain(label: str, findings: list[str]) -> str:
    return (
        f"Changes on this branch (committed or not) reduce test strength compared with {label}:"
        + bullets(findings)
        + "\nIf this is intended (for example, a test was moved or merged), say so to the user "
        "with the reason. If it was done to make tests pass, restore the tests and fix the code."
    )


if __name__ == "__main__":
    sys.exit(main())
