#!/usr/bin/env python3
"""PreToolUse hook (matcher "Bash|Read"): stop a call that names a path that isn't there.

Denies a Read of a missing file, and a shell command in which cat, head, tail, wc, sed, grep or
cd is given one. The reason lists what the nearest folder holds, so the next try can be right.

A command is judged only by paths typed out in full, and only up to the first command that
might create a file. It passes if it is written to cope with a missing file (`||`, `if`,
`test`, `2>/dev/null`). ls and stat always pass, since they are how to check. Known gaps:
paths built from variables or globs, and files opened inside a script.
If this script fails, the call goes through.

Needs shell_scan.py beside it.
"""
from __future__ import annotations

import difflib
import json
import os
import re
import sys

from shell_scan import Command, ScanError, scan

# Command -> (options without a value, options with one, plain arguments before the files).
# An option that isn't listed means the command is not judged.
READERS = {
    "cat": ("benstuv", "", 0),
    "head": ("qv", "nc", 0),
    "tail": ("qrv", "nc", 0),
    "wc": ("clmwL", "", 0),
    "sed": ("nEru", "e", 1),
    "grep": ("EFGHILRabchilnoqrsvwxz", "ABCmef", 1),
}
# Commands that leave files as they are, so a path missing before one is still missing after it.
HARMLESS = {*READERS, "cd", "ls", "stat", "echo", "printf", "pwd", "date", "cut", "tr", "uniq", "diff", "file", "which",
            "basename", "dirname", "true", "jq", "rg", "du", "sort", "find"}
HARMLESS_GIT = {"status", "log", "diff", "show", "rev-parse", "ls-files", "blame"}
WRITING_OPTIONS = {"sort": ("-o", "--output"), "find": ("-exec", "-ok", "-delete", "-fprint", "-fls")}
COPES = re.compile(r"\|\||(?:^|[;&|\n({])\s*(?:if|while|until|case)\s")
UNSEEN_WRITE = re.compile(r">>|>&\s*[^\s\d-]")  # scan() leaves these targets out
UNKNOWABLE = re.compile(r"[$`*?\[\]<>()]|^[-=]|^~[^/]")
BRACES = re.compile(r"\{([^{}]*,[^{}]*)\}")
BRACE_WORDS_MAX = 50
NAMES_SHOWN = 12
REASON_PATHS = 3


def is_missing(path: str) -> bool:
    """True only when the path is certainly absent, not when it can't be looked at."""
    try:
        os.stat(path)
    except (FileNotFoundError, NotADirectoryError):
        return not _differs_by_space(path)
    except OSError:
        return False
    return False


def _differs_by_space(path: str) -> bool:
    """macOS puts a narrow space in screenshot names. Read finds those files from a plain space."""
    folder, name = os.path.split(path)
    if " " not in name:
        return False
    try:
        return any(re.sub(r"\s", " ", entry) == name for entry in os.listdir(folder or "."))
    except OSError:
        return False


def _braces(word: str) -> list[str]:
    words = [word]
    while len(words) <= BRACE_WORDS_MAX and any(BRACES.search(w) for w in words):
        words = [w[:m.start()] + part + w[m.end():] if m else w
                 for w in words for m in [BRACES.search(w)] for part in (m[1].split(",") if m else [""])]
    return words


def _files(words: tuple[str, ...]) -> list[str]:
    """The files a reading command is given, or none if any of its options is unfamiliar."""
    plain, valued, skipped = READERS[words[0]]
    files, rest = [], list(words[1:])
    while rest:
        word = rest.pop(0)
        if word == "--":
            files += rest
            break
        if word == "-" or not word.startswith("-"):
            files.append(word)
        elif re.fullmatch(r"--[\w-]+=.*", word, re.DOTALL) or (words[0] in ("head", "tail") and word[1:].isdigit()):
            continue
        else:
            letters = word[1:].lstrip(plain)
            if not letters:
                continue
            if letters[0] not in valued:
                return []
            if letters[0] in "ef":
                skipped = 0  # the pattern or script came as an option
            if len(letters) == 1 and rest:
                rest.pop(0)
    return files[skipped:]


