"""Records what prose_guard does today, so a later change to it is deliberate."""
from __future__ import annotations

import json

import pytest

BAD = "This tool plays a pivotal role in the release process."


def marker(rules: str) -> str:
    return f"{BAD}\n<!-- prose-guard: allow {rules} -- quoted from the assignment -->"


@pytest.fixture
def write(run_hook, tmp_path):
    """Send a Write event and return hookSpecificOutput, or {} when the hook says nothing."""
    def send(content: str, name: str = "a.md") -> dict:
        result = run_hook("prose_guard", {
            "hook_event_name": "PreToolUse", "tool_name": "Write", "cwd": str(tmp_path),
            "tool_input": {"file_path": str(tmp_path / name), "content": content}})
        assert result.returncode == 0, result.stderr
        return json.loads(result.stdout)["hookSpecificOutput"] if result.stdout else {}
    return send


@pytest.fixture
def stop(run_hook, tmp_path):
    def send(**fields) -> str:
        result = run_hook("prose_guard", {"hook_event_name": "Stop", "cwd": str(tmp_path),
                                          "last_assistant_message": BAD, **fields})
        assert result.returncode == 0, result.stderr
        return result.stdout
    return send


def test_blocks_flagged_prose(write):
    output = write(BAD)
    assert output["permissionDecision"] == "deny"
    assert "[pivotal" in output["permissionDecisionReason"]


def test_warns_on_one_soft_word(write):
    output = write("The team leveraged the cache.")
    assert "permissionDecision" not in output
    assert "[leverage" in output["additionalContext"]


def test_marker_asks_the_human(write):
    assert write(marker("puffed-role, pivotal"))["permissionDecision"] == "ask"


def test_marker_must_cover_every_blocking_rule(write):
    assert write(marker("puffed-role"))["permissionDecision"] == "deny"


def test_allows_plain_text(write):
    assert write("The tool copies four files.") == {}


def test_skips_fenced_code(write):
    assert write(f"Example:\n\n```\n{BAD}\n```\n") == {}


def test_skips_python_files(write):
    assert write(BAD, name="a.py") == {}


def test_checks_commit_messages(run_hook, tmp_path):
    result = run_hook("prose_guard", {"hook_event_name": "PreToolUse", "tool_name": "Bash", "cwd": str(tmp_path),
                                      "tool_input": {"command": f'git commit -m "{BAD}"'}})
    assert json.loads(result.stdout)["hookSpecificOutput"]["permissionDecision"] == "deny"


def test_stop_blocks_flagged_reply(stop):
    assert json.loads(stop())["decision"] == "block"


def test_stop_does_not_loop(stop):
    assert stop(stop_hook_active=True) == ""
