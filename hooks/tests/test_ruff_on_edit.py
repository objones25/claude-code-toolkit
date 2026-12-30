"""ruff_on_edit reports only in projects that configure ruff."""
from __future__ import annotations

import json
import subprocess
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
    # format rewrites the file when FORMAT_CHANGES is set, and format --check fails when HEAD_UNFORMATTED is;
    # check always reports one finding
    fake.write_text('#!/bin/sh\n'
                    'if [ "$1 $2" = "format --check" ]; then [ -z "$HEAD_UNFORMATTED" ]; exit; fi\n'
                    'if [ "$1" = format ]; then [ -n "$FORMAT_CHANGES" ] && echo "# formatted" >> "$3"; exit 0; fi\n'
                    "echo 'a.py:1:1: F401 unused'\nexit 1\n")
    fake.chmod(0o755)

    def send(**env: str) -> str:
        result = run_hook("ruff_on_edit", {"hook_event_name": "PostToolUse", "tool_name": "Edit",
                                           "tool_input": {"file_path": str(project / "src/a.py")}}, **env)
        assert result.returncode == 0, result.stderr
        return result.stdout
    return send


def test_reports_findings_where_ruff_is_configured(project, edit):
    (project / "ruff.toml").write_text("")
    assert "F401" in json.loads(edit())["hookSpecificOutput"]["additionalContext"]


def test_stays_silent_where_ruff_is_not_configured(edit):
    assert edit() == ""


def test_says_when_it_rewrote_the_file(project, edit):
    (project / "ruff.toml").write_text("")
    context = json.loads(edit(FORMAT_CHANGES="1"))["hookSpecificOutput"]["additionalContext"]
    assert "read it again" in context
    assert (project / "src/a.py").read_text().endswith("# formatted\n")


def test_does_not_rewrite_where_ruff_is_not_configured(project, edit):
    edit(FORMAT_CHANGES="1")
    assert (project / "src/a.py").read_text() == "import os\n"


@pytest.fixture
def committed(project):
    (project / ".git").rmdir()
    (project / "ruff.toml").write_text("")
    for args in (["init", "-q"], ["add", "src/a.py"],
                 ["-c", "user.name=t", "-c", "user.email=t@example.com", "commit", "-q", "-m", "a"]):
        subprocess.run(["git", *args], cwd=project, check=True, timeout=30)


@pytest.mark.usefixtures("committed")
def test_does_not_format_a_file_that_was_committed_unformatted(project, edit):
    # a project that lints with ruff but doesn't format with it: one edit once restyled 2,000 lines
    context = json.loads(edit(FORMAT_CHANGES="1", HEAD_UNFORMATTED="1"))["hookSpecificOutput"]["additionalContext"]
    assert (project / "src/a.py").read_text() == "import os\n"
    assert "F401" in context


@pytest.mark.usefixtures("committed")
def test_formats_a_file_that_was_committed_formatted(project, edit):
    edit(FORMAT_CHANGES="1")
    assert (project / "src/a.py").read_text().endswith("# formatted\n")
