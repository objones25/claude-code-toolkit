"""Block `git add` and `git commit` from taking in ML artifacts, large files or secrets.

Called by bash_guard.py for every git command. `git add` is checked against the files it
would stage, so `git add -A && git commit` is caught at the add. `git commit` is checked
against what is already staged, plus tracked changes when -a is given. Standard library only.
"""
from __future__ import annotations

import os
import re
import subprocess
from collections.abc import Callable, Iterable

GIT_TIMEOUT_S = 5
MAX_FILES = 500  # files checked per command; the rest pass
ARTIFACT_MB = 1  # ML artifacts above this are blocked
ANY_FILE_MB = 10  # any file above this is blocked
SCAN_BYTES = 1_000_000  # bytes of each file searched for secrets
ARTIFACT_SUFFIXES = {
    ".pt", ".pth", ".ckpt", ".safetensors", ".onnx", ".gguf", ".h5", ".hdf5", ".pkl", ".pickle",
    ".joblib", ".npy", ".npz", ".parquet", ".arrow", ".tfrecord",
}
SECRET_PATTERNS = {
    "an Anthropic or OpenAI API key": re.compile(r"\bsk-(?:ant-|proj-)?[A-Za-z0-9_-]{32,}"),
    "a Hugging Face token": re.compile(r"\bhf_[A-Za-z0-9]{30,}"),
    "a GitHub token": re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{36,}|github_pat_[A-Za-z0-9_]{60,})"),
    "an AWS access key": re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    "a W&B API key": re.compile(r"WANDB_API_KEY\s*[=:]\s*['\"]?[0-9a-f]{40}"),
    "a private key": re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
}
ADD_ALL = {"-A", "--all", "-u", "--update", "--no-ignore-removal"}


def git_lines(cwd: str, *args: str) -> list[str]:
    try:
        out = subprocess.run(["git", "-C", cwd, *args], capture_output=True, text=True,
                             timeout=GIT_TIMEOUT_S, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return []
    return out.stdout.splitlines() if out.returncode == 0 else []


def files_to_add(args: list[str], cwd: str) -> list[str]:
    """Files `git add <args>` would stage, as paths relative to the repo root."""
    flags = {a for a in args if a.startswith("-")}
    # With no path, these flags take in the whole repo, even from a subfolder.
    paths = [a for a in args if not a.startswith("-")] or ([":/"] if flags & ADD_ALL else [])
    if not paths or {"-n", "--dry-run"} & flags:
        return []
    kinds = ["--modified"] if {"-u", "--update"} & flags else ["--modified", "--others"]
    ignore = [] if {"-f", "--force"} & flags else ["--exclude-standard"]
    return git_lines(cwd, "ls-files", "--full-name", *kinds, *ignore, "--", *paths)


def files_to_commit(args: list[str], cwd: str) -> list[str]:
    staged = git_lines(cwd, "diff", "--cached", "--name-only", "--diff-filter=ACMR")
    short = "".join(a[1:] for a in args if a.startswith("-") and not a.startswith("--"))
    if "--all" in args or ("a" in short and "m" not in short.split("a")[0]):
        staged += git_lines(cwd, "diff", "--name-only", "--diff-filter=M")
    return staged


def problem(path: str, is_secret_name: Callable[[str], bool]) -> str | None:
    if is_secret_name(path):
        return f"{path} looks like a credential file"
    try:
        size_mb = os.path.getsize(path) / 1_000_000
    except OSError:
        return None
    if os.path.splitext(path)[1].lower() in ARTIFACT_SUFFIXES and size_mb > ARTIFACT_MB:
        return f"{path} is an ML artifact ({size_mb:.1f} MB)"
    if size_mb > ANY_FILE_MB:
        return f"{path} is {size_mb:.0f} MB"
    try:
        with open(path, encoding="utf-8", errors="ignore") as handle:
            text = handle.read(SCAN_BYTES)
    except OSError:
        return None
    for what, pattern in SECRET_PATTERNS.items():
        if pattern.search(text):
            return f"{path} contains what looks like {what}"
    return None


def first_problem(paths: Iterable[str], root: str, is_secret_name: Callable[[str], bool]) -> str | None:
    for i, rel in enumerate(dict.fromkeys(paths)):
        if i >= MAX_FILES:
            return None
        found = problem(os.path.join(root, rel), is_secret_name)
        if found:
            return found.replace(root + os.sep, "")
    return None


def check_staging(args: list[str], cwd: str, is_secret_name: Callable[[str], bool] = lambda _: False) -> str | None:
    """A reason to deny this git call, or None. `args` starts with the subcommand."""
    if not args or args[0] not in {"add", "commit"}:
        return None
    roots = git_lines(cwd, "rev-parse", "--show-toplevel")
    if not roots:
        return None
    files = files_to_add(args[1:], cwd) if args[0] == "add" else files_to_commit(args[1:], cwd)
    found = first_problem(files, roots[0], is_secret_name)
    if found is None:
        return None
    return (f"`git {args[0]}` blocked: {found}. Keep model weights, datasets and secrets out of git: "
            "add the path to .gitignore (and `git rm --cached` it if staged), store large files "
            "elsewhere, and read secrets from environment variables.")
