"""weakening_edit_guard asks before an edit or a command weakens a test that exists at the base."""
from __future__ import annotations

import json
import shutil
import subprocess
import time
from pathlib import Path

import guard_common
import pytest
import weakening_edit_guard
from conftest import git
from python_writes import written_paths

HOOK = "weakening_edit_guard"
BASE = '''import pytest

@pytest.mark.parametrize("x", [1, 2])
def test_p(x):
    assert x > 0

def test_f():
    assert f(2) == 4

def test_r():
    with pytest.raises(ValueError):
        f("a")

def test_three():
    assert f(1) == 1
    assert f(3) == 9
    assert f(5) == 25
'''
NEW_TEST = "def test_new():\n    assert f(6) == 36\n"


@pytest.fixture
def project(main_repo: Path) -> Path:
    """tests/test_f.py, a config and a JavaScript test on main, checked out on feat/y."""
    (main_repo / "tests/test_f.py").write_text(BASE)
    (main_repo / "pyproject.toml").write_text('[tool.pytest.ini_options]\naddopts = "-q"\n')
    (main_repo / "src").mkdir()
    (main_repo / "src/app.py").write_text("def f(x):\n    return x * x\n")
    (main_repo / "src/app.test.ts").write_text("it('adds', () => { expect(1).toBe(1) })\n")
    git(main_repo, "add", ".")
    git(main_repo, "commit", "-qm", "tests")
    git(main_repo, "switch", "-qc", "feat/y")
    return main_repo


def edit(path: Path, old: str, new: str, **extra) -> dict:
    return {"tool_name": "Edit", "session_id": "s", "cwd": str(path.parent),
            "tool_input": {"file_path": str(path), "old_string": old, "new_string": new, **extra}}


def write(path: Path, content: str) -> dict:
    return {"tool_name": "Write", "session_id": "s", "cwd": str(path.parent),
            "tool_input": {"file_path": str(path), "content": content}}


def asked(result: subprocess.CompletedProcess[str]) -> str:
    """The reason shown to the user. Fails unless the hook asked."""
    assert result.returncode == 0, result.stderr
    out = json.loads(result.stdout)["hookSpecificOutput"]
    assert (out["hookEventName"], out["permissionDecision"]) == ("PreToolUse", "ask")
    return out["permissionDecisionReason"]


def silent(result: subprocess.CompletedProcess[str]) -> bool:
    assert result.returncode == 0, result.stderr
    assert result.stderr == ""
    return result.stdout == ""


# ---------- edits that weaken ----------


@pytest.mark.parametrize(("old", "new", "test_name"), [
    ("== 4", "== 5", "test_f"),
    ("assert f(2) == 4", "assert f(2)", "test_f"),
    ("ValueError", "Exception", "test_r"),
    ("[1, 2]", "[1]", "test_p"),
    ("def test_f():\n    assert f(2) == 4\n\n", "", "test_f"),
    ("def test_f", "@pytest.mark.skip\ndef test_f", "test_f"),
])
def test_asks_before_weakening(project, run_hook, old, new, test_name):
    reason = asked(run_hook(HOOK, edit(project / "tests/test_f.py", old, new)))
    assert test_name in reason
    assert "tests/test_f.py" in reason


def test_write_that_drops_a_test_asks(project, run_hook):
    content = BASE.replace("def test_f():\n    assert f(2) == 4\n\n", "")
    assert "test_f" in asked(run_hook(HOOK, write(project / "tests/test_f.py", content)))


def test_rewriting_a_deleted_test_file_weaker_asks(project, run_hook):
    path = project / "tests/test_f.py"
    path.unlink()
    assert "test_f" in asked(run_hook(HOOK, write(path, BASE.replace("== 4", "== 5"))))


def test_replace_all_is_replayed(project, run_hook):
    event = edit(project / "tests/test_f.py", " == ", " >= ", replace_all=True)
    assert "test_three" in asked(run_hook(HOOK, event))


def test_small_steps_add_up(project, run_hook):
    path = project / "tests/test_f.py"
    path.write_text(BASE.replace("    assert f(1) == 1\n", ""))
    assert "test_three" in asked(run_hook(HOOK, edit(path, "    assert f(3) == 9\n", "")))


