"""Regression tests for the defects found by the 2026-12-20 audit of this skill.

Ground truth is the hooks reference as fetched on 2026-12-20 (Claude Code 2.1.353).
"""
from __future__ import annotations

import json
import sys

import dry_run
import hookspec as hs
import pytest


# ---------- hookspec tables ----------

def test_events_include_pre_skill_shell_command_and_interrupt():
    assert {"PreSkillShellCommand", "Interrupt"} <= set(hs.EVENTS)
    assert len(hs.EVENTS) == 35


def test_every_event_has_exactly_one_exit_2_class():
    classes = [hs.EXIT2_BLOCKS, hs.EXIT2_FEEDBACK_ONLY, hs.EXIT2_USER_ONLY, hs.EXIT2_IGNORED]
    assert set().union(*classes) == set(hs.EVENTS)
    assert sum(len(c) for c in classes) == len(hs.EVENTS)


def test_pre_skill_shell_command_blocks_on_exit_2_and_is_a_tool_event():
    assert "PreSkillShellCommand" in hs.EXIT2_BLOCKS
    assert "PreSkillShellCommand" in hs.TOOL_EVENTS
    assert hs.MATCHER_FIELD["PreSkillShellCommand"] == "tool_name"
    assert "PreSkillShellCommand" not in hs.NO_MATCHER


def test_interrupt_ignores_exit_2_and_matches_on_source():
    assert "Interrupt" in hs.EXIT2_IGNORED
    assert hs.MATCHER_FIELD["Interrupt"] == "source"
    assert "Interrupt" not in hs.NO_MATCHER


def test_top_level_decision_events_include_the_ones_the_reference_lists():
    assert {"TeammateIdle", "TaskCompleted", "PreSkillShellCommand"} <= hs.TOP_LEVEL_DECISION


@pytest.mark.parametrize("handler_type", ["command", "http", "mcp_tool"])
def test_interrupt_defaults_to_30_seconds(handler_type):
    assert hs.default_timeout("Interrupt", handler_type) == 30


def test_plain_stdout_routes_for_precompact_and_worktree_create_are_recorded():
    assert "PreCompact" in hs.PLAIN_STDOUT_SPECIAL
    assert "WorktreeCreate" in hs.PLAIN_STDOUT_SPECIAL


# ---------- check_hooks ----------

def _write_settings(project, event, handler, matcher=None):
    group = {"hooks": [handler]}
    if matcher:
        group["matcher"] = matcher
    (project / ".claude" / "settings.json").write_text(json.dumps({"hooks": {event: [group]}}))


def _exit_script(project, body):
    (project / ".claude" / "hooks" / "h.py").write_text(body)
    return {"type": "command", "command": sys.executable, "args": ["${CLAUDE_PROJECT_DIR}/.claude/hooks/h.py"]}


def test_on_failure_on_mcp_tool_is_not_flagged_and_names_v2_1_328(project, run_script):
    handler = {"type": "mcp_tool", "server": "s", "tool": "t", "onFailure": "block"}
    _write_settings(project, "PreToolUse", handler, "Bash")
    out = run_script("check_hooks.py", cwd=project).stdout
    assert "documented for command and http hooks only" not in out
    assert "v2.1.328" in out


def test_on_failure_on_command_names_v2_1_295(project, run_script):
    handler = _exit_script(project, "import sys\nsys.exit(0)\n") | {"onFailure": "block"}
    _write_settings(project, "PreToolUse", handler, "Bash")
    out = run_script("check_hooks.py", cwd=project).stdout
    assert "v2.1.295" in out and "v2.1.328" not in out


@pytest.mark.parametrize("event", ["WorktreeCreate", "WorktreeRemove"])
def test_exit_1_warning_is_not_shown_where_any_non_zero_exit_fails(project, run_script, event):
    _write_settings(project, event, _exit_script(project, "import sys\nsys.exit(1)\n"))
    assert "does NOT block" not in run_script("check_hooks.py", cwd=project).stdout


def test_exit_1_warning_is_not_shown_when_on_failure_is_block(project, run_script):
    handler = _exit_script(project, "import sys\nsys.exit(1)\n") | {"onFailure": "block"}
    _write_settings(project, "PreToolUse", handler, "Bash")
    assert "does NOT block" not in run_script("check_hooks.py", cwd=project).stdout


def test_exit_1_warning_still_shown_for_a_plain_blocking_event(project, run_script):
    _write_settings(project, "PreToolUse", _exit_script(project, "import sys\nsys.exit(1)\n"), "Bash")
    assert "does NOT block" in run_script("check_hooks.py", cwd=project).stdout


def test_unknown_event_warning_says_when_the_table_was_last_checked(project, run_script):
    _write_settings(project, "SomeNewEvent", {"type": "command", "command": "true"})
    assert "2026-12-20" in run_script("check_hooks.py", cwd=project).stdout


# ---------- dry_run interpretation ----------

def _res(rc=0, out="", err=""):
    return {"rc": rc, "out": out, "err": err, "timed_out": False, "start_failed": False}


CMD = {"type": "command", "command": "x"}


def test_precompact_plain_stdout_becomes_compaction_summary_instructions():
    _, desc, _ = dry_run.interpret("PreCompact", CMD, _res(out="Keep the plan."))
    assert "compaction summary" in desc and "debug log" not in desc


