"""What the two test guards share: test file names, the base commit, diff_guard, session state.

Not a hook. test_weakening_guard.py and weakening_edit_guard.py import it.
"""
from __future__ import annotations

import hashlib
import importlib.util
import os
import re
import subprocess
import sys
from pathlib import Path
from types import ModuleType

GIT_TIMEOUT_S = 10
BASE_BRANCHES = ("main", "master", "origin/main", "origin/master")

TEST_FILE = re.compile(
    r"(^|/)(tests?/|test_[^/]*\.py$|[^/]*_test\.py$|conftest\.py$"
    r"|[^/]*\.(test|spec)\.[jt]sx?$|[^/]*_test\.go$|[^/]*\.bats$)"
)


def git_bytes(cwd: str, *args: str) -> bytes | None:
    """Output of a git command, or None if it failed or took too long."""
    try:
        out = subprocess.run(["git", "-C", cwd, *args], capture_output=True, timeout=GIT_TIMEOUT_S, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return out.stdout if out.returncode == 0 else None


def git(cwd: str, *args: str) -> str | None:
    out = git_bytes(cwd, *args)
    return None if out is None else out.decode("utf-8", "surrogateescape")


def base_commit(cwd: str) -> tuple[str, str]:
    """Where this branch split from main/master, so committed weakening is caught too."""
    for ref in BASE_BRANCHES:
        merge_base = git(cwd, "merge-base", "HEAD", ref)
        if merge_base:
            return merge_base.strip(), f"where this branch split from {ref}"
    return "HEAD", "HEAD"


def once_per_session(hook: str, session_id: str, text: str) -> bool:
    """True the first time this hook has this text to say in this session."""
    digest = hashlib.sha256(text.encode("utf-8", "surrogateescape")).hexdigest()
    folder = Path.home() / ".cache" / "claude-hooks" / hook
    folder.mkdir(parents=True, exist_ok=True)
    state = folder / f"{re.sub(r'[^A-Za-z0-9_-]', '_', session_id)}.txt"
    seen = state.read_text().splitlines() if state.exists() else []
    if digest in seen:
        return False
    with state.open("a") as fh:
        fh.write(digest + "\n")
    return True


def load_diff_guard() -> ModuleType | None:
    """pytest-expert's detector: the installed skill first, then the copy beside this folder."""
    override = os.environ.get("DIFF_GUARD_DIR")
    folders = [Path(override)] if override else [
        Path.home() / ".claude/skills/pytest-expert/scripts",
        Path(__file__).resolve().parents[1] / "pytest-expert/scripts",
    ]
    path = next((f / "diff_guard.py" for f in folders if (f / "diff_guard.py").is_file()), None)
    spec = importlib.util.spec_from_file_location("diff_guard", path) if path else None
    if spec is None or spec.loader is None:
        return None
    module = importlib.util.module_from_spec(spec)
    sys.modules["diff_guard"] = module  # dataclasses look their module up here
    try:
        spec.loader.exec_module(module)
    except Exception:  # noqa: BLE001 - the callers tell the user it could not be loaded
        del sys.modules["diff_guard"]
        return None
    return module