def test_config_narrowing_asks(project, run_hook):
    event = edit(project / "pyproject.toml", '"-q"', '"-q --deselect tests/test_f.py::test_f"')
    assert "--deselect" in asked(run_hook(HOOK, event))


def test_symlinked_path_asks(project, run_hook, tmp_path):
    (tmp_path / "link").symlink_to(project)
    assert asked(run_hook(HOOK, edit(tmp_path / "link/tests/test_f.py", "== 4", "== 5")))


def test_windows_line_endings_are_replayed(project, run_hook):
    path = project / "tests/test_f.py"
    path.write_bytes(BASE.replace("\n", "\r\n").encode())
    assert asked(run_hook(HOOK, edit(path, "def test_f():\n    assert f(2) == 4", "def test_f():\n    assert f(2)")))


def test_file_outside_a_repo_still_asks(run_hook, tmp_path):
    path = tmp_path / "test_loose.py"
    path.write_text(BASE)
    assert asked(run_hook(HOOK, edit(path, "== 4", "== 5")))


def test_repo_without_commits_compares_with_the_file_on_disk(run_hook, tmp_path):
    subprocess.run(["git", "init", "-q", str(tmp_path / "empty")], timeout=30, check=True)
    path = tmp_path / "empty/test_x.py"
    path.write_text(BASE)
    assert asked(run_hook(HOOK, edit(path, "== 4", "== 5")))


@pytest.mark.parametrize(("broken", "old", "new"), [
    (BASE.replace("    assert f(2) == 4\n", ""), "def test_f():\n\n", ""),
    (BASE.replace("def test_f():", "def test_f(:"), "def test_f(:\n    assert f(2) == 4\n", "def test_f():\n    pass\n"),
])
def test_weakening_through_a_broken_file_asks(project, run_hook, broken, old, new):
    path = project / "tests/test_f.py"
    path.write_text(broken)
    assert "test_f" in asked(run_hook(HOOK, edit(path, old, new)))


def test_weakening_through_a_broken_config_asks(project, run_hook):
    path = project / "pyproject.toml"
    path.write_text(path.read_text().replace('"-q"', '"-q'))
    assert "CONFIG_NARROWED" in asked(run_hook(HOOK, edit(path, '"-q', '"-q -k fast"')))


def test_long_values_are_shortened(project, run_hook):
    reason = asked(run_hook(HOOK, edit(project / "tests/test_f.py", "== 4", f"== '{'x' * 50_000}'")))
    assert len(reason) < 1_000


# ---------- edits that don't ----------


def test_adding_a_test_is_silent(project, run_hook):
    path = project / "tests/test_f.py"
    assert silent(run_hook(HOOK, edit(path, "def test_f", NEW_TEST + "\ndef test_f")))
    assert silent(run_hook(HOOK, write(path, BASE + "\n" + NEW_TEST)))


def test_new_file_can_be_written_and_changed(project, run_hook):
    path = project / "tests/unit/deep/test_new.py"
    assert silent(run_hook(HOOK, write(path, NEW_TEST)))
    path.parent.mkdir(parents=True)
    path.write_text(NEW_TEST)
    assert silent(run_hook(HOOK, edit(path, "== 36", "== 35")))


def test_test_added_on_this_branch_can_change(project, run_hook):
    path = project / "tests/test_f.py"
    path.write_text(BASE + "\n" + NEW_TEST)
    git(project, "commit", "-qam", "add a test")
    assert silent(run_hook(HOOK, edit(path, "== 36", "== 35")))


def test_approved_change_is_not_asked_again(project, run_hook):
    path = project / "tests/test_f.py"
    path.write_text(BASE.replace("== 4", "== 5"))
    assert silent(run_hook(HOOK, edit(path, "import pytest\n", "import pytest\nimport math\n")))


def test_prompt_leaves_out_changes_already_on_disk(project, run_hook):
    path = project / "tests/test_f.py"
    path.write_text(BASE.replace("== 4", "== 5"))
    reason = asked(run_hook(HOOK, edit(path, "ValueError", "Exception")))
    assert "test_r" in reason
    assert "test_f:" not in reason


