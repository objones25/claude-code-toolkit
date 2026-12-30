"""Tests for kinds.py. Run from this folder: uv run --isolated --no-project --with pytest python -m pytest"""
import pytest

import kinds
import ledger
from test_ledger import reply, tool, typed, write


@pytest.mark.parametrize("description, agent_type, kind", [
    ("Build survival-steps and cohort-grid", "piece-builder", "build"),
    ("Implement Task 21: docs and configs", "general-purpose", "build"),
    ("Re-review Task 3 fix round 1", "general-purpose", "review"),
    ("Fact-check uncommitted scorer diff", "general-purpose", "review"),
    ("Bug hunt: population methods", "general-purpose", "review"),
    ("Eval 4 with skill", "general-purpose", "review"),
    ("Repair round-2 evidence G2", "general-purpose", "fix"),
    ("Fix the review comments", "general-purpose", "fix"),
    ("Research on skill/tool selection", "general-purpose", "research"),
    ("Inventory uncovered lines P1", "general-purpose", "research"),
    ("Draft the README", "general-purpose", "write"),
    ("08 cost and latency", "general-purpose", "unsorted"),
    ("Slice R3", "code-reviewer", "review"),  # nothing in the description: the agent type says it
    ("Tokyo", "site-researcher", "research"),
])
def test_a_subagent_is_sorted_by_the_first_telling_word_of_its_job(description, agent_type, kind):
    assert kinds.of_agent(description, agent_type) == kind


CODE, DOCS, SHELL_WRITE = ("Edit", ".py"), ("Write", ".md"), ("Bash", "cat > app.py <<'EOF'")


@pytest.mark.parametrize("text, tools, agents, kind", [
    ("continue", [CODE, ("Bash", "pytest -q")], {}, "build"),
    ("fix the login bug", [CODE], {}, "fix"),
    ("proceed", [SHELL_WRITE], {}, "build"),
    ("continue", [DOCS], {}, "write"),
    ("continue", [CODE, DOCS], {}, "build"),
    # A turn that only hands out work is whatever most of that work was, by cost.
    ("how's it going", [("Agent", "general-purpose")], {"review": 9.0, "build": 2.0}, "review"),
    ("fix everything once the reviews are merged", [("Agent", "general-purpose")], {"build": 5.0}, "build"),
    ("what do other tools report?", [("WebSearch", ""), ("WebFetch", "")], {}, "research"),
    ("continue", [("mcp__claude_ai_Firecrawl__firecrawl_search", "")], {}, "research"),
    ("continue", [("Bash", "git diff main...HEAD")], {}, "review"),
    ("continue", [("Bash", "uv run pytest -q")], {}, "review"),
    ("audit the tests he wrote", [("Read", ".py")], {}, "review"),
    ("research how others do it", [], {}, "research"),
    ("yes", [], {}, "unsorted"),
    ("yes", [("Read", ".py"), ("Bash", "ls")], {}, "unsorted"),
])
def test_a_turn_is_sorted_by_what_it_did_before_what_was_said(text, tools, agents, kind):
    assert kinds.of_turn(text, tools, agents) == kind


def test_spend_by_kind_adds_up_to_all_spend_in_the_range(tmp_path):
    root = tmp_path / "projects"
    write(root / "p" / "s1.jsonl", [
        typed("continue", "p1"), *reply("m1", (tool("t1", "Edit", file_path="a.py"),)),
        typed("yes", "p2"), *reply("m2", (tool("t9", "Agent", description="Review it"),)),
        typed("ok", "p3"), *reply("m3"),
        *reply("old", ts="2020-01-01T00:00:00.000Z"),
    ])
    write(root / "p" / "s1" / "subagents" / "agent-a1.jsonl", reply("m4") + reply("m5"))
    (root / "p" / "s1" / "subagents" / "agent-a1.meta.json").write_text(
        '{"agentType": "general-purpose", "description": "Review it", "toolUseId": "t9"}')
    write(root / "p" / "h.jsonl", reply("m6", session="h"))  # a scripted run: nobody typed anything
    con = ledger.connect(tmp_path / "ledger.sqlite")
    ledger.update(con, root)
    one = con.execute("select usd from replies limit 1").fetchone()[0]
    found = kinds.spend(con, start=1.7e9, end=2e9).by_kind
    assert {k: round(v / one) for k, v in found.items()} == {"build": 1, "review": 3, "unsorted": 2}
    con.close()
