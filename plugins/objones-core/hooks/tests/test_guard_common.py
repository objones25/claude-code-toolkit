"""guard_common holds what the two test guards share."""
from __future__ import annotations

import guard_common
import pytest
from conftest import git


@pytest.fixture(autouse=True)
def temporary_home(monkeypatch, tmp_path):
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.delenv("DIFF_GUARD_DIR", raising=False)


def test_load_diff_guard_finds_the_repo_copy():
    assert hasattr(guard_common.load_diff_guard(), "compare")


def test_load_diff_guard_says_when_it_is_absent(monkeypatch, tmp_path):
    monkeypatch.setenv("DIFF_GUARD_DIR", str(tmp_path))
    with pytest.raises(guard_common.DetectorUnavailable, match="Install the pytest-expert skill"):
        guard_common.load_diff_guard()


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