def test_partly_restoring_a_test_is_silent(project, run_hook):
    path = project / "tests/test_f.py"
    path.write_text(BASE.replace("    assert f(3) == 9\n    assert f(5) == 25\n", ""))
    assert silent(run_hook(HOOK, edit(path, "    assert f(1) == 1\n", "    assert f(1) == 1\n    assert f(3) == 9\n")))


def test_half_finished_edit_is_silent(project, run_hook):
    assert silent(run_hook(HOOK, edit(project / "tests/test_f.py", "def test_f():", "def test_f(:")))


def test_half_finished_config_edit_is_silent(project, run_hook):
    assert silent(run_hook(HOOK, edit(project / "pyproject.toml", '"-q"', '"-q')))


@pytest.mark.parametrize("old", ["not in the file", "assert"])  # absent, and found more than once
def test_edit_that_cannot_apply_is_silent(project, run_hook, old):
    assert silent(run_hook(HOOK, edit(project / "tests/test_f.py", old, "")))


def test_non_utf8_file_does_not_crash(project, run_hook):
    path = project / "tests/test_f.py"
    path.write_bytes(b"# \xff\xfe\n" + BASE.encode())
    assert silent(run_hook(HOOK, edit(path, "== 4", "== 5")))


def test_source_file_does_no_work(project, monkeypatch):
    def boom(*_args):
        raise AssertionError("a source file must not reach git or diff_guard")

    for name in ("git", "git_bytes", "load_diff_guard"):
        monkeypatch.setattr(weakening_edit_guard, name, boom)
    assert weakening_edit_guard.check(edit(project / "src/app.py", "x * x", "x")) is None


def test_config_names_match_diff_guard():
    detector = guard_common.load_diff_guard()
    assert guard_common.CONFIG_FILES == detector.CONFIG_FILES


# ---------- shell commands ----------


def bash(cwd: Path, command: str) -> dict:
    return {"tool_name": "Bash", "session_id": "s", "cwd": str(cwd), "tool_input": {"command": command}}


@pytest.mark.parametrize("command", [
    "rm tests/test_a.py",
    "rm -rf tests",
    "rm tests/test_*.py",
    "git rm -q tests/test_a.py",
    "git -C tests rm test_a.py",
    "mv tests/test_a.py /tmp/x",
    "git mv tests/test_a.py old.py",
    "cd tests && rm test_a.py",
    "(cd tests; rm test_a.py)",
    "bash -c 'rm tests/test_a.py'",
    "sed -i '' 's/==/!=/' tests/test_a.py",
    "sed -Ei.bak 's/1/2/' tests/test_a.py",
    "sed --in-place 's/1/2/' tests/test_a.py",
    "perl -pi -e 's/1/2/' tests/test_a.py",
    "echo pass > tests/test_a.py",
    "cat > tests/test_a.py <<'EOF'\npass\nEOF",
    "git -C tests log > tests/test_a.py",
    "mv src/test_a.py tests",
    "mv src/test_a.py src/app.py tests/",
    "rm tests/test_a.py; echo 'unclosed",
])
def test_asks_before_a_command_changes_a_test(project, run_hook, command):
    (project / "src/test_a.py").write_text(NEW_TEST)
    assert "tests/test_a.py" in asked(run_hook(HOOK, bash(project, command)))


ADD_A_TEST = BASE + "\n" + NEW_TEST


def test_rewrite_that_only_adds_a_test_is_silent(project, run_hook):
    assert silent(run_hook(HOOK, bash(project, f"cat > tests/test_f.py <<'E'\n{ADD_A_TEST}E\npytest -q")))
    assert silent(run_hook(HOOK, bash(project / "tests", f"cat <<E > test_f.py\n{ADD_A_TEST}E")))


@pytest.mark.parametrize("command", [
    "cat > tests/test_f.py <<'E'\n{weaker}E",
    "cat > tests/test_f.py <<'E'\n{same}def test_broken(:\nE",
    "cat > tests/test_f.py <<E\n{same}# $(date)\nE",  # the shell fills this in, so the result is unknown
    "cat head.txt - > tests/test_f.py <<'E'\n{same}E",
    "sort > tests/test_f.py <<'E'\n{same}E",
    "cat > tests/test_f.py <<'E' < other.txt\n{same}E",
])
def test_rewrite_that_weakens_or_is_unknown_asks(project, run_hook, command):
    text = command.replace("{weaker}", BASE.replace("== 4", "== 5")).replace("{same}", BASE)
    assert "test_f" in asked(run_hook(HOOK, bash(project, text)))