def test_worktree_create_plain_stdout_is_the_worktree_path():
    _, desc, _ = dry_run.interpret("WorktreeCreate", CMD, _res(out="/tmp/wt\n"))
    assert "worktree path" in desc and "debug log" not in desc


def test_other_events_plain_stdout_still_goes_to_the_debug_log():
    _, desc, _ = dry_run.interpret("PostToolUse", CMD, _res(out="hello"))
    assert "debug log" in desc


@pytest.mark.parametrize("event, recipient", [
    ("PreToolUse", "Claude"), ("Stop", "Claude"), ("TaskCompleted", "Claude"),
    ("PreModelSwitch", "the user"), ("PreCompact", "the user"),
    ("UserPromptExpansion", "the user"), ("UserPromptSubmit", "the user"),
    ("ConfigChange", "nobody"),
])
def test_exit_2_reports_who_receives_stderr(event, recipient):
    _, desc, _ = dry_run.interpret(event, CMD, _res(rc=2, err="no way"))
    assert f"stderr goes to {recipient}" in desc


@pytest.mark.parametrize("event", ["WorktreeCreate", "WorktreeRemove"])
def test_any_non_zero_exit_blocks_worktree_events(event):
    tag, _, notes = dry_run.interpret(event, CMD, _res(rc=1, err="boom"))
    assert tag == "block"
    assert not any("exit 1 never blocks" in n for n in notes)


def test_exit_1_note_is_dropped_when_on_failure_is_block():
    tag, _, notes = dry_run.interpret("PreToolUse", CMD | {"onFailure": "block"}, _res(rc=1))
    assert tag == "block"
    assert not any("never blocks" in n for n in notes)


def test_exit_1_still_does_not_block_a_plain_pre_tool_use_hook():
    tag, _, notes = dry_run.interpret("PreToolUse", CMD, _res(rc=1, err="oops"))
    assert tag == "none"
    assert any("exit 1" in n for n in notes)


MISSING = ["bash: x.sh: No such file or directory", "python3: can't open file 'x.py'", "NO SUCH FILE OR DIRECTORY",
           "Can't Open file"]


@pytest.mark.parametrize("event", ["Stop", "SubagentStop", "TaskCompleted", "TeammateIdle"])
@pytest.mark.parametrize("err", MISSING)
def test_missing_script_exit_2_is_non_blocking_on_the_four_events(event, err):
    tag, desc, _ = dry_run.interpret(event, CMD, _res(rc=2, err=err))
    assert tag == "none" and "NON-BLOCKING" in desc


def test_missing_script_exit_2_is_non_blocking_on_a_plugin_user_prompt_submit_only():
    err = "bash: x.sh: No such file or directory"
    tag, _, _ = dry_run.interpret("UserPromptSubmit", CMD, _res(rc=2, err=err), plugin=True)
    assert tag == "none"
    tag, _, _ = dry_run.interpret("UserPromptSubmit", CMD, _res(rc=2, err=err))
    assert tag == "block"


def test_missing_script_exemption_needs_blank_stdout_and_other_events_still_block():
    err = "No such file or directory"
    assert dry_run.interpret("Stop", CMD, _res(rc=2, out="text", err=err))[0] == "block"
    assert dry_run.interpret("PreToolUse", CMD, _res(rc=2, err=err))[0] == "deny"


def test_pre_skill_shell_command_json_deny_blocks():
    out = json.dumps({"hookSpecificOutput": {"hookEventName": "PreSkillShellCommand", "permissionDecision": "deny",
                                             "permissionDecisionReason": "no"}})
    assert dry_run.interpret("PreSkillShellCommand", CMD, _res(out=out))[0] == "deny"


# ---------- dry_run end to end for the new events ----------

def _hook_project(project, event, body, matcher=None):
    (project / ".claude" / "hooks" / "h.py").write_text(body)
    group = {"hooks": [{"type": "command", "command": f"{sys.executable} .claude/hooks/h.py"}]}
    if matcher:
        group["matcher"] = matcher
    (project / ".claude" / "settings.json").write_text(json.dumps({"hooks": {event: [group]}}))


def test_dry_run_accepts_pre_skill_shell_command_and_blocks_on_exit_2(project, run_script):
    _hook_project(project, "PreSkillShellCommand", "import sys\nprint('no', file=sys.stderr)\nsys.exit(2)\n", "Bash")
    result = run_script("dry_run.py", "--event", "PreSkillShellCommand", "--tool", "Bash", "--command", "ls",
                        "--expect", "block", cwd=project)
    assert result.returncode == 0, result.stdout + result.stderr


def test_dry_run_interrupt_matcher_sees_source_user_by_default(project, run_script):
    _hook_project(project, "Interrupt", "pass\n", "user")
    result = run_script("dry_run.py", "--event", "Interrupt", cwd=project)
    assert result.returncode == 0 and "Interrupt[0].hooks[0]" in result.stdout, result.stdout + result.stderr


def test_watch_paths_at_top_level_is_not_called_ignored_on_cwd_changed_and_file_changed():
    out = json.dumps({"watchPaths": ["/a"]})
    for event in ("CwdChanged", "FileChanged"):
        _, _, notes = dry_run.interpret(event, CMD, _res(out=out))
        assert not any("watchPaths" in n and "IGNORED" in n for n in notes)
    _, _, notes = dry_run.interpret("SessionStart", CMD, _res(out=out))
    assert any("watchPaths" in n and "IGNORED" in n for n in notes)