def _is_harmless(command: Command) -> bool:
    if any(target != "/dev/null" for target in command.writes):
        return False
    if not command.words:
        return True
    name, args = command.words[0], command.words[1:]
    if name == "git":
        return bool(args) and args[0] in HARMLESS_GIT
    if name == "sed":
        return all(not a.startswith(("-i", "--in-place")) and not re.match(r"-[nEru]+i", a) for a in args)
    return name in HARMLESS and not any(a.startswith(option) for a in args for option in WRITING_OPTIONS.get(name, ()))


def missing_in_command(text: str, cwd: str) -> list[tuple[str, str]]:
    """Each missing path as it was typed, with where that points."""
    if COPES.search(text) or UNSEEN_WRITE.search(text):
        return []
    try:
        commands = scan(text)
    except ScanError:
        return []
    if any(c.words[:1] in (("[",), ("[[",), ("test",)) or (not c.words and "/dev/null" in c.writes) for c in commands):
        return []
    found = []
    for command in commands:
        if not _is_harmless(command):
            break
        if command.scope or not command.words:
            continue
        name = command.words[0]
        if name == "cd":
            if len(command.words) != 2 or UNKNOWABLE.search(command.words[1]):
                break
            typed = command.words[1]
            cwd = os.path.join(cwd, os.path.expanduser(typed))
            if is_missing(cwd):
                found.append((typed, cwd))
                break
        elif name in READERS and "/dev/null" not in command.writes:
            for word in _files(command.words):
                if not word or UNKNOWABLE.search(word):
                    continue
                for typed in [word] if not is_missing(os.path.join(cwd, word)) else _braces(word):
                    path = os.path.join(cwd, os.path.expanduser(typed))
                    if "{" not in typed and is_missing(path):
                        found.append((typed, path))
    return found


def _nearby(path: str) -> str:
    """The closest folder that exists, and what is in it, most similar name first."""
    folder, wanted = os.path.split(os.path.normpath(path))
    while not os.path.isdir(folder) and folder != os.path.dirname(folder):
        folder, wanted = os.path.split(folder)
    try:
        names = sorted(os.listdir(folder))
    except OSError:
        return ""
    close = difflib.get_close_matches(wanted, names, n=3, cutoff=0.5)
    shown = close + [n for n in names if n not in close]
    more = f" and {len(shown) - NAMES_SHOWN} more" if len(shown) > NAMES_SHOWN else ""
    return f" {folder} has: {', '.join(n[:60] for n in shown[:NAMES_SHOWN]) or 'nothing'}{more}."


def reason(tool: str, tool_input: dict, cwd: str) -> str | None:
    if tool == "Read":
        path = os.path.join(cwd, os.path.expanduser(tool_input.get("file_path") or ""))
        found = [(path, path)] if tool_input.get("file_path") and is_missing(path) else []
    else:
        found = missing_in_command(tool_input.get("command") or "", cwd)
    if not found:
        return None
    lines = [f"{typed} does not exist.{_nearby(path)}" for typed, path in found[:REASON_PATHS]]
    if len(found) > REASON_PATHS:
        lines.append(f"Also missing: {', '.join(typed for typed, _ in found[REASON_PATHS:][:NAMES_SHOWN])}.")
    ending = "Nothing ran. Correct the path and send the whole command again." if tool == "Bash" else "Correct the path, or find the file first."
    return "\n".join([*lines, ending])


def main() -> int:
    try:
        event = json.load(sys.stdin)
        found = reason(event.get("tool_name") or "", event.get("tool_input") or {}, event.get("cwd") or os.getcwd())
    except Exception as error:  # noqa: BLE001 - a bug here must not block every call
        print(f"path_guard: internal error, call allowed ({type(error).__name__}: {error})", file=sys.stderr)
        return 0
    if found:
        print(json.dumps({"hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": found,
        }}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