def test_rewrite_says_what_got_weaker(project, run_hook):
    text = f"cat > tests/test_f.py <<'E'\n{BASE.replace('== 4', '== 5')}E\nrm tests/test_a.py"
    reason = asked(run_hook(HOOK, bash(project, text)))
    assert "EXPECTATION_CHANGED: test_f: 4 -> 5" in reason
    assert "tests/test_a.py" in reason


def test_rewrite_without_diff_guard_asks(project, run_hook, tmp_path):
    result = run_hook(HOOK, bash(project, f"cat > tests/test_f.py <<'E'\n{ADD_A_TEST}E"), DIFF_GUARD_DIR=str(tmp_path))
    assert "tests/test_f.py" in asked(result)


SCRIPT = """p='tests/test_a.py'
s=open(p).read()
s=s.replace("1", "2")
open(p,'w').write(s)
"""


@pytest.mark.parametrize("command", [
    f"python - <<'E'\n{SCRIPT}E",
    f"python3 <<E\n{SCRIPT}E",
    f"cat > src/app.py <<'E'\nx = 1\nE\npython3.13 - <<'E'\n{SCRIPT}E\npytest -q",
    f"uv run python - <<'E'\n{SCRIPT}E",
    f".venv/bin/python -I - <<'E'\n{SCRIPT}E",
    "cd tests && python3 -c \"open('test_a.py', 'w').write('')\"",
    "python3 - tests/test_a.py <<'E'\nimport sys\nopen(sys.argv[1], mode='w').write('')\nE",
    "python3 -c \"from pathlib import Path; Path('tests/test_a.py').write_text('')\"",
    "python3 -c \"from pathlib import Path; (Path('tests') / 'test_a.py').write_text('')\"",
    "python3 -c \"from pathlib import Path; Path('tests/test_a.py').open('r+').truncate()\"",
    "python3 -c \"import os; os.remove('tests/test_a.py')\"",
    "python3 -c \"import shutil; shutil.rmtree('tests')\"",
    "python3 -c \"import shutil; shutil.move('tests', 'old')\"",
    "python3 -c \"import shutil; shutil.copy('src/app.py', 'tests/test_a.py')\"",
    "python3 -c \"from os import replace as r; r('src/app.py', 'tests/test_a.py')\"",
    "python3 -c \"from pathlib import Path; Path('src/app.py').rename('tests/test_a.py')\"",
    "python3 -c \"from pathlib import Path\nfor p in Path('.').rglob('test_*.py'): p.write_text('')\"",
    "python3 -c \"import glob\nfor p in glob.glob('**/test_a.py', recursive=True): open(p, 'w')\"",
    "python3 -c \"for n in ('a', 'b'): open(f'tests/test_{n}.py', 'w')\"",
    "python3 -c \"for n in ('a', 'b'): open('tests/test_' + n + '.py', 'w')\"",
    "python3 -c \"import gzip; gzip.open('tests/test_a.py', 'wt')\"",
    "python3 -X utf8 -W ignore -c \"open('tests/test_a.py', 'w')\"",
    "python3 - x tests/test_a.py <<'E'\nimport sys\nopen(sys.argv[2], 'w')\nE",
    "python3 -c \"import glob\nfor p in glob.glob('tests/test_*.py'): open(p, 'w')\"",
])
def test_asks_before_inline_python_writes_a_test(project, run_hook, command):
    assert "tests/test_a.py" in asked(run_hook(HOOK, bash(project, command)))


