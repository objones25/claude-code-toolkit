#!/usr/bin/env python3
"""PreToolUse hook (matcher "Bash"): guard git branches and credential files.

Blocks:
  - `git commit` while on main/master (allowed for a repo's very first commit)
  - `git push` that targets main/master, deletes a branch, or force-pushes
  - shell commands that read credential files (.env, ~/.ssh, ~/.aws, ...)
Asks (prompts the user) for `git push --force-with-lease`.

Defense in depth: parsing shell text is best-effort, so permission deny rules
in ~/.claude/settings.json cover the file tools. Registered with
"onFailure": "block", so a crash blocks the command instead of allowing it.
"""
from __future__ import annotations

import fnmatch
import json
import os
import re
import shlex
import subprocess
import sys
from collections.abc import Iterator

PROTECTED_BRANCHES = {"main", "master"}
SEPARATORS = re.compile(r"&&|\|\||;|\||\n|\$?\(|`|\)")
HEREDOC_START = re.compile(r"<<-?\s*(['\"]?)([A-Za-z_][A-Za-z0-9_]*)\1")
PREFIX_WORDS = {"sudo", "command", "builtin", "env", "time", "nice", "nohup", "noglob"}
GIT_TIMEOUT_S = 5
COMMIT_VALUE_FLAGS = set("mFCctSu")  # short `git commit` flags whose value can be attached

# Commands that print, copy out, or load a file's contents.
READERS = {
    "cat", "bat", "less", "more", "head", "tail", "grep", "egrep", "fgrep", "rg",
    "ag", "awk", "gawk", "sed", "cut", "sort", "strings", "xxd", "od", "hexdump",
    "base64", "source", ".", "nl", "tac", "jq", "yq", "diff",
}
SECRET_NAME_PATTERNS = [".env", ".env.*", "*.pem", "*.key", "id_rsa*", "id_ed25519*",
                        "id_ecdsa*", ".netrc", ".pypirc", "credentials", ".npmrc"]
SECRET_NAME_ALLOWED = {".env.example", ".env.sample", ".env.template", ".env.dist"}
SECRET_DIRS = ["~/.ssh/", "~/.aws/", "~/.gnupg/", "~/.config/gcloud/", "~/.kube/",
               "~/.docker/config.json", "~/.azure/"]


def strip_heredocs(command: str) -> str:
    """Drop heredoc bodies: they are data (commit messages, file contents), not commands."""
    kept: list[str] = []
    pending: list[str] = []
    for line in command.split("\n"):
        if pending:
            if line.strip() == pending[0]:
                pending.pop(0)
            continue
        kept.append(line)
        pending = [m.group(2) for m in HEREDOC_START.finditer(line)]
    return "\n".join(kept)


def segments(command: str) -> Iterator[list[str]]:
    """Split a command line into simple commands, tokenized, wrappers removed."""
    for part in SEPARATORS.split(strip_heredocs(command)):
        try:
            tokens = shlex.split(part)
        except ValueError:
            tokens = part.split()
        while tokens and (tokens[0] in PREFIX_WORDS or re.match(r"^\w+=", tokens[0])):
            tokens = tokens[1:]
        if tokens:
            yield tokens


def git_args(tokens: list[str], cwd: str) -> tuple[list[str], str] | None:
    """Return (git subcommand args, effective cwd) for a git invocation, else None."""
    if not tokens or os.path.basename(tokens[0]) != "git":
        return None
    rest, i = tokens[1:], 0
    while i < len(rest) and rest[i].startswith("-"):
        if rest[i] == "-C" and i + 1 < len(rest):
            cwd = os.path.join(cwd, os.path.expanduser(rest[i + 1]))
            i += 2
        elif rest[i] in {"-c", "--git-dir", "--work-tree"} and i + 1 < len(rest):
            i += 2
        else:
            i += 1
    return rest[i:], cwd


