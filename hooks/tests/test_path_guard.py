"""path_guard's decisions. Commands are passed to it as text and never executed."""
from __future__ import annotations

import json
import os
from pathlib import Path

import path_guard
import pytest


@pytest.fixture
def project(tmp_path: Path) -> Path:
    root = tmp_path / "project"
    for name in ("README.md", "rules/pieces.md", "rules/testing.md", "kit/assets/base.js", "scripts/stills.mjs"):
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text("text\n")
    return root


# The first three are the shapes of real calls that failed: a brace list with one wrong name, twice, and one ../ too many.
BLOCKED = [
    ("cd {p} && git status --short && git log --oneline | head -3 && ls . rules && wc -c README.md rules/{{pieces,parallel}}.md", ["rules/parallel.md"]),
    ("cd {p} && cat README.md rules/{{pieces,testing,parallel}}.md", ["rules/parallel.md"]),
    ("cd {p}/kit/assets; sed -n 330,640p base.js; cat ../../../scripts/stills.mjs", ["../../../scripts/stills.mjs"]),
    ("cd {p}/nowhere && ls", ["{p}/nowhere"]),
    ("cat {p}/a.md; head -n 5 {p}/README.md; tail -20 {p}/b.md", ["{p}/a.md", "{p}/b.md"]),
    ("grep -rn -A 3 'some text' README.md docs", ["docs"]),
    ("sed -nE -e 1,5p gone.md", ["gone.md"]),
    ("find . -name '*.md' 2>/dev/null; cat gone.md", ["gone.md"]),
    ("cat README.md/inside", ["README.md/inside"]),
    ("cat 'gone file.md' 2>&1 | head -5", ["gone file.md"]),
]
ALLOWED = [
    "cat README.md rules/{pieces,testing}.md",
    "cd kit/assets && cat base.js ../../README.md",
    "sed -n 1,80p README.md | grep -n text",
    "grep -c -e text README.md",
    "head -c 200 README.md; tail -n +2 README.md; wc -l < README.md",
    # Something before it may have made the file.
    "python3 make.py; cat out.txt",
    "echo hi > out.txt; cat out.txt",
    "echo hi >> out.txt; cat out.txt",
    "ls &> out.txt; cat out.txt",
    "ls | tee out.txt; cat out.txt",
    "mkdir new && cd new && ls",
    "echo $(touch out.txt); cat out.txt",
    "sed -i '' s/a/b/ README.md; cat out.txt",
    "find . -exec cp x out.txt ';' ; cat out.txt",
    "sort -o out.txt README.md; cat out.txt",
    # Written to cope with a missing file.
    "cat gone.md || echo none",
    "cat gone.md 2>/dev/null",
    "{ cat gone.md; } 2>/dev/null",
    "[ -f gone.md ] && cat gone.md",
    "test -d gone && cd gone",
    "if grep -q text gone.md; then echo yes; fi",
    "ls gone.md; stat gone.md",
    "tail -F gone.log",
    # Not a path that can be known from the text.
    'cat "$F" $(ls gone) *.nothing x[1].md',
    "cat page{1..3}.md",
    'cd "$DIR" && cat gone.md',
    "ssh host 'cat /gone.md'",
    "bash -c 'cat gone.md'",
    "cat - <<'EOF'\ncat gone.md\nEOF",
    "cat --unknown gone.md",
    "echo 'cat gone.md'; # cat gone.md",
    "cat 'unclosed",
]


@pytest.mark.parametrize(("command", "missing"), BLOCKED)
def test_a_typed_out_path_that_is_not_there_is_named(project, command, missing):
    found = path_guard.missing_in_command(command.format(p=project), str(project))
    assert [typed for typed, _ in found] == [m.format(p=project) for m in missing]


@pytest.mark.parametrize("command", ALLOWED)
def test_a_correct_or_unknowable_command_passes(project, command):
    assert path_guard.missing_in_command(command, str(project)) == []


def test_the_reason_says_what_the_folder_holds(project):
    found = path_guard.reason("Bash", {"command": "cat rules/parallel.md"}, str(project))
    assert "rules/parallel.md" in found
    assert "pieces.md, testing.md" in found
    assert "Nothing ran" in found


def test_the_reason_starts_from_the_last_folder_that_exists(project):
    found = path_guard.reason("Read", {"file_path": str(project / "rulez/deep/x.md")}, str(project))
    assert f"{project} has" in found
    assert found.index("rules") < found.index("README.md")  # the closest name first


def test_a_long_folder_is_cut(project):
    for n in range(300):
        (project / "rules" / f"rule-{n:03}.md").write_text("")
    assert len(path_guard.reason("Read", {"file_path": str(project / "rules/x.md")}, str(project))) < 1000


def test_reading_what_exists_passes(project):
    assert path_guard.reason("Read", {"file_path": str(project / "README.md")}, "/") is None
    assert path_guard.reason("Read", {}, "/") is None


def test_a_screenshot_name_with_its_odd_space_passes(project):
    (project / "Shot at 9.41\u202fPM.png").write_text("")
    assert path_guard.reason("Read", {"file_path": str(project / "Shot at 9.41 PM.png")}, "/") is None


@pytest.mark.skipif(os.geteuid() == 0, reason="root can look into any folder")
def test_a_folder_that_may_not_be_opened_is_not_called_missing(project):
    locked = project / "locked"
    locked.mkdir(mode=0)
    try:
        assert path_guard.reason("Read", {"file_path": str(locked / "x.md")}, "/") is None
    finally:
        locked.chmod(0o755)


def test_the_hook_denies_and_fails_open(project, run_hook):
    event = {"tool_name": "Read", "tool_input": {"file_path": str(project / "gone.md")}, "cwd": str(project)}
    denied = json.loads(run_hook("path_guard", event).stdout)["hookSpecificOutput"]
    assert (denied["hookEventName"], denied["permissionDecision"]) == ("PreToolUse", "deny")
    broken = run_hook("path_guard", {"tool_name": "Read", "tool_input": {"file_path": 5}, "cwd": str(project)})
    assert (broken.returncode, broken.stdout) == (0, "")
    assert "internal error" in broken.stderr
