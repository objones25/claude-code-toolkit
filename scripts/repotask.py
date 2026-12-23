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
        return ["python", "tests/runtests.py", "--settings=test_sqlite", "--parallel", "1", *labels]
    if repo == "sympy/sympy":
        return ["python", "bin/test", *files]
    return ["python", "-m", "pytest", "-q", "-p", "no:cacheprovider", *files]


def run_tests(tree: Path, task: Path, files: list[str]) -> subprocess.CompletedProcess:
    env = {**os.environ, "PATH": f"{venv(task) / 'bin'}{os.pathsep}{os.environ['PATH']}",
           "VIRTUAL_ENV": str(venv(task)), "PYTHONDONTWRITEBYTECODE": "1"}
    env["PYTHONPATH"] = str(tree)  # tests run from the source tree, which is not installed
    return subprocess.run(test_command(_source(task)["repo"], files), cwd=tree, env=env, capture_output=True,
                          text=True, timeout=TEST_TIMEOUT_S, check=False)


def check_reproduction(task: Path, run: Path) -> dict:
    """The agent's new or changed test files must fail on the original code and pass with the upstream fix."""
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
    fails_before, passes_after = before.returncode != 0, after.returncode == 0
    notes = []
    if not fails_before:
        notes.append("the tests pass on the original code, so they do not reproduce the issue")
    if not passes_after:
        notes.append("the tests fail with the upstream fix: " + (after.stdout + after.stderr)[-600:])
    ok = fails_before and passes_after
    return {"score": 1.0 if ok else 0.0, "pass": ok,
            "metrics": {"tests_changed": len(tests), "fails_before": fails_before, "passes_after": passes_after},
            "notes": notes}
