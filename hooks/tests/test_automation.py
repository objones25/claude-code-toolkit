"""notify_idle and compact_context."""
from __future__ import annotations

import json
import os
from pathlib import Path

import notify_idle


def test_compact_context_lists_branch_changes_and_commits(repo, run_hook):
    (repo / "tests/test_a.py").write_text("changed\n")
    result = run_hook("compact_context", {"hook_event_name": "SessionStart", "source": "compact", "cwd": str(repo)})
    context = json.loads(result.stdout)["hookSpecificOutput"]["additionalContext"]
    assert "Branch: feat/x" in context
    assert "tests/test_a.py" in context
    assert "first" in context


def test_compact_context_is_silent_outside_git(tmp_path, run_hook):
    result = run_hook("compact_context", {"cwd": str(tmp_path)})
    assert (result.returncode, result.stdout) == (0, "")


def test_notification_passes_text_as_arguments(tmp_path: Path, run_hook):
    log = tmp_path / "args.txt"
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    for name in ("osascript", "notify-send"):
        fake = bin_dir / name
        fake.write_text(f'#!/bin/sh\nfor a in "$@"; do echo "$a"; done > {log}\n')
        fake.chmod(0o755)
    message = 'say "hi"; rm x'
    result = run_hook("notify_idle", {"cwd": "/work/proj", "message": message},
                      PATH=f"{bin_dir}{os.pathsep}{os.environ['PATH']}")
    assert result.returncode == 0
    assert f"proj: {message}" in log.read_text().splitlines()


def test_no_notifier_means_no_command(monkeypatch):
    monkeypatch.setattr(notify_idle.shutil, "which", lambda _: None)
    assert notify_idle.command("m", "t") is None
