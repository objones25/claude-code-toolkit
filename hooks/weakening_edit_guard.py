#!/usr/bin/env python3
"""PreToolUse hook: ask the user before an edit weakens a test that exists at the base.

For Edit and Write on a Python test file or a pytest config, it works out what the file will
hold after the edit and compares that with the point where the branch split from main, using
pytest-expert's diff_guard. It asks when the edit both weakens what is on disk and adds a
finding against the base (or leaves a broken file working again, but weaker). So tests that are new on this branch can change freely, a change
the user already approved is not asked about again, and small steps still add up.

It never denies. If diff_guard is missing or this script fails, the edit goes through and the
user is told once per session; test_weakening_guard.py checks again when Claude stops.

For Bash it asks before rm, mv, git rm, git mv, in-place sed or perl, a > redirect, or inline Python
touches a test file, in any language, that exists both on disk and at the base. When `cat > file`
has the whole new content in a heredoc, it is compared like a Write.
"""
from __future__ import annotations

import ast
import fnmatch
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
from python_writes import written_paths
from shell_scan import Command, DepthError, ScanError, rough_scan, scan

HOOK = "weakening-edit-guard"
IN_PLACE = re.compile(r"--in-place|-[nErsuzplaw0]*i")  # sed and perl, alone or after other short options

PYTHON = re.compile(r"python[\d.]*")
RUNNERS = ("uv", "poetry", "pdm")  # `uv run python -`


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
    """What diff_guard says about one file. Every version given must be parseable."""
    versions = [{} if data is None else {name: data} for data in (old, new)]
    return Counter(f"{f.code}: {f.detail}" for f in detector.compare(*versions))


def parses(detector: ModuleType, name: str, data: bytes) -> bool:
    """False for a file that is broken, often because a series of edits is half done."""
    try:
        if name.endswith(".py"):
            ast.parse(data)
        else:
            detector.compare({}, {name: data})
    except (SyntaxError, ValueError, detector.UnreadableError):
        return False
    return True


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
    if not is_python_check(requested.as_posix()):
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
    if not parses(detector, name, after) or not parses(detector, name, base):
        return None
    if before is not None and not parses(detector, name, before):
        before = None  # an earlier edit broke it, so only the base can say what this one leaves out
    if before is not None and not findings(detector, name, before, after):
        return None  # this edit weakens nothing that is on disk now
    against_base = findings(detector, name, base, after)
    if before is not None and base != before:
        against_base = against_base - findings(detector, name, base, before)
    return explain(f"This edit weakens {name} compared with {label}:", list(against_base))


def full_path(word: str, cwd: str) -> str:
    return os.path.join(cwd, os.path.expanduser(use_tilde(word)))


def new_content(item: Command) -> str | None:
    """What `cat > file` with a heredoc writes, or None when the text doesn't say."""
    if item.words not in (("cat",), ("cat", "-")) or item.reads or len(item.writes) != 1 or item.stdin is None:
        return None
    if item.stdin_expands and re.search(r"[$`\\]", item.stdin):
        return None
    return item.stdin


def inline_python(item: Command) -> tuple[str, tuple[str, ...]] | None:
    """The script and its arguments, when the command gives Python its code directly."""
    words = item.words
    start = next((i for i, w in enumerate(words) if PYTHON.fullmatch(os.path.basename(w))), None)
    if start is None or (start > 0 and os.path.basename(words[0]) not in RUNNERS):
        return None
    rest = list(words[start + 1:])
    while rest and rest[0] != "-":
        option = rest.pop(0)
        if not option.startswith("-") or option.endswith("m"):
            return None  # a script file or a module
        if not option.startswith("--") and option.endswith("c"):
            return (rest[0], tuple(rest[1:])) if rest else None
        if option in ("-X", "-W"):
            del rest[:1]
    return None if item.stdin is None else (item.stdin, tuple(rest[1:]))


