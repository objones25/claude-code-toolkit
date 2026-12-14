"""Shared fixtures: throwaway git repos, and a runner that calls a hook the way Claude Code does."""
from __future__ import annotations

import json
import os
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path

import pytest

HOOKS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HOOKS))

RunHook = Callable[..., "subprocess.CompletedProcess[str]"]
TEST_BODY = "def test_{name}():\n    assert 1 == 1\n    assert 2 == 2\n"


@pytest.fixture(autouse=True)
def isolated_git(monkeypatch: pytest.MonkeyPatch) -> None:
    """Keep the developer's git settings and repo variables out of the tests."""
    for name in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    monkeypatch.setenv("GIT_CONFIG_SYSTEM", os.devnull)


def git(cwd: Path, *args: str) -> str:
    out = subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True, timeout=30, check=True)
    return out.stdout


def _new_repo(path: Path) -> Path:
    (path / "tests").mkdir(parents=True)
    for name in ("a", "b"):
        (path / "tests" / f"test_{name}.py").write_text(TEST_BODY.format(name=name))
    git(path, "init", "-q", "-b", "main")
    git(path, "config", "user.name", "Test")
    git(path, "config", "user.email", "test@example.com")
    git(path, "add", ".")
    git(path, "commit", "-qm", "first")
    return path


@pytest.fixture
def main_repo(tmp_path: Path) -> Path:
    """A repo with one commit, checked out on main."""
    return _new_repo(tmp_path / "main-repo")


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    """A repo with one commit on main, checked out on feat/x."""
    path = _new_repo(tmp_path / "repo")
    git(path, "switch", "-qc", "feat/x")
    return path


@pytest.fixture
def run_hook(tmp_path: Path) -> RunHook:
    """Run hooks/<name>.py with the event on stdin and HOME in a temporary folder."""
    home = tmp_path / "home"
    home.mkdir()

    def run(name: str, event: dict, **env: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run([sys.executable, str(HOOKS / f"{name}.py")], input=json.dumps(event),
                              capture_output=True, text=True, timeout=30, check=False,
                              env={**os.environ, "HOME": str(home), **env})

    return run
