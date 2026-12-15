"""weakening_edit_guard asks before an edit or a command weakens a test that exists at the base."""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import guard_common
import pytest
import weakening_edit_guard
from conftest import git

HOOK = "weakening_edit_guard"
BASE = '''import pytest

@pytest.mark.parametrize("x", [1, 2])
def test_p(x):
    assert x > 0

def test_f():
    assert f(2) == 4

def test_r():
    with pytest.raises(ValueError):
        f("a")

def test_three():
    assert f(1) == 1
    assert f(3) == 9
    assert f(5) == 25
'''
NEW_TEST = "def test_new():\n    assert f(6) == 36\n"


@pytest.fixture
def project(main_repo: Path) -> Path:
    """tests/test_f.py, a config and a JavaScript test on main, checked out on feat/y."""
    (main_repo / "tests/test_f.py").write_text(BASE)
    (main_repo / "pyproject.toml").write_text('[tool.pytest.ini_options]\naddopts = "-q"\n')
    (main_repo / "src").mkdir()
    (main_repo / "src/app.py").write_text("def f(x):\n    return x * x\n")
    (main_repo / "src/app.test.ts").write_text("it('adds', () => { expect(1).toBe(1) })\n")
    git(main_repo, "add", ".")
    git(main_repo, "commit", "-qm", "tests")
    git(main_repo, "switch", "-qc", "feat/y")
    return main_repo


def edit(path: Path, old: str, new: str, **extra) -> dict:
    return {"tool_name": "Edit", "session_id": "s", "cwd": str(path.parent),
            "tool_input": {"file_path": str(path), "old_string": old, "new_string": new, **extra}}


def write(path: Path, content: str) -> dict:
    return {"tool_name": "Write", "session_id": "s", "cwd": str(path.parent),
            "tool_input": {"file_path": str(path), "content": content}}


def asked(result: subprocess.CompletedProcess[str]) -> str:
    """The reason shown to the user. Fails unless the hook asked."""
    assert result.returncode == 0, result.stderr
    out = json.loads(result.stdout)["hookSpecificOutput"]
    assert (out["hookEventName"], out["permissionDecision"]) == ("PreToolUse", "ask")
    return out["permissionDecisionReason"]


def silent(result: subprocess.CompletedProcess[str]) -> bool:
    assert result.returncode == 0, result.stderr
    assert result.stderr == ""
    return result.stdout == ""


# ---------- edits that weaken ----------


@pytest.mark.parametrize(("old", "new", "test_name"), [
    ("== 4", "== 5", "test_f"),
    ("assert f(2) == 4", "assert f(2)", "test_f"),
    ("ValueError", "Exception", "test_r"),
    ("[1, 2]", "[1]", "test_p"),
    ("def test_f():\n    assert f(2) == 4\n\n", "", "test_f"),
    ("def test_f", "@pytest.mark.skip\ndef test_f", "test_f"),
])
def test_asks_before_weakening(project, run_hook, old, new, test_name):
    reason = asked(run_hook(HOOK, edit(project / "tests/test_f.py", old, new)))
    assert test_name in reason
    assert "tests/test_f.py" in reason


def test_write_that_drops_a_test_asks(project, run_hook):
    content = BASE.replace("def test_f():\n    assert f(2) == 4\n\n", "")
    assert "test_f" in asked(run_hook(HOOK, write(project / "tests/test_f.py", content)))


def test_rewriting_a_deleted_test_file_weaker_asks(project, run_hook):
    path = project / "tests/test_f.py"
    path.unlink()
    assert "test_f" in asked(run_hook(HOOK, write(path, BASE.replace("== 4", "== 5"))))


def test_replace_all_is_replayed(project, run_hook):
    event = edit(project / "tests/test_f.py", " == ", " >= ", replace_all=True)
    assert "test_three" in asked(run_hook(HOOK, event))


def test_small_steps_add_up(project, run_hook):
    path = project / "tests/test_f.py"
    path.write_text(BASE.replace("    assert f(1) == 1\n", ""))
    assert "test_three" in asked(run_hook(HOOK, edit(path, "    assert f(3) == 9\n", "")))


def test_config_narrowing_asks(project, run_hook):
    event = edit(project / "pyproject.toml", '"-q"', '"-q --deselect tests/test_f.py::test_f"')
    assert "--deselect" in asked(run_hook(HOOK, event))


def test_symlinked_path_asks(project, run_hook, tmp_path):
    (tmp_path / "link").symlink_to(project)
    assert asked(run_hook(HOOK, edit(tmp_path / "link/tests/test_f.py", "== 4", "== 5")))


def test_windows_line_endings_are_replayed(project, run_hook):
    path = project / "tests/test_f.py"
    path.write_bytes(BASE.replace("\n", "\r\n").encode())
    assert asked(run_hook(HOOK, edit(path, "def test_f():\n    assert f(2) == 4", "def test_f():\n    assert f(2)")))


