"""test_weakening_guard reports lost assertions, including whole test files that were deleted."""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest
from conftest import TEST_BODY, git

DELETED_A = "tests/test_a.py: 2 fewer assertion line(s) than at the base"


def event(repo: Path, **fields) -> dict:
    return {"hook_event_name": "Stop", "cwd": str(repo), "session_id": "s", **fields}


def context(result: subprocess.CompletedProcess[str]) -> str:
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout)["hookSpecificOutput"]["additionalContext"] if result.stdout else ""


def test_reports_a_deleted_test_file(repo, run_hook):
    (repo / "tests/test_a.py").unlink()
    assert DELETED_A in context(run_hook("test_weakening_guard", event(repo)))


def test_reports_a_deletion_that_was_committed(repo, run_hook):
    git(repo, "rm", "-q", "tests/test_a.py")
    git(repo, "commit", "-qm", "x")
    assert DELETED_A in context(run_hook("test_weakening_guard", event(repo)))


@pytest.mark.parametrize("key", ["diff.noprefix", "diff.mnemonicPrefix"])
def test_user_diff_settings_do_not_hide_a_deletion(repo, run_hook, key):
    git(repo, "config", key, "true")
    (repo / "tests/test_a.py").unlink()
    assert DELETED_A in context(run_hook("test_weakening_guard", event(repo)))


@pytest.mark.parametrize("name", ["tests/test_é.py", "tests/test_a b.py"])
def test_reports_deleted_files_with_unusual_names(main_repo, run_hook, name):
    (main_repo / name).write_text(TEST_BODY.format(name="odd"))
    git(main_repo, "add", ".")
    git(main_repo, "commit", "-qm", "odd name")
    git(main_repo, "switch", "-qc", "feat/y")
    (main_repo / name).unlink()
    assert f"- {name}: 2 fewer assertion line(s)" in context(run_hook("test_weakening_guard", event(main_repo)))


def test_reports_a_weakened_file_beside_a_deleted_one(repo, run_hook):
    (repo / "tests/test_a.py").unlink()
    (repo / "tests/test_b.py").write_text("def test_b():\n    assert 1 == 1\n")
    found = context(run_hook("test_weakening_guard", event(repo)))
    assert DELETED_A in found
    assert "tests/test_b.py: 1 fewer assertion line(s)" in found


def test_deleting_a_source_file_is_not_reported(main_repo, run_hook):
    (main_repo / "src").mkdir()
    (main_repo / "src/app.py").write_text("def f(x):\n    assert x\n")
    git(main_repo, "add", ".")
    git(main_repo, "commit", "-qm", "source")
    (main_repo / "src/app.py").unlink()
    assert run_hook("test_weakening_guard", event(main_repo)).stdout == ""


def test_same_findings_are_reported_once_per_session(repo, run_hook):
    (repo / "tests/test_b.py").write_text("def test_b():\n    assert 1 == 1\n")
    assert context(run_hook("test_weakening_guard", event(repo)))
    assert run_hook("test_weakening_guard", event(repo)).stdout == ""


def test_stop_hook_active_stays_silent(repo, run_hook):
    (repo / "tests/test_b.py").write_text("def test_b():\n    assert 1 == 1\n")
    assert run_hook("test_weakening_guard", event(repo, stop_hook_active=True)).stdout == ""
