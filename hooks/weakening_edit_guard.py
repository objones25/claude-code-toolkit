#!/usr/bin/env python3
"""PreToolUse hook: ask the user before an edit weakens a test that exists at the base.

For Edit and Write on a Python test file or a pytest config, it works out what the file will
hold after the edit and compares that with the point where the branch split from main, using
pytest-expert's diff_guard. It asks when the edit both weakens what is on disk and adds a
finding against the base. So tests that are new on this branch can change freely, a change
the user already approved is not asked about again, and small steps still add up.

It never denies. If diff_guard is missing or this script fails, the edit goes through and the
user is told once per session; test_weakening_guard.py checks again when Claude stops.

For Bash it asks before rm, mv, git rm, git mv, in-place sed or perl, or a > redirect touches a
test file, in any language, that exists both on disk and at the base.
"""
from __future__ import annotations

import glob
import json
import os
import re
import sys
from collections import Counter
from collections.abc import Iterator
from functools import cache
from pathlib import Path, PurePosixPath
from types import ModuleType

from bash_guard import Shell, change_folder, parse_git, use_tilde
from guard_common import TEST_FILE, base_commit, git, git_bytes, load_diff_guard, once_per_session
from shell_scan import Command, DepthError, ScanError, rough_scan, scan

HOOK = "weakening-edit-guard"
# diff_guard's CONFIG_FILES, repeated so that other files need no import. A test compares them.
CONFIG_FILES = frozenset({
    ".coveragerc", ".coveragerc.toml", ".pytest.ini", ".pytest.toml", "pyproject.toml",
    "pytest.ini", "pytest.toml", "setup.cfg", "tox.ini",
})
SHOWN_MAX = 8
IN_PLACE = re.compile(r"--in-place|-[nErsuzplaw0]*i")  # sed and perl, alone or after other short options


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


@cache  # often asked twice: the file on disk is usually the base version
def findings(detector: ModuleType, name: str, old: bytes | None, new: bytes | None) -> Counter[str]:
    """What diff_guard says about one file. A file that doesn't parse yet is not a finding."""
    versions = [{} if data is None else {name: data} for data in (old, new)]
    return Counter(f"{f.code}: {f.detail}" for f in detector.compare(*versions) if f.code != "SYNTAX")


@cache
def repo_root(folder: Path) -> Path | None:
    """The checkout a folder is in, or None when there is no repo or it has no commit."""
    root = git(str(folder), "rev-parse", "--show-toplevel")
    if root is None or git(str(folder), "rev-parse", "--verify", "-q", "HEAD") is None:
        return None
    return Path(root.rstrip("\n")).resolve()


def nearest_folder(path: Path) -> Path:
    while not path.is_dir():
        path = path.parent
    return path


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
    root = repo_root(nearest_folder(path.parent))
    name, base, label = path.name, before, "the file as it is now"
    if root is not None:
        name = path.relative_to(root).as_posix()
        commit, label = base_commit(str(root))
        base = git_bytes(str(root), "cat-file", "blob", f"{commit}:{name}")
    if base is None:
        return None  # new on this branch
    detector = load_diff_guard()
    if detector is None:
        raise DetectorMissing
    if before is not None and not findings(detector, name, before, after):
        return None  # this edit weakens nothing that is on disk now
    against_base = findings(detector, name, base, after)
    if before is not None and base != before:
        against_base = against_base - findings(detector, name, base, before)
    return explain(f"This edit weakens {name} compared with {label}:", list(against_base))


def paths_changed(item: Command, cwd: str) -> Iterator[str]:
    """Words of a command that may name a file it removes, moves or overwrites."""
    yield from item.writes
    call = parse_git(item.words, cwd)
    if call is not None:
        yield from call.args[1:] if call.args[:1] in (["rm"], ["mv"]) else ()
    elif item.words:
        name, options = os.path.basename(item.words[0]), item.words[1:]
        if name in ("rm", "mv") or (name in ("sed", "perl") and any(IN_PLACE.match(o) for o in options)):
            yield from options


def on_disk(word: str, cwd: str) -> list[Path]:
    """Existing paths the word stands for. The last part is not resolved: rm removes a link, not its target."""
    path = os.path.join(cwd, os.path.expanduser(use_tilde(word)))
    matches = glob.glob(path) if glob.has_magic(path) else [path]
    found = (Path(os.path.normpath(match)) for match in matches if os.path.lexists(match))
    return [p.parent.resolve() / p.name for p in found]


def tests_at_base(paths: list[Path]) -> Iterator[tuple[str, str]]:
    """(name, base label) of each test file at or below the paths that is on disk and at the base."""
    by_root: dict[Path, list[str]] = {}
    for path in paths:
        is_folder = path.is_dir() and not path.is_symlink()
        if not is_folder and not TEST_FILE.search(path.as_posix()):
            continue
        root = repo_root(path if is_folder else path.parent)
        if root is not None and path != root:  # deleting a whole checkout is not about its tests
            by_root.setdefault(root, []).append(path.relative_to(root).as_posix())
    for root, names in by_root.items():
        commit, label = base_commit(str(root))
        listing = git(str(root), "ls-tree", "-r", "--name-only", "-z", commit, "--", *names) or ""
        for found in listing.split("\0"):
            if TEST_FILE.search(found) and os.path.lexists(root / found):
                yield found, label


def check_command(command: str, cwd: str) -> str | None:
    """Why the user should look at this command, or None."""
    try:
        commands = scan(command)
    except DepthError:
        return None  # bash_guard denies these
    except ScanError:
        commands = rough_scan(command)
    shells: dict[tuple[int, ...], Shell] = {(): Shell(cwd)}

    def shell_for(scope: tuple[int, ...]) -> Shell:
        if scope not in shells:  # a subshell starts from its parent's state and never changes it
            shells[scope] = shell_for(scope[:-1]).copy()
        return shells[scope]

    paths: list[Path] = []
    for item in commands:
        shell = shell_for(item.scope)
        if item.words[:1] == ("cd",):
            change_folder(item.words, shell)
            continue
        call = parse_git(item.words, shell.cwd)
        for word in paths_changed(item, shell.cwd):
            paths += on_disk(word, call.cwd if call else shell.cwd)
    names = dict(tests_at_base(paths))
    label = next(iter(names.values()), "")
    return explain(f"This command removes, moves or overwrites tests that exist at the base ({label}):", list(names))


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
    if tool == "Bash":
        return check_command(tool_input.get("command") or "", event.get("cwd") or os.getcwd())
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
