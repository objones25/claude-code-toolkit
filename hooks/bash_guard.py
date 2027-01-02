#!/usr/bin/env python3
"""PreToolUse hook (matcher "Bash"): block git and shell mistakes that are hard to undo.

Denies, with a reason Claude can act on:
  - `git commit` while on main/master (allowed for a repo's very first commit)
  - `git push` that targets main/master, force-pushes (with or without a lease), deletes
    a remote branch, mirrors or pushes everything
  - merging a pull request, moving main through the API, weakening its protection (merge_guard.py)
  - skipping commit or push hooks (--no-verify, or core.hooksPath where the repo has a git hook)
  - git commands that discard uncommitted work (hard reset, checkout/restore of paths,
    clean -f, switch --discard-changes) while there is work they would lose
  - recursive rm of /, ~, ., .., a bare glob, the repo root, a folder at or above the
    current one, or a path starting with a variable that may be empty ("$DIR/")
  - staging or committing ML artifacts, large files and secrets (commit_guard.py)
  - shell commands that read or copy credential files (.env, ~/.ssh, ~/.aws, ...)
Never asks. If this script fails, the command goes through.

It catches mistakes, not deliberate evasion. Known gaps: text piped into a shell
(`cat x | bash`), script files, inline Python, `grep -r KEY .`, `printenv`,
`find -exec cat`, folders named by a variable (`cd "$DIR"`), and wrapper options spelled
out with a separate value (`sudo --user bob ...`). Permission deny rules in
~/.claude/settings.json cover the file tools.

Needs shell_scan.py, commit_guard.py and merge_guard.py beside it.
"""
from __future__ import annotations

import fnmatch
import json
import os
import re
import subprocess
import sys
from collections.abc import Iterator
from dataclasses import dataclass, field

from commit_guard import check_staging
from merge_guard import PROTECTED_BRANCHES, check_github
from shell_scan import Command, DepthError, ScanError, rough_scan, scan

GIT_TIMEOUT_S = 5
DETACHED = "(detached)"
# `git commit` options whose value is the next word, and short ones whose value may be attached.
COMMIT_NEXT_VALUE = set("mFCct")
COMMIT_ATTACHED_VALUE = COMMIT_NEXT_VALUE | set("Su")
COMMIT_LONG_VALUE = {"--message", "--file", "--reuse-message", "--reedit-message", "--template", "--author", "--date"}

# Commands that print, copy out, or load a file's contents.
READERS = {
    "cat", "bat", "less", "more", "head", "tail", "grep", "egrep", "fgrep", "rg",
    "ag", "awk", "gawk", "sed", "cut", "sort", "strings", "xxd", "od", "hexdump",
    "base64", "source", ".", "nl", "tac", "jq", "yq", "diff",
}
COPIERS = {"cp", "scp", "rsync"}  # read every path but the last
GREPS = {"grep", "egrep", "fgrep", "rg"}
PATTERN_FIRST = GREPS | {"ag", "sed", "awk", "gawk", "jq", "yq"}  # first plain argument is not a file
PATTERN_OPTION = {**dict.fromkeys(GREPS, "e"), "sed": "e", "gawk": "e"}
# Options with a value that is neither the pattern nor a file to read: short, then long.
SKIP_VALUE = {**dict.fromkeys(GREPS, "ABCm"), "rg": "ABCmtT", "scp": "iPoFcJlS", "rsync": "ef"}
SKIP_VALUE_LONG = {"--exclude", "--exclude-dir", "--exclude-from", "--include-from", "--filter", "--rsh",
                   "--type", "--type-not", "--max-count", "--context", "--after-context", "--before-context"}
# Options that choose which files are read.
FILE_VALUE = {"rg": "g"}
FILE_VALUE_LONG = {"--include", "--glob", "--iglob"}
JQ_VARIABLES = {"--arg": False, "--argjson": False, "--slurpfile": True, "--rawfile": True}  # True: value is a file
SUBCOMMANDS = {"yq": {"eval", "e", "eval-all", "ea"}}

