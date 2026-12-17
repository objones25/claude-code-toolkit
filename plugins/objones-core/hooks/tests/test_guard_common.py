"""guard_common holds what the two test guards share."""
from __future__ import annotations

import importlib.util
import shutil

import guard_common
import pytest
from conftest import git


@pytest.fixture(autouse=True)
def temporary_home(monkeypatch, tmp_path):
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.delenv("DIFF_GUARD_DIR", raising=False)


def test_load_diff_guard_finds_the_repo_copy():
    assert hasattr(guard_common.load_diff_guard(), "compare")


def test_load_diff_guard_works_from_a_hand_copied_install(tmp_path):
    hooks, scripts = tmp_path / ".claude/hooks", tmp_path / ".claude/skills/pytest-expert/scripts"
    hooks.mkdir(parents=True)
    scripts.mkdir(parents=True)
    copy = hooks / "guard_common.py"
    shutil.copy(guard_common.__file__, copy)
    (scripts / "diff_guard.py").write_text("installed_by_hand = True\n")
    spec = importlib.util.spec_from_file_location("copied_guard_common", copy)
    assert spec and spec.loader
    copied = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(copied)
    assert copied.load_diff_guard().installed_by_hand


def test_load_diff_guard_says_when_it_is_absent(monkeypatch, tmp_path):
    monkeypatch.setenv("DIFF_GUARD_DIR", str(tmp_path))
    with pytest.raises(guard_common.DetectorUnavailable, match="Install the pytest-expert skill"):
        guard_common.load_diff_guard()


def test_the_missing_detector_message_says_where_it_looked(monkeypatch, tmp_path):
    monkeypatch.setenv("DIFF_GUARD_DIR", str(tmp_path / "wrong"))
    with pytest.raises(guard_common.DetectorUnavailable, match="DIFF_GUARD_DIR") as caught:
        guard_common.load_diff_guard()
    assert str(tmp_path / "wrong") in str(caught.value)


def test_load_diff_guard_says_why_it_cannot_be_imported(monkeypatch, tmp_path):
    (tmp_path / "diff_guard.py").write_text("raise RuntimeError('broken')\n")
    monkeypatch.setenv("DIFF_GUARD_DIR", str(tmp_path))
    with pytest.raises(guard_common.DetectorUnavailable, match="RuntimeError: broken"):
        guard_common.load_diff_guard()


def test_base_is_the_newest_split_point(main_repo):
    """After a fetch, a worktree made from origin/main is ahead of the local main."""
    first = git(main_repo, "rev-parse", "HEAD").strip()
    git(main_repo, "switch", "-qc", "feat/z")
    git(main_repo, "commit", "-q", "--allow-empty", "-m", "upstream")
    newest = git(main_repo, "rev-parse", "HEAD").strip()
    git(main_repo, "update-ref", "refs/remotes/origin/main", newest)
    git(main_repo, "commit", "-q", "--allow-empty", "-m", "mine")
    assert guard_common.base_commit(str(main_repo)) == (newest, "where this branch split from origin/main")
    git(main_repo, "update-ref", "refs/remotes/origin/main", first)  # now the local main is the newer one
    git(main_repo, "update-ref", "refs/heads/main", newest)
    assert guard_common.base_commit(str(main_repo)) == (newest, "where this branch split from main")


def test_once_per_session():
    assert guard_common.once_per_session("h", "s", "x")
    assert not guard_common.once_per_session("h", "s", "x")
    assert guard_common.once_per_session("h", "s", "y")
    assert guard_common.once_per_session("h", "other", "x")