def run_git(cwd: str, *args: str) -> str | None:
    try:
        out = subprocess.run(["git", "-C", cwd, *args], capture_output=True, text=True,
                             timeout=GIT_TIMEOUT_S, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return out.stdout.strip() if out.returncode == 0 else None


def current_branch(cwd: str) -> str | None:
    return run_git(cwd, "symbolic-ref", "--short", "-q", "HEAD")


def skips_commit_hooks(args: list[str]) -> bool:
    """True if `git commit` args include --no-verify or its short form -n."""
    for arg in args:
        if arg == "--":
            break
        if arg == "--no-verify":
            return True
        if arg.startswith("-") and not arg.startswith("--"):
            for ch in arg[1:]:
                if ch == "n":
                    return True
                if ch in COMMIT_VALUE_FLAGS:
                    break  # the rest of the cluster is this flag's value, e.g. -m"note"
    return False


def check_commit(args: list[str], cwd: str) -> str | None:
    if not args or args[0] != "commit":
        return None
    if skips_commit_hooks(args[1:]):
        return ("Skipping commit hooks (--no-verify / -n) is blocked. "
                "Fix whatever the hook reports instead.")
    branch = current_branch(cwd)
    if branch not in PROTECTED_BRANCHES:
        return None
    if run_git(cwd, "rev-parse", "--verify", "-q", "HEAD") is None:
        return None  # First commit in a new repo has to land somewhere.
    return (f"Committing directly to '{branch}' is blocked. Create a branch first "
            "(git switch -c type/short-description) and land the change through a pull request.")


def refspec_targets(refspec: str, branch: str | None) -> str | None:
    """Return the remote branch a refspec writes to."""
    spec = refspec.lstrip("+")
    if ":" in spec:
        dst = spec.split(":", 1)[1]
        return dst.removeprefix("refs/heads/") or None
    if spec == "HEAD":
        return branch
    return spec.removeprefix("refs/heads/")


def check_push(args: list[str], cwd: str) -> tuple[str, str] | None:
    """Return (decision, reason) for a git push, or None to allow."""
    if not args or args[0] != "push":
        return None
    flags = [a for a in args[1:] if a.startswith("-")]
    positional = [a for a in args[1:] if not a.startswith("-")]
    short = "".join(f[1:] for f in flags if not f.startswith("--"))
    refspecs = positional[1:]
    branch = current_branch(cwd)

    if "--no-verify" in flags:  # for push, -n means --dry-run, so only the long form counts
        return "deny", "Skipping push hooks (--no-verify) is blocked. Fix whatever the hook reports instead."
    if "--force" in flags or "f" in short or any(r.startswith("+") for r in refspecs):
        return "deny", ("Force push is blocked. If history really needs rewriting, ask the user, "
                        "then use --force-with-lease on a feature branch.")
    if "--delete" in flags or "d" in short or any(r.startswith(":") for r in refspecs):
        return "ask", "This push deletes a remote branch."
    if "--mirror" in flags or "--all" in flags:
        return "deny", "Pushing all branches or mirroring is blocked; push one feature branch."

    targets = [refspec_targets(r, branch) for r in refspecs] if refspecs else [branch]
    hit = next((t for t in targets if t in PROTECTED_BRANCHES), None)
    if hit:
        return "deny", (f"Pushing to '{hit}' is blocked. Push a feature branch and open a pull request.")
    if any(f.startswith("--force-with-lease") or f == "--force-if-includes" for f in flags):
        return "ask", "This push rewrites remote history (--force-with-lease)."
    return None


def is_secret_path(token: str) -> bool:
    expanded = token.replace(os.path.expanduser("~"), "~", 1)
    if any(expanded.startswith(d) or expanded == d.rstrip("/") for d in SECRET_DIRS):
        return True
    name = os.path.basename(token.rstrip("/"))
    if name in SECRET_NAME_ALLOWED:
        return False
    return any(fnmatch.fnmatch(name, p) for p in SECRET_NAME_PATTERNS)


def check_secrets(tokens: list[str]) -> str | None:
    if os.path.basename(tokens[0]) not in READERS:
        return None
    for tok in tokens[1:]:
        for candidate in (tok, tok.split("=", 1)[-1]):  # catches --file=.env
            if is_secret_path(candidate):
                return (f"Reading '{candidate}' is blocked: credential files end up in plaintext "
                        "transcripts. Ask the user for the variable or setting name instead.")
    return None


def emit(decision: str, reason: str) -> int:
    print(json.dumps({"hookSpecificOutput": {
        "hookEventName": "PreToolUse",
        "permissionDecision": decision,
        "permissionDecisionReason": reason,
    }}))
    return 0


def main() -> int:
    event = json.load(sys.stdin)
    command = (event.get("tool_input") or {}).get("command") or ""
    cwd = event.get("cwd") or os.getcwd()
    ask_reason = None
    for tokens in segments(command):
        if tokens[0] == "cd" and len(tokens) > 1:  # follow `cd dir && git ...`
            cwd = os.path.join(cwd, os.path.expanduser(tokens[1]))
            continue
        reason = check_secrets(tokens)
        if reason:
            return emit("deny", reason)
        parsed = git_args(tokens, cwd)
        if parsed is None:
            continue
        args, git_cwd = parsed
        reason = check_commit(args, git_cwd)
        if reason:
            return emit("deny", reason)
        push = check_push(args, git_cwd)
        if push and push[0] == "deny":
            return emit(*push)
        if push:
            ask_reason = push[1]
    if ask_reason:
        return emit("ask", ask_reason)
    return 0


if __name__ == "__main__":
    sys.exit(main())