def python_paths(script: str, arguments: tuple[str, ...], cwd: str) -> Iterator[str]:
    written = written_paths(script, arguments)
    yield from (full_path(path, cwd) for path in written.folders)
    for path in written.files:
        if not os.path.isdir(full_path(path, cwd)):  # copying into a folder leaves its other files alone
            yield full_path(path, cwd)
    for path in written.guesses:  # any string at all, so only a file's exact name means something
        if os.path.isfile(full_path(path, cwd)):
            yield glob.escape(full_path(path, cwd))


def paths_changed(item: Command, cwd: str) -> Iterator[str]:
    """Paths, possibly with globs, that may name a file the command removes, moves or overwrites."""
    for word in item.writes:
        yield full_path(word, cwd)  # the shell opens these, so `git -C` doesn't apply
    if (python := inline_python(item)) is not None:
        yield from python_paths(*python, cwd)
        return
    call = parse_git(item.words, cwd)
    words, cwd = (call.args, call.cwd) if call else (list(item.words), cwd)
    if not words:
        return
    name, arguments = os.path.basename(words[0]), words[1:]
    if name in ("sed", "perl") and not call and any(IN_PLACE.match(a) for a in arguments):
        yield from (full_path(a, cwd) for a in arguments)
    elif name in ("rm", "mv"):
        paths = [full_path(a, cwd) for a in arguments if not a.startswith("-")]
        if name == "mv" and len(paths) > 1 and os.path.isdir(paths[-1]):
            folder = paths.pop()  # the folder stays: only files of the same name in it are at risk
            paths += [os.path.join(folder, os.path.basename(p.rstrip("/"))) for p in paths]
        yield from paths


def tracked_below(pattern: str) -> list[str]:
    """Files git tracks that a recursive glob matches. Walking the disk could mean all of node_modules."""
    top, _, rest = pattern.partition("**")
    folder = nearest_folder(Path(top))
    listing = git(str(folder), "ls-files", "-z", "--", ".") or ""
    name = os.path.basename(rest) or "*"
    return [os.path.join(folder, f) for f in listing.split("\0") if f and fnmatch.fnmatch(os.path.basename(f), name)]


def on_disk(path: str) -> list[Path]:
    """Existing paths this stands for. The last part is not resolved: rm removes a link, not its target."""
    if "**" in path:
        matches = tracked_below(path)
    else:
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


def check_rewrite(item: Command, cwd: str) -> tuple[bool, str | None]:
    """Whether the command is a rewrite that can be compared like a Write, and why to ask about it."""
    content = new_content(item)
    if content is None:
        return False, None
    path = full_path(item.writes[0], cwd)
    if not is_python_check(path):
        return False, None
    try:
        if not parses(load_diff_guard(), path, content.encode("utf-8", "surrogateescape")):
            return False, None  # nothing to compare, and the old tests are gone
        return True, check_file("Write", {"file_path": path, "content": content})
    except DetectorUnavailable:
        return False, None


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

    reasons: list[str] = []
    paths: list[Path] = []
    for item in commands:
        shell = shell_for(item.scope)
        if item.words[:1] == ("cd",):
            change_folder(item.words, shell)
            continue
        compared, reason = check_rewrite(item, shell.cwd)
        if reason:
            reasons.append(reason)
        if compared:
            continue
        for path in paths_changed(item, shell.cwd):
            paths += on_disk(path)
    names = dict(tests_at_base(paths))
    label = next(iter(names.values()), "")
    touched = explain(f"This command removes, moves or overwrites tests that exist at the base ({label}):", list(names))
    return "\n\n".join([*reasons, touched] if touched else reasons) or None


def explain(title: str, lines: list[str]) -> str | None:
    if not lines:
        return None
    return title + bullets(lines) + "\nApprove only if you want this test changed."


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
    except DetectorUnavailable as error:
        tell_user_once(session_id, f"weakening_edit_guard: {error}")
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
