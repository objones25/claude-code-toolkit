#!/usr/bin/env python3
"""PreToolUse hook (matcher "Bash|PowerShell"): deny shell commands that match a rule.

Defense in depth only. For a hard rule, also add a permission deny rule
(permissions.deny in settings), because hook `if` filtering and parsing
shell text are both best-effort. This script does not see through wrappers that
have flags (sudo -u bob, timeout 5), shell keywords (then, do), heredocs or eval.

Register with "onFailure": "block". Adapt RULES.
"""
import json
import os
import shlex
import sys

MAX_DEPTH = 5


def split_commands(text):
    """Split at shell operators that are not inside quotes. Double quotes still run $(...) and `...`."""
    parts, start, quote, i = [], 0, "", 0
    while i < len(text):
        char = text[i]
        if char == "\\" and quote != "'":
            i += 2
            continue
        if char in "'\"" and quote in ("", char):
            quote = "" if quote else char
        elif (quote != "'" and (char == "`" or text.startswith("$(", i))) or (not quote and char in ";|&()\n"):
            parts.append(text[start:i])
            i += text.startswith("$(", i)
            start = i + 1
        i += 1
    return [*parts, text[start:]]


def segments(command):
    """Split a command line into simple commands, tokenized."""
    for part in split_commands(command):
        try:
            tokens = shlex.split(part)
        except ValueError:
            tokens = part.split()
        while tokens and (tokens[0] in {"sudo", "command", "env"} or "=" in tokens[0]):
            tokens = tokens[1:]
        if tokens:
            yield tokens


def nested_script(tokens):
    """The script in `bash -c SCRIPT`, or None."""
    if os.path.basename(tokens[0]) not in {"bash", "sh", "zsh"}:
        return None
    for i, token in enumerate(tokens[1:], start=1):
        if not token.startswith("-"):
            return None
        if "c" in token and not token.startswith("--"):
            return tokens[i + 1] if i + 1 < len(tokens) else None
    return None


def short_flags(tokens):
    return "".join(t[1:] for t in tokens if t.startswith("-") and not t.startswith("--"))


def is_recursive_force_rm(tokens):
    if tokens[0] != "rm":
        return False
    flags = short_flags(tokens)
    recursive = "r" in flags or "R" in flags or "--recursive" in tokens
    force = "f" in flags or "--force" in tokens
    return recursive and force


def is_force_push(tokens):
    if tokens[:2] != ["git", "push"]:
        return False
    return "--force" in tokens or "-f" in tokens or "f" in short_flags(tokens[2:])


def is_hard_reset(tokens):
    return tokens[:2] == ["git", "reset"] and "--hard" in tokens


RULES = [
    (is_recursive_force_rm, "Recursive force delete is blocked. Delete specific files, or ask the user."),
    (is_force_push, "Force push is blocked. Use --force-with-lease after asking the user."),
    (is_hard_reset, "git reset --hard discards work. Ask the user first."),
]


def denial(command, depth=0):
    """The reason to deny the command, or None."""
    if depth > MAX_DEPTH:
        return "Shells are nested too deeply to check. Run the inner command directly."
    for tokens in segments(command):
        script = nested_script(tokens)
        reason = denial(script, depth + 1) if script else next((r for check, r in RULES if check(tokens)), None)
        if reason:
            return reason
    return None


def main():
    event = json.load(sys.stdin)
    reason = denial((event.get("tool_input") or {}).get("command") or "")
    if reason:
        print(json.dumps({
            "hookSpecificOutput": {
                "hookEventName": "PreToolUse",
                "permissionDecision": "deny",
                "permissionDecisionReason": reason,
            }
        }))
    return 0


if __name__ == "__main__":
    sys.exit(main())
