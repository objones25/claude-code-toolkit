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
# diff_guard's CONFIG_FILES, repeated so that other files need no import. A test compares them.
CONFIG_FILES = frozenset({
    ".coveragerc", ".coveragerc.toml", ".pytest.ini", ".pytest.toml", "pyproject.toml",
    "pytest.ini", "pytest.toml", "setup.cfg", "tox.ini",
})
LINE_CHARS_MAX = 300
LINES_MAX = 20


class DetectorUnavailable(RuntimeError):
    """diff_guard.py could not be found or loaded. The message is for the user."""


def is_python_check(name: str) -> bool:
    """A Python test file, or a config that decides what pytest or coverage checks."""
    return bool(name.endswith(".py") and TEST_FILE.search(name)) or name.rsplit("/", 1)[-1] in CONFIG_FILES


def bullets(lines: list[str]) -> str:
    """The lines as a list, kept short: one finding can quote a whole expected value."""
    shown = [line if len(line) <= LINE_CHARS_MAX else line[:LINE_CHARS_MAX] + "..." for line in lines[:LINES_MAX]]
    if len(lines) > LINES_MAX:
        shown.append(f"and {len(lines) - LINES_MAX} more")
    return "".join(f"\n- {line}" for line in shown)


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
    """Where this branch split from main/master, so committed weakening is caught too.

    The newest split point wins: the local main is often behind the origin/main a branch came from.
    """
    best, label = "", ""
    for ref in BASE_BRANCHES:
        split = (git(cwd, "merge-base", "HEAD", ref) or "").strip()
        if not split or split == best:
            continue
        if not best or git(cwd, "merge-base", "--is-ancestor", best, split) is not None:
            best, label = split, f"where this branch split from {ref}"
    return (best, label) if best else ("HEAD", "HEAD")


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


def load_diff_guard() -> ModuleType:
    """pytest-expert's detector: the installed skill first, then the copy beside this folder.

    Raises DetectorUnavailable.
    """
    override = os.environ.get("DIFF_GUARD_DIR")
    folders = [Path(override)] if override else [
        Path.home() / ".claude/skills/pytest-expert/scripts",
        Path(__file__).resolve().parents[1] / "pytest-expert/scripts",
    ]
    path = next((f / "diff_guard.py" for f in folders if (f / "diff_guard.py").is_file()), None)
    spec = importlib.util.spec_from_file_location("diff_guard", path) if path else None
    if spec is None or spec.loader is None:
        raise DetectorUnavailable("Python test changes are not being checked: diff_guard.py was not found. "
                                  "Install the pytest-expert skill to fix this.")
    module = importlib.util.module_from_spec(spec)
    sys.modules["diff_guard"] = module  # dataclasses look their module up here
    try:
        spec.loader.exec_module(module)
    except Exception as error:  # any failure to load means the same thing to the callers
        del sys.modules["diff_guard"]
        version = ".".join(map(str, sys.version_info[:2]))
        raise DetectorUnavailable(f"Python test changes are not being checked: {path} does not load on Python {version} "
                                  f"({type(error).__name__}: {error}).") from error
    return module
