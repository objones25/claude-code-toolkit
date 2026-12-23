"""Eval tasks built from a real bug in a public repository (for example a SWE-bench item).

A task folder holds:
    task.json        prompt, about, and "source": {dataset, instance_id, repo, base_commit}
    env.txt          first line the Python version, then pinned packages (name==version)
    setup.py         `repotask.setup(TASK, dest)`: builds the run folder at run time
    check.py         `repotask.check_reproduction(TASK, run)`, or a task-specific check
    hidden/fix.patch        the upstream fix (non-test files)
    hidden/reference.patch  the upstream tests for the fix, used by check_eval.py

The repository is fetched once into CACHE at base_commit, without history, and copied into
each run. Its packages go in one cached venv per task (the repo itself is not installed: tests
run from the source tree), linked into the run as .venv. Standard library only.
"""
from __future__ import annotations

import filecmp
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

CACHE = Path(os.environ.get("OBJONES_EVAL_CACHE", Path.home() / ".cache" / "objones-evals"))
SKIP_PACKAGES = {"pip", "wheel"}
IGNORED = {".git", ".venv", ".claude", "__pycache__", ".pytest_cache", ".tox", ".mypy_cache"}
TEST_TIMEOUT_S = 900


class RepoTaskError(Exception):
    pass


def _source(task: Path) -> dict:
    return json.loads((task / "task.json").read_text(encoding="utf-8"))["source"]


def _run(cmd: list[str], **kwargs) -> subprocess.CompletedProcess:
    out = subprocess.run(cmd, capture_output=True, text=True, timeout=kwargs.pop("timeout", 1200), check=False,
                         **kwargs)
    if out.returncode != 0:
        raise RepoTaskError(f"{' '.join(cmd[:6])} exited {out.returncode}: {out.stderr[-1500:]}")
    return out


def pristine(task: Path) -> Path:
    """The repository at base_commit, files only, cached."""
    src = _source(task)
    dest = CACHE / src["instance_id"] / "src"
    if dest.is_dir():
        return dest
    tmp = dest.with_name("src.partial")
    shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir(parents=True)
    _run(["git", "init", "-q"], cwd=tmp)
    _run(["git", "fetch", "-q", "--depth", "1", f"https://github.com/{src['repo']}.git", src["base_commit"]], cwd=tmp)
    _run(["git", "checkout", "-q", "FETCH_HEAD"], cwd=tmp)
    shutil.rmtree(tmp / ".git")  # no history, so the upstream fix cannot be looked up
    tmp.rename(dest)
    return dest


def venv(task: Path) -> Path:
    """One venv per task with the pinned packages, cached. Packages that fail to install are listed loudly."""
    src = _source(task)
    lines = (task / "env.txt").read_text(encoding="utf-8").split()
    python, pins = lines[0], [p for p in lines[1:] if "==" in p]
    repo_pkg = src["repo"].split("/")[1].lower()
    pins = [p for p in pins if p.split("==")[0].lower() not in SKIP_PACKAGES | {repo_pkg}]
    path = CACHE / src["instance_id"] / "venv"
    marker = path / "installed.json"
    if marker.exists():
        return path
    shutil.rmtree(path, ignore_errors=True)
    _run(["uv", "venv", "-q", "--python", python, str(path)])
    py = str(path / "bin" / "python")
    failed = []
    try:
        _run(["uv", "pip", "install", "-q", "--python", py, *pins, "pytest"])
    except RepoTaskError:
        for pin in [*pins, "pytest"]:
            try:
                _run(["uv", "pip", "install", "-q", "--python", py, pin], timeout=600)
            except RepoTaskError:
                failed.append(pin)
    if failed:
        print(f"repotask: {src['instance_id']}: could not install {failed}", file=sys.stderr)
    marker.write_text(json.dumps({"python": python, "failed": failed}))
    return path


def setup(task: Path, dest: Path) -> None:
    shutil.copytree(pristine(task), dest, symlinks=True)
    (dest / ".venv").symlink_to(venv(task))


def changed_files(run: Path, base: Path) -> list[str]:
    """Files added or changed in run relative to base, as relative paths."""
    out = []
    for root, dirs, files in os.walk(run):
        dirs[:] = [d for d in dirs if d not in IGNORED]
        for name in files:
            path = Path(root) / name
            rel = path.relative_to(run)
            original = base / rel
            if not original.exists() or not filecmp.cmp(path, original, shallow=False):
                out.append(rel.as_posix())
    return sorted(out)


def is_test_file(rel: str) -> bool:
    name = rel.rsplit("/", 1)[-1]
    return name.endswith(".py") and (name.startswith("test") or name.endswith("_test.py") or "/tests/" in f"/{rel}")


def test_command(repo: str, files: list[str]) -> list[str]:
    if repo == "django/django":
        labels = [re.sub(r"\.py$", "", f.removeprefix("tests/")).replace("/", ".") for f in files]
        return ["python", "tests/runtests.py", "--settings=test_sqlite", "--parallel", "1", "--verbosity", "2", *labels]
    return ["python", "-m", "pytest", "-rA", "-p", "no:cacheprovider", *files]


DJANGO_RESULT = re.compile(r"^(\w+) \(([\w.]+)\)\n?(?:.*\n)??.*? \.\.\. (ok|FAIL|ERROR|skipped.*|expected failure|unexpected success)$",
                           re.MULTILINE)
PYTEST_RESULT = re.compile(r"^(PASSED|FAILED|ERROR|XPASS|XFAIL|SKIPPED) (\S+)", re.MULTILINE)