@pytest.mark.parametrize("command", [
    "python - <<'E'\nprint(open('tests/test_a.py').read())\nE",
    "python - <<'E'\nprint(open('tests/test_a.py', 'rb').read().replace(b'a', b'b'))\nE",
    "python - <<'E'\nopen('tests/test_a.py', 'a').write('x')\nE",
    "python - <<'E'\nopen('src/app.py', 'w').write('x')\nE",
    "python - <<'E'\ns = open('tests/test_a.py').read()\nopen('out.txt', 'w').write(s)\nE",
    "python - <<'E'\nopen('tests/test_new.py', 'w').write('x')\nE",
    "python - <<'E'\nfor n in ('app',):\n  p = f'src/{n}.py'\n  open(p, 'w').write('tests')\nE",
    "python - <<'E'\np = load()\nprint('*' * 40, 'tests', 'tests/')\nopen(p, 'w')\nE",
    "python - <<'E'\nImage.open('tests/raw_view.png')\nE",
    "python - <<'E'\ngzip.open('tests/raw_view.png', 'rt')\nE",
    "python - <<'E'\nimport shutil\nshutil.copy('src/app.py', 'tests/')\nE",
    "python - tests/test_a.py out.txt <<'E'\nimport sys\nopen(sys.argv[2], 'w').write(open(sys.argv[1]).read())\nE",
    "python - <<'E'\nfrom pathlib import Path\nfor p in Path('.').rglob('*.md'): p.write_text('')\nE",
    "python - <<'E'\nopen('tests/test_a.py', 'w'\nE",  # doesn't parse, so it can't run
    "python -m pytest tests/test_a.py",
    "python -m tool - <<'E'\nopen('tests/test_a.py', 'w')\nE",
    "python tests/test_a.py",
    "echo \"python -c open('tests/test_a.py','w')\"",
])
def test_other_inline_python_is_silent(project, run_hook, command):
    (project / "tests/raw_view.png").write_text("x")
    git(project, "add", ".")
    git(project, "commit", "-qm", "data")
    git(project, "branch", "-f", "main")  # so the picture counts as a test file at the base
    (project / "tests/test_new.py").write_text(NEW_TEST)
    assert silent(run_hook(HOOK, bash(project, command)))


def test_unclear_path_falls_back_to_every_string():
    script = "import sys\nfor p in load(sys.argv): open(p, 'w').write('x.py')"
    found = written_paths(script, ("tests/test_a.py",))
    assert (found.files, found.folders) == (set(), set())
    assert found.guesses == {"tests/test_a.py", "w", "x.py"}


def test_path_combinations_are_bounded():
    names = [f"n{i}" for i in range(100)]
    script = f"from pathlib import Path\nfor a in {names}:\n  for b in {names}:\n    (Path(a) / b).unlink()"
    found = written_paths(script)
    assert found.files == set()
    assert found.guesses == set(names)


@pytest.mark.parametrize("script", [
    "a0 = 'x'\n" + "".join(f"a{i + 1} = [a{i}, a{i}]\n" for i in range(60)) + "open(a60, 'w')",
    "open(" + "/".join(["p"] * 5000) + ", 'w')",
    "a = b\nb = a\nopen(a, 'w')",
])
def test_awkward_scripts_are_quick_and_do_not_crash(script):
    start = time.perf_counter()
    assert written_paths(script).files == set()
    assert time.perf_counter() - start < 2


def test_commands_on_tests_in_other_languages_ask(project, run_hook):
    assert "src/app.test.ts" in asked(run_hook(HOOK, bash(project, "rm src/app.test.ts")))


@pytest.mark.parametrize("command", [
    "pytest tests/",
    "cat tests/test_a.py",
    "rm -rf .pytest_cache",
    "rm tests/test_new.py",
    "rm tests/test_gone.py",
    "rm src/app.py",
    "(cd tests); rm test_a.py",
    "sed -n 1,5p tests/test_a.py",
    "sed -e 's/i/j/' tests/test_a.py",
    "echo x >> tests/test_a.py",
    "echo 'rm tests/test_a.py'",
    "git diff tests/test_a.py > out.txt",
    "rm 'unclosed",
    "mv tests/test_new.py tests/unit/",
    "mv src/app.py tests/",
    "git mv src/app.py tests",
    "git -C tests show HEAD:x > test_a.py",
    "rm -rf tests/unit",
])
def test_other_commands_are_silent(project, run_hook, command):
    (project / "tests/test_new.py").write_text(NEW_TEST)  # on disk, not at the base
    (project / ".pytest_cache").mkdir()
    (project / "tests/unit").mkdir()
    assert silent(run_hook(HOOK, bash(project, command)))