def test_file_outside_a_repo_still_asks(run_hook, tmp_path):
    path = tmp_path / "test_loose.py"
    path.write_text(BASE)
    assert asked(run_hook(HOOK, edit(path, "== 4", "== 5")))


def test_repo_without_commits_compares_with_the_file_on_disk(run_hook, tmp_path):
    subprocess.run(["git", "init", "-q", str(tmp_path / "empty")], timeout=30, check=True)
    path = tmp_path / "empty/test_x.py"
    path.write_text(BASE)
    assert asked(run_hook(HOOK, edit(path, "== 4", "== 5")))


# ---------- edits that don't ----------


def test_adding_a_test_is_silent(project, run_hook):
    path = project / "tests/test_f.py"
    assert silent(run_hook(HOOK, edit(path, "def test_f", NEW_TEST + "\ndef test_f")))
    assert silent(run_hook(HOOK, write(path, BASE + "\n" + NEW_TEST)))


def test_new_file_can_be_written_and_changed(project, run_hook):
    path = project / "tests/unit/deep/test_new.py"
    assert silent(run_hook(HOOK, write(path, NEW_TEST)))
    path.parent.mkdir(parents=True)
    path.write_text(NEW_TEST)
    assert silent(run_hook(HOOK, edit(path, "== 36", "== 35")))


def test_test_added_on_this_branch_can_change(project, run_hook):
    path = project / "tests/test_f.py"
    path.write_text(BASE + "\n" + NEW_TEST)
    git(project, "commit", "-qam", "add a test")
    assert silent(run_hook(HOOK, edit(path, "== 36", "== 35")))


def test_approved_change_is_not_asked_again(project, run_hook):
    path = project / "tests/test_f.py"
    path.write_text(BASE.replace("== 4", "== 5"))
    assert silent(run_hook(HOOK, edit(path, "import pytest\n", "import pytest\nimport math\n")))


def test_partly_restoring_a_test_is_silent(project, run_hook):
    path = project / "tests/test_f.py"
    path.write_text(BASE.replace("    assert f(3) == 9\n    assert f(5) == 25\n", ""))
    assert silent(run_hook(HOOK, edit(path, "    assert f(1) == 1\n", "    assert f(1) == 1\n    assert f(3) == 9\n")))


def test_half_finished_edit_is_silent(project, run_hook):
    assert silent(run_hook(HOOK, edit(project / "tests/test_f.py", "def test_f():", "def test_f(:")))


@pytest.mark.parametrize("old", ["not in the file", "assert"])  # absent, and found more than once
def test_edit_that_cannot_apply_is_silent(project, run_hook, old):
    assert silent(run_hook(HOOK, edit(project / "tests/test_f.py", old, "")))


def test_non_utf8_file_does_not_crash(project, run_hook):
    path = project / "tests/test_f.py"
    path.write_bytes(b"# \xff\xfe\n" + BASE.encode())
    assert silent(run_hook(HOOK, edit(path, "== 4", "== 5")))


def test_source_file_does_no_work(project, monkeypatch):
    def boom(*_args):
        raise AssertionError("a source file must not reach git or diff_guard")

    for name in ("git", "git_bytes", "load_diff_guard"):
        monkeypatch.setattr(weakening_edit_guard, name, boom)
    assert weakening_edit_guard.check(edit(project / "src/app.py", "x * x", "x")) is None


def test_config_names_match_diff_guard():
    detector = guard_common.load_diff_guard()
    assert detector is not None
    assert weakening_edit_guard.CONFIG_FILES == detector.CONFIG_FILES


# ---------- when the guard can't work ----------


def test_missing_diff_guard_says_so_once(project, run_hook, tmp_path):
    event = edit(project / "tests/test_f.py", "== 4", "== 5")
    first = run_hook(HOOK, event, DIFF_GUARD_DIR=str(tmp_path))
    assert list(json.loads(first.stdout)) == ["systemMessage"]
    assert "diff_guard" in json.loads(first.stdout)["systemMessage"]
    assert silent(run_hook(HOOK, event, DIFF_GUARD_DIR=str(tmp_path)))


def test_crashing_detector_lets_the_edit_through(project, run_hook, tmp_path):
    folder = tmp_path / "broken"
    folder.mkdir()
    shutil.copy(Path(__file__).parent / "conftest.py", folder / "diff_guard.py")  # loads, but has no compare()
    result = run_hook(HOOK, edit(project / "tests/test_f.py", "== 4", "== 5"), DIFF_GUARD_DIR=str(folder))
    assert result.returncode == 0
    assert list(json.loads(result.stdout)) == ["systemMessage"]


def test_malformed_input_lets_the_edit_through(tmp_path):
    script = Path(weakening_edit_guard.__file__)
    result = subprocess.run(["python3", str(script)], input="not json", capture_output=True, text=True,
                            timeout=30, check=False, env={"HOME": str(tmp_path), "PATH": "/usr/bin:/bin"})
    assert result.returncode == 0
    assert list(json.loads(result.stdout)) == ["systemMessage"]
