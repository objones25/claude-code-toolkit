"""theme_contrast reports failing atelier themes and stays quiet otherwise."""
from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

PAPER = Path(__file__).resolve().parents[2] / "skills/atelier/assets/foundations/themes/paper.css"
pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="check-theme.mjs needs node")


@pytest.fixture
def edit(tmp_path, run_hook):
    def send(css: str) -> str:
        path = tmp_path / "theme.css"
        path.write_text(css)
        result = run_hook("theme_contrast", {"hook_event_name": "PostToolUse", "tool_name": "Write",
                                             "tool_input": {"file_path": str(path)}})
        assert result.returncode == 0, result.stderr
        return result.stdout
    return send


def test_passing_theme_is_silent(edit):
    assert edit(PAPER.read_text()) == ""


def test_failing_pair_is_named(edit):
    css = PAPER.read_text().replace("--ink-3: oklch(50% 0.02 60)", "--ink-3: #c8c8c8")
    assert "--ink-3 on --bg" in json.loads(edit(css))["hookSpecificOutput"]["additionalContext"]


def test_unmeasurable_brand_mapping_says_why(edit):
    css = PAPER.read_text().replace("--ink: oklch(22% 0.02 60)", "--ink: var(--foreground)")
    assert "can be measured" in json.loads(edit(css))["hookSpecificOutput"]["additionalContext"]


@pytest.mark.parametrize("css", ['.a { color: red; }', '[data-theme="x"] { --accent: #f00; }'],
                         ids=["plain-css", "partial-override"])
def test_other_css_is_silent(edit, css):
    assert edit(css) == ""