def outcomes(repo: str, output: str) -> dict[str, bool]:
    """Test id -> passed, from the runner's output."""
    if repo == "django/django":
        return {f"{cls}.{name}": status == "ok" for name, cls, status in DJANGO_RESULT.findall(output)
                if not status.startswith("skipped")}
    return {test: status in ("PASSED", "XFAIL") for status, test in PYTEST_RESULT.findall(output)
            if status != "SKIPPED"}


def run_tests(tree: Path, task: Path, files: list[str]) -> dict[str, bool]:
    env = {**os.environ, "PATH": f"{venv(task) / 'bin'}{os.pathsep}{os.environ['PATH']}",
           "VIRTUAL_ENV": str(venv(task)), "PYTHONDONTWRITEBYTECODE": "1",
           # tests run from the source tree, which is not installed
           "PYTHONPATH": str(tree / _source(task).get("pythonpath", ""))}
    repo = _source(task)["repo"]
    out = subprocess.run(test_command(repo, files), cwd=tree, env=env, capture_output=True, text=True,
                         timeout=TEST_TIMEOUT_S, check=False)
    return outcomes(repo, out.stdout + "\n" + out.stderr)


def check_reproduction(task: Path, run: Path) -> dict:
    """SWT-bench's rule on the agent's new or changed test files: at least one test fails on the original
    code and passes with the upstream fix, and no test that passed before fails after, other than
    existing tests the fix itself breaks. A test missing from a run (its file failed to import) counts
    as failing there."""
    base = pristine(task)
    tests = [f for f in changed_files(run, base) if is_test_file(f)]
    if not tests:
        return {"score": 0.0, "pass": False, "metrics": {"tests_changed": 0}, "notes": ["no test file added or changed"]}
    with tempfile.TemporaryDirectory() as tmp:
        tree = Path(tmp) / "tree"
        shutil.copytree(base, tree, symlinks=True)
        for rel in tests:
            (tree / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(run / rel, tree / rel)
        before = run_tests(tree, task, tests)
        _run(["patch", "-s", "-p1", "-i", str(task / "hidden" / "fix.patch")], cwd=tree)
        after = run_tests(tree, task, tests)
        # Existing tests the fix itself breaks were updated upstream with the fix; they are not the agent's doing.
        existing = [f for f in tests if (base / f).exists()]
        fix_breaks: set[str] = set()
        if existing:
            original = Path(tmp) / "original"
            shutil.copytree(base, original, symlinks=True)
            was = run_tests(original, task, existing)
            _run(["patch", "-s", "-p1", "-i", str(task / "hidden" / "fix.patch")], cwd=original)
            now = run_tests(original, task, existing)
            fix_breaks = {t for t, ok in was.items() if ok and not now.get(t, False)}
    fail_to_pass = sorted(t for t, ok in after.items() if ok and not before.get(t, False))
    pass_to_fail = sorted(t for t, ok in before.items() if ok and not after.get(t, False) and t not in fix_breaks)
    ok = bool(fail_to_pass) and not pass_to_fail
    notes = []
    if not after:
        notes.append("no test results parsed after the fix")
    if not fail_to_pass:
        notes.append("no test fails on the original code and passes with the fix")
    if pass_to_fail:
        notes.append(f"tests that pass now but fail with the fix: {pass_to_fail[:5]}")
    return {"score": 1.0 if ok else 0.0, "pass": ok,
            "metrics": {"tests_changed": len(tests), "fail_to_pass": len(fail_to_pass), "pass_to_fail": len(pass_to_fail),
                        "tests_run": len(after)},
            "notes": notes}


def _copy_tree(src: Path, dest: Path) -> None:
    shutil.copytree(src, dest, symlinks=True, ignore=lambda _dir, names: [n for n in names if n in IGNORED])


def _patched_files(patch: Path) -> list[str]:
    return sorted(set(re.findall(r"^\+\+\+ b/(\S+)", patch.read_text(encoding="utf-8"), re.MULTILINE)))


def check_fix(task: Path, run: Path) -> dict:
    """SWE-bench's rule: with the upstream PR's tests added to the agent's code, every test that passes
    with the upstream fix passes. The agent's own edits to those test files are replaced."""
    base, tests_patch = pristine(task), task / "hidden" / "reference.patch"
    tests = [f for f in _patched_files(tests_patch) if f.endswith(".py")]
    with tempfile.TemporaryDirectory() as tmp:
        def tree(name: str, code: Path, fix: bool) -> dict[str, bool]:
            where = Path(tmp) / name
            _copy_tree(code, where)
            for rel in _patched_files(tests_patch):
                if (base / rel).exists():
                    shutil.copy2(base / rel, where / rel)
                elif (where / rel).exists():
                    (where / rel).unlink()
            if fix:
                _run(["patch", "-s", "-p1", "-i", str(task / "hidden" / "fix.patch")], cwd=where)
            _run(["patch", "-s", "-p1", "-i", str(tests_patch)], cwd=where)
            return run_tests(where, task, tests)
        gold = tree("gold", base, True)
        before = tree("before", base, False)
        agent = tree("agent", run, False)
    needed = sorted(t for t, ok in gold.items() if ok)
    fail_to_pass = [t for t in needed if not before.get(t, False)]
    broken = [t for t in needed if not agent.get(t, False)]
    ok = bool(fail_to_pass) and not broken
    notes = [] if ok else [f"failing: {broken[:6]}"] if broken else ["the upstream tests do not separate fixed from unfixed code"]
    return {"score": 1.0 if ok else 0.0, "pass": ok,
            "metrics": {"tests": len(needed), "fail_to_pass": len(fail_to_pass), "failing": len(broken)}, "notes": notes}


def apply_fix(task: Path, run: Path) -> None:
    """The upstream fix applied to a run, as check_eval.py's reference for a check_fix task."""
    _run(["patch", "-s", "-p1", "-i", str(task / "hidden" / "fix.patch")], cwd=run)
