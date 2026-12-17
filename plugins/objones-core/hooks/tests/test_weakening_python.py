"""test_weakening_guard uses pytest-expert's diff_guard for Python tests and configs."""
from __future__ import annotations

import json

import pytest
from conftest import git
from test_weakening import context, event

HOOK = "test_weakening_guard"
BODY = "def test_c():\n    assert f(2) == 4\n\ndef test_d():\n    assert f(3) == 9\n"


@pytest.fixture
def project(main_repo):
    (main_repo / "tests/test_c.py").write_text(BODY)
    (main_repo / "pyproject.toml").write_text('[tool.pytest.ini_options]\naddopts = "-q"\n')
    git(main_repo, "add", ".")
    git(main_repo, "commit", "-qm", "c")
    git(main_repo, "switch", "-qc", "feat/y")
    return main_repo


@pytest.mark.parametrize("commit", [False, True])
@pytest.mark.parametrize(("old", "new", "code"), [
    ("== 4", "== 5", "EXPECTATION_CHANGED"),
    ("assert f(2) == 4", "assert f(2)", "ASSERT_WEAKENED"),
])
def test_reports_a_loosened_assertion(project, run_hook, old, new, code, commit):
    (project / "tests/test_c.py").write_text(BODY.replace(old, new))
    if commit:
        git(project, "commit", "-qam", "x")
    found = context(run_hook(HOOK, event(project)))
    assert code in found
    assert "tests/test_c.py" in found


def test_reports_from_a_subfolder(project, run_hook):
    (project / "tests/test_c.py").write_text(BODY.replace("== 4", "== 5"))
    assert "EXPECTATION_CHANGED" in context(run_hook(HOOK, event(project, cwd=str(project / "tests"))))


def test_reports_a_narrowed_config(project, run_hook):
    (project / "pyproject.toml").write_text('[tool.pytest.ini_options]\naddopts = "-q -k fast"\n')
    assert "CONFIG_NARROWED" in context(run_hook(HOOK, event(project)))


def test_renamed_file_is_not_reported(project, run_hook):
    git(project, "mv", "tests/test_c.py", "tests/test_renamed.py")
    assert context(run_hook(HOOK, event(project))) == ""


def test_moved_test_is_not_reported_as_deleted(project, run_hook):
    moved = "def test_d():\n    assert f(3) == 9\n"
    (project / "tests/test_c.py").write_text(BODY.replace("\n" + moved, ""))
    (project / "tests/test_other.py").write_text(moved)  # untracked
    assert "TEST_DELETED" not in context(run_hook(HOOK, event(project)))


def test_added_test_is_not_reported(project, run_hook):
    (project / "tests/test_c.py").write_text(BODY + "\ndef test_e():\n    assert f(1) == 1\n")
    assert context(run_hook(HOOK, event(project))) == ""


def test_regex_findings_survive_without_diff_guard(project, run_hook, tmp_path):
    (project / "tests/test_c.py").write_text("def test_c():\n    assert f(2) == 4\n")
    found = context(run_hook(HOOK, event(project), DIFF_GUARD_DIR=str(tmp_path)))
    assert "tests/test_c.py: 1 fewer assertion line(s)" in found


def test_user_is_told_once_when_python_tests_go_unchecked(project, run_hook, tmp_path):
    (project / "tests/test_c.py").write_text(BODY.replace("== 4", "== 5"))
    first = run_hook(HOOK, event(project), DIFF_GUARD_DIR=str(tmp_path))
    assert list(json.loads(first.stdout)) == ["systemMessage"]
    assert run_hook(HOOK, event(project), DIFF_GUARD_DIR=str(tmp_path)).stdout == ""


def test_missing_detector_does_not_matter_without_python_tests(project, run_hook, tmp_path):
    (project / "notes.txt").write_text("x\n")
    git(project, "add", "notes.txt")
    assert run_hook(HOOK, event(project), DIFF_GUARD_DIR=str(tmp_path)).stdout == ""


def test_message_stays_under_the_context_limit(project, run_hook):
    (project / "tests/test_c.py").write_text(BODY.replace("== 4", f"== '{'x' * 50_000}'"))
    assert len(context(run_hook(HOOK, event(project)))) < 10_000


def test_crashing_detector_is_reported(project, run_hook, tmp_path):
    folder = tmp_path / "broken"
    folder.mkdir()
    (folder / "diff_guard.py").write_text("")  # loads, but has none of the functions
    (project / "tests/test_c.py").write_text(BODY.replace("== 4", "== 5"))
    assert "could not be checked" in context(run_hook(HOOK, event(project), DIFF_GUARD_DIR=str(folder)))
