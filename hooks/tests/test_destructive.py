"""bash_guard blocks commands that lose uncommitted work or delete far too much."""
from __future__ import annotations

from pathlib import Path

import bash_guard
import pytest


def decision(command: str, cwd: Path) -> str:
    found = bash_guard.decide(command, str(cwd))
    return found[0] if found else "allow"


@pytest.mark.parametrize("command", [
    "git reset --hard",
    "git reset --hard HEAD~1",
    "git checkout -- tests/a.py",
    "git checkout .",
    "git checkout -f main",
    "git restore tests/a.py",
    "git restore --worktree --staged tests/a.py",
    "git switch --discard-changes main",
])
def test_discarding_changes_is_denied_when_the_tree_is_dirty(repo, command):
    (repo / "tests/test_a.py").write_text("changed\n")
    assert decision(command, repo) == "deny"


@pytest.mark.parametrize("command", [
    "git reset --hard",
    "git checkout -- tests/a.py",
    "git restore --staged tests/a.py",
    "git reset --soft HEAD~1",
    "git clean -n",
])
def test_safe_or_clean_cases_are_allowed(repo, command):
    assert decision(command, repo) == "allow"


def test_clean_is_denied_only_with_untracked_files(repo):
    assert decision("git clean -fd", repo) == "allow"
    (repo / "notes.txt").write_text("keep me\n")
    assert decision("git clean -fd", repo) == "deny"
    assert decision("git reset --hard", repo) == "allow"  # reset leaves untracked files alone


def test_reason_names_the_files(repo):
    (repo / "tests/test_a.py").write_text("changed\n")
    found = bash_guard.decide("git reset --hard", str(repo))
    assert found is not None
    assert "tests/test_a.py" in found[1]


@pytest.mark.parametrize(("command", "expected"), [
    ("rm -rf /", "deny"),
    ("rm -rf ~", "deny"),
    ("rm -rf ~/", "deny"),
    ("rm -rf $HOME", "deny"),
    ("rm -rf .", "deny"),
    ("rm -rf ..", "deny"),
    ("rm -rf *", "deny"),
    ('rm -rf "$BUILD_DIR/"', "deny"),
    ("rm -rf ${OUT}/cache", "deny"),
    ('rm -rf "${OUT:?}/cache"', "allow"),
    ("rm -r tests", "allow"),
    ("rm -rf build dist", "allow"),
    ("rm -f .", "allow"),  # not recursive, rm refuses folders anyway
    ("rm -rf tests/../..", "deny"),
    ("cd tests && rm -rf ..", "deny"),
    ("rm --recursive --force tests", "allow"),
])
def test_rm(repo, command, expected):
    assert decision(command, repo) == expected


def test_rm_of_the_repo_root_by_path_is_denied(repo, tmp_path):
    assert decision(f"rm -rf {repo}", tmp_path) == "deny"
    assert decision(f"rm -rf {repo}/tests", tmp_path) == "allow"
