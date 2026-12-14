"""ruff_on_edit reports only in projects that configure ruff."""
from __future__ import annotations

import json
from pathlib import Path

import pytest
import ruff_on_edit


@pytest.fixture
def project(tmp_path: Path) -> Path:
    root = tmp_path / "outer" / "project"
    (root / ".git").mkdir(parents=True)
    (root / "src").mkdir()
    (root / "src/a.py").write_text("import os\n")
    return root


@pytest.mark.parametrize(("name", "content", "expected"), [
    ("ruff.toml", "", True),
    (".ruff.toml", "", True),
    ("pyproject.toml", "[tool.ruff.lint]\nselect = ['E']\n", True),
    ("pyproject.toml", "[project]\nname = 'x'\n", False),
    ("pyproject.toml", "[tool.ruff\n", False),
    ("../ruff.toml", "", False),
    ("README.md", "", False),
], ids=["ruff.toml", "dot-ruff", "pyproject-table", "pyproject-without-ruff", "invalid-toml", "above-the-repo", "none"])
def test_ruff_configured(project, name, content, expected):
    (project / name).write_text(content)
    assert ruff_on_edit.ruff_configured(project / "src/a.py") is expected


@pytest.fixture
def edit(project, run_hook):
    fake = project / ".venv/bin/ruff"
    fake.parent.mkdir(parents=True)
    fake.write_text("#!/bin/sh\necho 'a.py:1:1: F401 unused'\nexit 1\n")
    fake.chmod(0o755)

    def send() -> str:
        result = run_hook("ruff_on_edit", {"hook_event_name": "PostToolUse", "tool_name": "Edit",
                                           "tool_input": {"file_path": str(project / "src/a.py")}})
        assert result.returncode == 0, result.stderr
        return result.stdout
    return send


def test_reports_findings_where_ruff_is_configured(project, edit):
    (project / "ruff.toml").write_text("")
    assert "F401" in json.loads(edit())["hookSpecificOutput"]["additionalContext"]


def test_stays_silent_where_ruff_is_not_configured(edit):
    assert edit() == ""
