#!/usr/bin/env python3
"""PreToolUse hook: ask the user before an edit weakens a test that exists at the base.

For Edit and Write on a Python test file or a pytest config, it works out what the file will
hold after the edit and compares that with the point where the branch split from main, using
pytest-expert's diff_guard. It asks when the edit both weakens what is on disk and adds a
finding against the base. So tests that are new on this branch can change freely, a change
the user already approved is not asked about again, and small steps still add up.

It never denies. If diff_guard is missing or this script fails, the edit goes through and the
user is told once per session; test_weakening_guard.py checks again when Claude stops.
"""
from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path, PurePosixPath
from types import ModuleType

from guard_common import TEST_FILE, base_commit, git, git_bytes, load_diff_guard, once_per_session

HOOK = "weakening-edit-guard"
# diff_guard's CONFIG_FILES, repeated so that other files need no import. A test compares them.
CONFIG_FILES = frozenset({
    ".coveragerc", ".coveragerc.toml", ".pytest.ini", ".pytest.toml", "pyproject.toml",
    "pytest.ini", "pytest.toml", "setup.cfg", "tox.ini",
})
SHOWN_MAX = 8


class DetectorMissing(RuntimeError):
    """diff_guard.py could not be found or loaded."""


def after_edit(tool: str, tool_input: dict, before: bytes | None) -> bytes | None:
    """The file's content once the call has run, or None if the call can't apply."""
    if tool == "Write":
        return tool_input["content"].encode("utf-8", "surrogateescape")
    old, new = tool_input["old_string"], tool_input["new_string"]
    if not old:  # creates a file
        return None if before else new.encode("utf-8", "surrogateescape")
    if before is None:
        return None
    # Claude sees and sends plain line breaks, whatever the file uses.
    text = before.decode("utf-8", "surrogateescape").replace("\r\n", "\n")
    count = text.count(old)
    if count == 0 or (count > 1 and not tool_input.get("replace_all")):
        return None
    return text.replace(old, new).encode("utf-8", "surrogateescape")


def findings(detector: ModuleType, name: str, old: bytes | None, new: bytes | None) -> Counter[str]:
    """What diff_guard says about one file. A file that doesn't parse yet is not a finding."""
    versions = [{} if data is None else {name: data} for data in (old, new)]
    return Counter(f"{f.code}: {f.detail}" for f in detector.compare(*versions) if f.code != "SYNTAX")


def locate(path: Path) -> tuple[str | None, str]:
    """(repo root, path inside it), or (None, the file name) when there is no repo with a commit."""
    folder = path.parent
    while not folder.is_dir():
        folder = folder.parent
    root = git(str(folder), "rev-parse", "--show-toplevel")
    if root is None or git(str(folder), "rev-parse", "--verify", "-q", "HEAD") is None:
        return None, path.name
    root = root.rstrip("\n")
    return root, path.relative_to(Path(root).resolve()).as_posix()


def check_file(tool: str, tool_input: dict) -> str | None:
    """Why the user should look at this edit, or None."""
    requested = PurePosixPath(tool_input["file_path"])
    is_test = requested.suffix == ".py" and TEST_FILE.search(requested.as_posix())
    if not is_test and requested.name not in CONFIG_FILES:
        return None
    path = Path(requested).resolve()
    before = path.read_bytes() if path.is_file() else None
    after = after_edit(tool, tool_input, before)
    if after is None:
        return None
    root, name = locate(path)
    base, label = before, "the file as it is now"
    if root is not None:
        commit, label = base_commit(root)
        base = git_bytes(root, "cat-file", "blob", f"{commit}:{name}")
    if base is None:
        return None  # new on this branch
    detector = load_diff_guard()
    if detector is None:
        raise DetectorMissing
    if before is not None and not findings(detector, name, before, after):
        return None  # this edit weakens nothing that is on disk now
    against_base = findings(detector, name, base, after)
    if before is not None and base != before:
        against_base -= findings(detector, name, base, before)
    return explain(f"This edit weakens {name} compared with {label}:", list(against_base))


def explain(title: str, lines: list[str]) -> str | None:
    if not lines:
        return None
    shown = lines[:SHOWN_MAX]
    if len(lines) > SHOWN_MAX:
        shown.append(f"and {len(lines) - SHOWN_MAX} more")
    return "\n- ".join([title, *shown]) + "\nApprove only if you want this test changed."


def check(event: dict) -> str | None:
    tool, tool_input = event.get("tool_name"), event.get("tool_input") or {}
    if tool in ("Edit", "Write"):
        return check_file(tool, tool_input)
    return None


def tell_user_once(session_id: str, message: str) -> None:
    try:
        first = once_per_session(HOOK, session_id, message)
    except OSError:
        first = True  # nowhere to remember it: repeating is better than hiding it
    if first:
        print(json.dumps({"systemMessage": message}))


def main() -> int:
    session_id = "unknown"
    try:
        event = json.load(sys.stdin)
        session_id = event.get("session_id") or session_id
        reason = check(event)
    except DetectorMissing:
        tell_user_once(session_id, "weakening_edit_guard can't load pytest-expert's diff_guard.py, so it isn't "
                                   "checking test edits. Install the pytest-expert skill to fix this.")
        return 0
    except Exception as error:  # noqa: BLE001 - a bug here must not block edits, or pass silently
        tell_user_once(session_id, f"weakening_edit_guard hit an internal error ({type(error).__name__}: {error}) "
                                   "and let this call through unchecked.")
        return 0
    if reason:
        print(json.dumps({"hookSpecificOutput": {
            "hookEventName": "PreToolUse", "permissionDecision": "ask", "permissionDecisionReason": reason,
        }}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
