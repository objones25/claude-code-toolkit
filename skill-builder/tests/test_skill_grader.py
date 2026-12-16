"""agents/skill-grader.md can only read, and its example reply follows its own rules."""
from __future__ import annotations

import json
import re

from conftest import SKILL_ROOT  # also puts scripts/ on the import path

from check_skill import parse_frontmatter  # isort: skip

GRADER = SKILL_ROOT / "agents" / "skill-grader.md"


def example_reply() -> dict:
    return json.loads(re.search(r"^\{$.*?^\}$", GRADER.read_text(encoding="utf-8"), re.MULTILINE | re.DOTALL).group(0))


def test_grader_can_only_read():
    fields, problem = parse_frontmatter(GRADER.read_text(encoding="utf-8"))
    assert not problem
    assert fields["name"] == GRADER.stem
    assert {tool.strip() for tool in fields["tools"].split(",")} == {"Read", "Grep", "Glob"}


def test_example_reply_has_the_fields_skill_creator_reads():
    reply = example_reply()
    assert all({"text", "passed", "evidence"} <= set(e) for e in reply["expectations"])
    assert {"passed", "failed", "total", "pass_rate"} <= set(reply["summary"])


def test_example_reply_adds_up():
    reply = example_reply()
    verdicts = [e["verdict"] for e in reply["expectations"]]
    assert [e["passed"] for e in reply["expectations"]] == [v == "pass" for v in verdicts]
    assert reply["summary"] == {
        "passed": verdicts.count("pass"), "failed": verdicts.count("fail"), "unverified": verdicts.count("unverified"),
        "total": len(verdicts), "pass_rate": verdicts.count("pass") / len(verdicts)}


def test_grader_credits_its_source():
    assert "Apache License 2.0" in GRADER.read_text(encoding="utf-8")
    assert "Apache License" in (GRADER.parent / "LICENSE-skill-creator.txt").read_text(encoding="utf-8")