SECRET_NAME_PATTERNS = [".env", ".env.*", "*.pem", "*.key", "id_rsa*", "id_ed25519*",
                        "id_ecdsa*", ".netrc", ".pypirc", "credentials", ".npmrc"]
SECRET_NAME_ALLOWED = {".env.example", ".env.sample", ".env.template", ".env.dist"}
SECRET_DIRS = ["~/.ssh/", "~/.aws/", "~/.gnupg/", "~/.config/gcloud/", "~/.kube/",
               "~/.docker/config.json", "~/.azure/"]


def repo_key(cwd: str) -> str:
    """The same key for every folder in one checkout."""
    return run_git(cwd, "rev-parse", "--show-toplevel") or os.path.realpath(cwd)


def use_tilde(path: str) -> str:
    """Write a leading $HOME or ${HOME} as ~."""
    return re.sub(r"^\$(HOME|\{HOME\})(?=/|$)", "~", path)


@dataclass
class Shell:
    """What earlier commands in the line changed, for one (sub)shell."""
    cwd: str
    branches: dict[str, str] = field(default_factory=dict)  # repo_key() -> branch switched to
    created: set[str] = field(default_factory=set)

    def copy(self) -> Shell:
        return Shell(self.cwd, dict(self.branches), set(self.created))

    def branch(self, cwd: str) -> str | None:
        switched = self.branches.get(repo_key(cwd)) if self.branches else None
        return switched or run_git(cwd, "symbolic-ref", "--short", "-q", "HEAD")


@dataclass(frozen=True)
class GitCall:
    args: list[str]  # subcommand and what follows it
    cwd: str
    config: list[str]  # values of -c


def parse_git(words: tuple[str, ...], cwd: str) -> GitCall | None:
    if not words or os.path.basename(words[0]) != "git":
        return None
    rest, i = list(words[1:]), 0
    config: list[str] = []
    while i < len(rest) and rest[i].startswith("-"):
        if rest[i] in {"-C", "-c", "--git-dir", "--work-tree"} and i + 1 < len(rest):
            if rest[i] == "-C":
                cwd = os.path.join(cwd, os.path.expanduser(use_tilde(rest[i + 1])))
            elif rest[i] == "-c":
                config.append(rest[i + 1])
            i += 1
        i += 1
    return GitCall(rest[i:], cwd, config)


