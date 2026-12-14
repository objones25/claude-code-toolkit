"""The bash_guard template denies guarded commands, nested ones included, and leaves quoted text alone."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

TEMPLATE = Path(__file__).resolve().parents[1] / "assets/templates/bash_guard.py"


def run_template(command: str) -> str:
    result = subprocess.run([sys.executable, str(TEMPLATE)], input=json.dumps({"tool_input": {"command": command}}),
                            capture_output=True, text=True, timeout=30, check=False)
    assert result.returncode == 0, result.stderr
    return result.stdout


@pytest.mark.parametrize("command", [
    "rm -rf build",
    "git push -f",
    "git reset --hard",
    "ls && rm -rf build",
    'echo "$(rm -rf build)"',
    "bash -c 'rm -rf build'",
    'sh -c "git push -f"',
    "bash -c \"bash -c 'git reset --hard'\"",
    "ls # don't\nrm -rf build",
    "cat > n.txt <<EOF\ndon't\nEOF\nrm -rf build",
    "git commit -F - <<'EOF'\nit's done\nEOF\ngit push -f",
    "echo $((x<<y))\nrm -rf build",
    "echo 'unclosed && rm -rf build",
])
def test_denies(command):
    assert json.loads(run_template(command))["hookSpecificOutput"]["permissionDecision"] == "deny"


@pytest.mark.parametrize("command", [
    "echo 'a && rm -rf build'",
    'git commit -m "note; git push -f"',
    "rm build/a.txt",
    "git commit -F - <<'EOF'\nstop using git push -f;\ngit push -f\nEOF",
    "echo x#y",
])
def test_leaves_alone(command):
    assert run_template(command) == ""


def test_nesting_past_the_limit_is_denied():
    command = "ls"
    for _ in range(7):
        command = "bash -c " + json.dumps(command)
    assert "nested" in json.loads(run_template(command))["hookSpecificOutput"]["permissionDecisionReason"]