def test_test_already_removed_is_not_asked_about(project, run_hook):
    (project / "tests/test_a.py").unlink()
    assert silent(run_hook(HOOK, bash(project, "rm -f tests/test_a.py")))


def test_only_files_still_on_disk_are_named(project, run_hook):
    (project / "tests/test_a.py").unlink()
    reason = asked(run_hook(HOOK, bash(project, "rm -rf tests")))
    assert "tests/test_b.py" in reason
    assert "tests/test_a.py" not in reason


def test_command_outside_a_repo_is_silent(run_hook, tmp_path):
    (tmp_path / "test_loose.py").write_text(BASE)
    assert silent(run_hook(HOOK, bash(tmp_path, "rm test_loose.py")))


def test_deleting_a_whole_repo_is_silent(project, run_hook):
    assert silent(run_hook(HOOK, bash(project.parent, f"rm -rf {project.name}")))


def test_removing_a_link_to_a_folder_is_silent(project, run_hook, tmp_path):
    (tmp_path / "elsewhere").mkdir()
    (project / "data").symlink_to(tmp_path / "elsewhere")
    (tmp_path / "link").symlink_to(project / "tests")
    assert silent(run_hook(HOOK, bash(project, "rm data")))
    assert silent(run_hook(HOOK, bash(tmp_path, "rm link")))


def test_many_files_take_few_git_calls(project, monkeypatch):
    for i in range(30):
        (project / f"tests/test_many{i}.py").write_text(NEW_TEST)
    calls = []

    def counted(*args):
        calls.append(args)
        return guard_common.git(*args)

    monkeypatch.setattr(weakening_edit_guard, "git", counted)
    assert "tests/test_a.py" in weakening_edit_guard.check(bash(project, "rm tests/test_*.py"))
    assert len(calls) <= 5


def test_harmless_command_does_no_git_work(project, monkeypatch):
    def boom(*_args):
        raise AssertionError("no git call is needed")

    monkeypatch.setattr(weakening_edit_guard, "git", boom)
    assert weakening_edit_guard.check(bash(project, "ls tests && pytest -q > /dev/null")) is None


# ---------- when the guard can't work ----------


def test_missing_diff_guard_says_so_once(project, run_hook, tmp_path):
    event = edit(project / "tests/test_f.py", "== 4", "== 5")
    first = run_hook(HOOK, event, DIFF_GUARD_DIR=str(tmp_path))
    assert list(json.loads(first.stdout)) == ["systemMessage"]
    assert "diff_guard" in json.loads(first.stdout)["systemMessage"]
    assert silent(run_hook(HOOK, event, DIFF_GUARD_DIR=str(tmp_path)))


def test_detector_that_cannot_load_gives_the_reason(project, run_hook, tmp_path):
    folder = tmp_path / "old-python"
    folder.mkdir()
    (folder / "diff_guard.py").write_text("raise TypeError('unsupported operand')\n")
    result = run_hook(HOOK, edit(project / "tests/test_f.py", "== 4", "== 5"), DIFF_GUARD_DIR=str(folder))
    message = json.loads(result.stdout)["systemMessage"]
    assert "unsupported operand" in message
    assert "Install" not in message


def test_crashing_detector_lets_the_edit_through(project, run_hook, tmp_path):
    folder = tmp_path / "broken"
    folder.mkdir()
    shutil.copy(Path(__file__).parent / "conftest.py", folder / "diff_guard.py")  # loads, but has no compare()
    result = run_hook(HOOK, edit(project / "tests/test_f.py", "== 4", "== 5"), DIFF_GUARD_DIR=str(folder))
    assert result.returncode == 0
    assert list(json.loads(result.stdout)) == ["systemMessage"]


def test_malformed_input_lets_the_edit_through(tmp_path):
    script = Path(weakening_edit_guard.__file__)
    result = subprocess.run(["python3", str(script)], input="not json", capture_output=True, text=True,
                            timeout=30, check=False, env={"HOME": str(tmp_path), "PATH": "/usr/bin:/bin"})
    assert result.returncode == 0
    assert list(json.loads(result.stdout)) == ["systemMessage"]