def run_git(cwd: str, *args: str) -> str | None:
    try:
        out = subprocess.run(["git", "-C", cwd, *args], capture_output=True, text=True,
                             timeout=GIT_TIMEOUT_S, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return out.stdout.strip() if out.returncode == 0 else None


def change_folder(words: tuple[str, ...], shell: Shell) -> None:
    targets = [w for w in words[1:] if not w.startswith("-")]
    target = targets[0] if targets else "~"
    if "-" in words[1:] or "git rev-parse" in target:
        return  # `cd -` is unknown, and `cd $(git rev-parse --show-toplevel)` stays in the repo
    shell.cwd = os.path.join(shell.cwd, os.path.expanduser(use_tilde(target)))


def track_branch(call: GitCall, shell: Shell) -> None:
    """Remember the branch `git switch` or `git checkout` moves to."""
    if not call.args or call.args[0] not in {"switch", "checkout"}:
        return
    args, creates = call.args[1:], set("cC") if call.args[0] == "switch" else set("bB")
    if "--" in args:
        return  # restores files
    plain = [a for a in args if not a.startswith("-")]
    short = "".join(a[1:] for a in args if a.startswith("-") and not a.startswith("--"))
    creating = bool(creates & set(short)) or bool({"--create", "--force-create", "--orphan"} & set(args))
    if not plain:
        return
    name = plain[0]
    if creating:
        shell.created.add(name)
    elif "d" in short or "--detach" in args:
        name = DETACHED
    elif call.args[0] == "checkout" and (len(plain) > 1 or not (
            name in shell.created or run_git(call.cwd, "show-ref", "--verify", f"refs/heads/{name}"))):
        return  # names a file, or something that isn't a local branch
    shell.branches[repo_key(call.cwd)] = name


def skips_commit_hooks(args: list[str]) -> bool:
    """True if `git commit` args include --no-verify or its short form -n."""
    words = iter(args)
    for arg in words:
        if arg == "--":
            break
        if arg == "--no-verify":
            return True
        if arg in COMMIT_LONG_VALUE:
            next(words, None)
        elif arg.startswith("-") and not arg.startswith("--"):
            for i, letter in enumerate(arg[1:], start=1):
                if letter == "n":
                    return True
                if letter in COMMIT_ATTACHED_VALUE:
                    if i == len(arg) - 1 and letter in COMMIT_NEXT_VALUE:
                        next(words, None)
                    break  # the rest of the cluster is this option's value, e.g. -m"note"
    return False


def has_git_hooks(cwd: str) -> bool:
    """True if the repo has a git hook installed, or if that can't be told. `git init` adds only *.sample files."""
    folder = run_git(cwd, "rev-parse", "--path-format=absolute", "--git-path", "hooks")
    if folder is None:
        return True
    return os.path.isdir(folder) and any(not name.endswith(".sample") for name in os.listdir(folder))


def check_hooks_path(call: GitCall) -> str | None:
    # With no hook installed there is nothing to skip, and /ship and /steward accept no other form of commit.
    if call.args and call.args[0] in {"commit", "push"} \
            and any(c.split("=", 1)[0].lower() == "core.hookspath" for c in call.config) \
            and has_git_hooks(call.cwd):
        return "Overriding core.hooksPath skips git hooks and is blocked. Fix whatever the hook reports instead."
    return None


def check_commit(call: GitCall, shell: Shell) -> str | None:
    if not call.args or call.args[0] != "commit":
        return None
    if skips_commit_hooks(call.args[1:]):
        return ("Skipping commit hooks (--no-verify / -n) is blocked. "
                "Fix whatever the hook reports instead.")
    branch = shell.branch(call.cwd)
    if branch not in PROTECTED_BRANCHES:
        return None
    if run_git(call.cwd, "rev-parse", "--verify", "-q", "HEAD") is None:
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


def check_push(call: GitCall, shell: Shell) -> tuple[str, str] | None:
    """Return (decision, reason) for a git push, or None to allow."""
    args = call.args
    if not args or args[0] != "push":
        return None
    flags = [a for a in args[1:] if a.startswith("-")]
    positional = [a for a in args[1:] if not a.startswith("-")]
    short = "".join(f[1:] for f in flags if not f.startswith("--"))
    refspecs = positional[1:]
    branch = shell.branch(call.cwd)

    if "--no-verify" in flags:  # for push, -n means --dry-run, so only the long form counts
        return "deny", "Skipping push hooks (--no-verify) is blocked. Fix whatever the hook reports instead."
    if "--force" in flags or "f" in short or any(r.startswith("+") for r in refspecs):
        return "deny", ("Force push is blocked. Push new commits instead, or tell the user "
                        "why the history needs rewriting.")
    if "--delete" in flags or "d" in short or any(r.startswith(":") for r in refspecs):
        return "deny", "Deleting a remote branch is blocked. Tell the user which branch to delete."
    if "--mirror" in flags or "--all" in flags:
        return "deny", "Pushing all branches or mirroring is blocked; push one feature branch."

    targets = [refspec_targets(r, branch) for r in refspecs] if refspecs else [branch]
    hit = next((t for t in targets if t in PROTECTED_BRANCHES), None)
    if hit:
        return "deny", (f"Pushing to '{hit}' is blocked. Push a feature branch and open a pull request.")
    if any(f.startswith("--force-with-lease") or f == "--force-if-includes" for f in flags):
        return "deny", ("Rewriting remote history (--force-with-lease) is blocked. Push new commits "
                        "instead, or tell the user why the history needs rewriting.")
    return None


def uncommitted(cwd: str, *, untracked: bool) -> list[str]:
    """Paths with staged or unstaged changes; untracked ones too if asked."""
    out = run_git(cwd, "status", "--porcelain", "--untracked-files=" + ("all" if untracked else "no"))
    return [line.split(maxsplit=1)[1] for line in (out or "").splitlines() if line.strip()]


def discards_work(call: GitCall) -> bool | None:
    """None if the call keeps the working tree. Otherwise whether untracked files are at risk too."""
    if not call.args:
        return None
    name, args = call.args[0], call.args[1:]
    short = "".join(a[1:] for a in args if a.startswith("-") and not a.startswith("--"))
    forced = "f" in short or "--force" in args
    if name == "reset" and "--hard" in args:
        return False
    if name == "clean" and forced and "n" not in short and "--dry-run" not in args:
        return True
    if name == "checkout" and ("--" in args or "." in args or forced):
        return False
    if name == "restore" and ({"-W", "--worktree"} & set(args) or not {"-S", "--staged"} & set(args)):
        return False
    if name == "switch" and ("--discard-changes" in args or forced):
        return False
    return None


def check_discard(call: GitCall) -> str | None:
    untracked = discards_work(call)
    if untracked is None:
        return None
    changed = uncommitted(call.cwd, untracked=untracked)
    if not changed:
        return None
    shown = ", ".join(changed[:5]) + (f" and {len(changed) - 5} more" if len(changed) > 5 else "")
    return (f"`git {call.args[0]}` here would throw away uncommitted changes ({shown}). "
            "Commit or stash them first, or tell the user what would be lost.")


RISKY_RM_TARGETS = {"/", "/*", "~", "~/", "~/*", ".", "./", "./*", "..", "../", "*", ".*"}
EMPTY_VARIABLE = re.compile(r"^\$\{?\w+\}?(/|$)")  # "$DIR/x" is "/x" when DIR is empty; ${DIR:?} stops instead


def is_recursive(flags: list[str]) -> bool:
    return any(f == "--recursive" or (not f.startswith("--") and bool(set("rR") & set(f))) for f in flags)


def check_rm(words: tuple[str, ...], cwd: str) -> str | None:
    if not words or os.path.basename(words[0]) != "rm":
        return None
    if not is_recursive([w for w in words[1:] if w.startswith("-") and w != "-"]):
        return None
    here = os.path.realpath(cwd)
    top = run_git(cwd, "rev-parse", "--show-toplevel")
    home = os.path.realpath(os.path.expanduser("~"))
    for target in (use_tilde(w) for w in words[1:] if not w.startswith("-")):
        if target in RISKY_RM_TARGETS:
            return f"`rm -r {target}` is blocked: it deletes far more than intended. Name the exact folder."
        if EMPTY_VARIABLE.match(target):
            return (f"`rm -r {target}` is blocked: if the variable is empty this deletes from /. "
                    "Write ${VAR:?} so the shell stops on an empty value.")
        if "$" in target or "*" in target:
            continue  # can't resolve it here
        path = os.path.realpath(os.path.join(cwd, os.path.expanduser(target)))
        if path in {home, top, here} or here.startswith(path + os.sep) or os.path.exists(os.path.join(path, ".git")):
            return (f"`rm -r {target}` is blocked: it deletes a whole repo, the home folder or the folder "
                    "you are in. Name the exact folder inside it; for a worktree use `git worktree remove`.")
    return None


def is_secret_path(token: str) -> bool:
    expanded = use_tilde(token).replace(os.path.expanduser("~"), "~", 1)
    if any(expanded.startswith(d) or expanded == d.rstrip("/") for d in SECRET_DIRS):
        return True
    name = os.path.basename(token.rstrip("/"))
    if name in SECRET_NAME_ALLOWED:
        return False
    if name.startswith(".") and fnmatch.fnmatch(".env", name):
        return True  # a glob such as .env*
    return any(fnmatch.fnmatch(name, p) for p in SECRET_NAME_PATTERNS)


def files_read(words: tuple[str, ...]) -> Iterator[str]:
    """Arguments of a reading or copying command that may name a file it reads."""
    name = os.path.basename(words[0])
    plain: list[str] = []
    pattern_given = name not in PATTERN_FIRST
    into_folder = False
    args = iter(words[1:])
    for arg in args:
        if not arg.startswith("-") or arg == "-":
            plain.append(arg)
            continue
        if arg.startswith("--") and "=" in arg:
            option, value = arg.split("=", 1)
            if option not in SKIP_VALUE_LONG:
                yield value  # --file=.env
            continue
        last = "" if arg.startswith("--") else arg[-1]
        if name == "jq" and arg in JQ_VARIABLES:
            next(args, None)
            value = next(args, "")
            if JQ_VARIABLES[arg]:
                yield value
        elif (last and last in PATTERN_OPTION.get(name, "")) or arg == "--regexp":
            pattern_given = True
            next(args, None)
        elif name in PATTERN_FIRST and (last == "f" or arg == "--file"):
            pattern_given = True
            yield next(args, "")
        elif (last and last in SKIP_VALUE.get(name, "")) or arg in SKIP_VALUE_LONG:
            next(args, None)
        elif (last and last in FILE_VALUE.get(name, "")) or arg in FILE_VALUE_LONG:
            yield next(args, "")
        elif name in COPIERS and arg in {"-t", "--target-directory"}:
            into_folder = True
            next(args, None)
    if plain and plain[0] in SUBCOMMANDS.get(name, ()):
        plain = plain[1:]
    if name in COPIERS and not into_folder:
        plain = plain[:-1]
    yield from plain if pattern_given else plain[1:]


def check_secrets(command: Command, call: GitCall | None) -> str | None:
    candidates = list(command.reads)
    if call and call.args and call.args[0] in {"show", "cat-file"}:
        candidates += [a.split(":", 1)[1] for a in call.args[1:] if ":" in a]
    elif command.words and os.path.basename(command.words[0]) in READERS | COPIERS:
        candidates += files_read(command.words)
    for candidate in candidates:
        if is_secret_path(candidate):
            return (f"Reading '{candidate}' is blocked: credential files end up in plaintext "
                    "transcripts. Ask the user for the variable or setting name instead.")
    return None


def decide(command: str, cwd: str) -> tuple[str, str] | None:
    """Return ("deny", reason), or None to leave the command to the normal permission flow."""
    try:
        commands = scan(command)
    except DepthError as error:
        return "deny", f"This command has {error}, too deep to check. Split it into simpler commands."
    except ScanError:
        commands = rough_scan(command)
    shells: dict[tuple[int, ...], Shell] = {(): Shell(cwd)}

    def shell_for(scope: tuple[int, ...]) -> Shell:
        if scope not in shells:  # a subshell starts from its parent's state and never changes it
            shells[scope] = shell_for(scope[:-1]).copy()
        return shells[scope]

    for item in commands:
        shell = shell_for(item.scope)
        call = parse_git(item.words, shell.cwd)
        reason = check_secrets(item, call)
        if reason:
            return "deny", reason
        if item.words and item.words[0] == "cd":
            change_folder(item.words, shell)
        reason = check_rm(item.words, shell.cwd) or check_github(item)
        if reason:
            return "deny", reason
        if call is None:
            continue
        reason = (check_hooks_path(call) or check_commit(call, shell) or check_discard(call)
                  or check_staging(call.args, call.cwd, is_secret_path))
        if reason:
            return "deny", reason
        push = check_push(call, shell)
        if push:
            return push
        track_branch(call, shell)
    return None


def emit(decision: str, reason: str) -> int:
    print(json.dumps({"hookSpecificOutput": {
        "hookEventName": "PreToolUse",
        "permissionDecision": decision,
        "permissionDecisionReason": reason,
    }}))
    return 0


def main() -> int:
    try:
        event = json.load(sys.stdin)
        command = (event.get("tool_input") or {}).get("command") or ""
        found = decide(command, event.get("cwd") or os.getcwd())
    except Exception as error:  # noqa: BLE001 - a bug here must not block every command
        print(f"bash_guard: internal error, command allowed ({type(error).__name__}: {error})", file=sys.stderr)
        return 0
    return emit(*found) if found else 0


if __name__ == "__main__":
    sys.exit(main())
