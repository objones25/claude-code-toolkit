"""agents/skill-grader.md can only read, and save_grading.py accepts the reply format it describes."""
from __future__ import annotations

from conftest import SKILL_ROOT  # also puts scripts/ on the import path

from check_skill import parse_frontmatter  # isort: skip
from save_grading import grading  # isort: skip

GRADER = SKILL_ROOT / "agents" / "skill-grader.md"


def test_grader_can_only_read():
    fields, problem = parse_frontmatter(GRADER.read_text(encoding="utf-8"))
    assert not problem
    assert fields["name"] == GRADER.stem
    assert {tool.strip() for tool in fields["tools"].split(",")} == {"Read", "Grep", "Glob"}


def test_example_reply_can_be_saved():
    saved = grading(GRADER.read_text(encoding="utf-8"))
    assert saved["summary"]["total"] == len(saved["expectations"]) > 0


def test_grader_credits_its_source():
    assert "Adapted from agents/grader.md in Anthropic's skill-creator (Apache License 2.0" in GRADER.read_text(encoding="utf-8")
    assert "Apache License" in (GRADER.parent / "LICENSE-skill-creator.txt").read_text(encoding="utf-8")
