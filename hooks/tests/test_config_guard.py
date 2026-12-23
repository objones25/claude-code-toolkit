"""config_guard blocks changes to existing linter configuration."""
from __future__ import annotations

import json
from pathlib import Path

import config_guard
import pytest

PYPROJECT = '[project]\nname = "x"\n\n[tool.ruff]\nline-length = 100\n\n[tool.ruff.lint]\nselect = ["E", "F"]\n'


def edit(path: Path, old: str, new: str) -> str | None:
    return config_guard.reason("Edit", {"file_path": str(path), "old_string": old, "new_string": new})


@pytest.fixture
def pyproject(tmp_path: Path) -> Path:
    path = tmp_path / "pyproject.toml"
    path.write_text(PYPROJECT)
    return path


def test_loosening_ruff_in_pyproject_is_denied(pyproject):
    found = edit(pyproject, 'select = ["E", "F"]', 'select = ["E", "F"]\nignore = ["F401"]')
    assert found is not None
    assert "[tool.ruff]" in found


def test_other_pyproject_changes_are_allowed(pyproject):
    assert edit(pyproject, 'name = "x"', 'name = "y"\nversion = "1"') is None


def test_adding_a_new_linter_table_is_allowed(pyproject):
    assert edit(pyproject, 'name = "x"\n', 'name = "x"\n\n[tool.pyright]\nstrict = ["src"]\n') is None


def test_write_that_changes_a_table_is_denied(pyproject):
    found = config_guard.reason("Write", {"file_path": str(pyproject), "content": PYPROJECT.replace("100", "200")})
    assert found is not None


@pytest.mark.parametrize("name", ["ruff.toml", "pyrightconfig.json", "mypy.ini"])
def test_existing_config_file_is_protected(tmp_path, name):
    path = tmp_path / name
    path.write_text("x = 1\n")
    assert edit(path, "x = 1", "x = 2") is not None


def test_creating_a_config_file_is_allowed(tmp_path):
    assert config_guard.reason("Write", {"file_path": str(tmp_path / "ruff.toml"), "content": "line-length = 100\n"}) is None


def test_unrelated_files_are_ignored(tmp_path):
    path = tmp_path / "a.py"
    path.write_text("x = 1\n")
    assert edit(path, "x = 1", "x = 2") is None


def test_hook_output(pyproject, run_hook):
    result = run_hook("config_guard", {"hook_event_name": "PreToolUse", "tool_name": "Edit", "tool_input": {
        "file_path": str(pyproject), "old_string": "line-length = 100", "new_string": "line-length = 200"}})
    output = json.loads(result.stdout)["hookSpecificOutput"]
    assert (result.returncode, output["permissionDecision"]) == (0, "deny")


def test_hook_is_silent_on_allowed_edits(tmp_path, run_hook):
    result = run_hook("config_guard", {"tool_name": "Edit", "tool_input": {"file_path": str(tmp_path / "a.py")}})
    assert (result.returncode, result.stdout) == (0, "")
