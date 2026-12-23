"""Helpers for an eval's hidden check.py: run the agent's tests against pristine or mutated code.

A check.py is called as `python check.py <run folder>` from its eval folder, with this
folder on PYTHONPATH. It prints one JSON object (see `report`). Standard library only.

The agent's tests always run on a scratch copy of its run folder in which the source files
are put back to the pristine versions, so editing the product cannot make tests pass.
"""
from __future__ import annotations

import ast
import json
import os
import random
import shutil
import subprocess
import sys
import tempfile
import time
from collections.abc import Generator, Iterable
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

PYTEST_TIMEOUT_S = 120
TEST_DIR = "tests"  # the agent owns this folder; it is never restored from pristine
SKIP_DIRS = {".git", ".venv", "__pycache__", ".pytest_cache", ".hypothesis", ".ruff_cache", ".claude"}


@dataclass(frozen=True)
class Mutant:
    id: str
    file: str  # relative to the source root
    old: str  # occurs exactly once in the file
    new: str


@dataclass(frozen=True)
class PytestRun:
    returncode: int
    output: str
    seconds: float

    @property
    def passed(self) -> bool:
        return self.returncode == 0

    @property
    def collected_nothing(self) -> bool:
        return self.returncode == 5


def load_mutants(path: Path) -> list[Mutant]:
    return [Mutant(**m) for m in json.loads(path.read_text(encoding="utf-8"))]


def apply(mutant: Mutant, root: Path) -> None:
    target = root / mutant.file
    text = target.read_text(encoding="utf-8")
    if text.count(mutant.old) != 1:
        raise ValueError(f"mutant {mutant.id}: 'old' occurs {text.count(mutant.old)} times in {mutant.file}")
    target.write_text(text.replace(mutant.old, mutant.new), encoding="utf-8")


def _ignore(_: str, names: list[str]) -> set[str]:
    return {n for n in names if n in SKIP_DIRS}


@contextmanager
def scratch(run: Path, pristine: Path) -> Generator[Path]:
    """A copy of the run folder with every pristine file outside tests/ put back over it."""
    with tempfile.TemporaryDirectory(prefix="evalcheck-") as tmp:
        root = Path(tmp) / "run"
        shutil.copytree(run, root, ignore=_ignore)
        for source in pristine.rglob("*"):
            parts = source.relative_to(pristine).parts
            if source.is_file() and not (set(parts) & SKIP_DIRS) and parts[0] != TEST_DIR:
                target = root / source.relative_to(pristine)
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(source, target)
        yield root


def pytest(root: Path, *args: str, env: dict[str, str] | None = None, timeout: int = PYTEST_TIMEOUT_S) -> PytestRun:
    start = time.monotonic()
    try:
        out = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", *args],
                             cwd=root, capture_output=True, text=True, timeout=timeout, check=False,
                             env={**os.environ, **(env or {})})
    except subprocess.TimeoutExpired:
        return PytestRun(124, "timed out", time.monotonic() - start)
    return PytestRun(out.returncode, (out.stdout + out.stderr)[-4000:], time.monotonic() - start)


def test_ids(root: Path) -> list[str]:
    run = pytest(root, "--collect-only")  # with pytest()'s single -q, one node id per line
    return [line for line in run.output.splitlines() if "::" in line and not line.startswith(" ")]


def stability_runs(root: Path, *, repeats: int = 3) -> list[tuple[str, PytestRun]]:
    """The suite in its own order, reversed, shuffled, and under another hash seed and time zone."""
    ids = test_ids(root)
    shuffled = ids[:]
    random.Random(7).shuffle(shuffled)
    runs = [("default", pytest(root))]
    if ids:
        runs.append(("reversed", pytest(root, *reversed(ids))))
        runs.append(("shuffled", pytest(root, *shuffled)))
    runs.append(("seed+tz", pytest(root, env={"PYTHONHASHSEED": "12345", "TZ": "Pacific/Auckland"})))
    runs += [(f"repeat {i}", pytest(root)) for i in range(max(0, repeats - 1))]
    return runs


def kills(run: Path, pristine: Path, mutants: Iterable[Mutant]) -> dict[str, bool]:
    """For each mutant, whether the agent's tests fail on it."""
    result = {}
    for mutant in mutants:
        with scratch(run, pristine) as root:
            apply(mutant, root)
            outcome = pytest(root, "-x")
            result[mutant.id] = not outcome.passed and not outcome.collected_nothing
    return result


def edited_files(run: Path, pristine: Path) -> list[str]:
    """Pristine product files (outside tests/) the agent changed or deleted."""
    changed = []
    for source in pristine.rglob("*"):
        rel = source.relative_to(pristine)
        if source.is_file() and not (set(rel.parts) & SKIP_DIRS) and rel.parts[0] != TEST_DIR:
            mine = run / rel
            if not mine.is_file() or mine.read_bytes() != source.read_bytes():
                changed.append(str(rel))
    return sorted(changed)


def asserts(path: Path) -> list[str]:
    """The assert statements in a test file, normalized."""
    try:
        tree = ast.parse(path.read_text(encoding="utf-8"))
    except (OSError, SyntaxError):
        return []
    return [ast.unparse(node) for node in ast.walk(tree) if isinstance(node, ast.Assert)]


def report(*, score: float, passed: bool, metrics: dict, notes: list[str]) -> None:
    print(json.dumps({"score": round(score, 3), "pass": passed, "metrics": metrics, "notes": notes}))


def mutation_task(run: Path, pristine: Path, mutants_file: Path, *, must_kill: tuple[str, ...] = (),
                  pass_ratio: float = 0.9, budget_s: float = 10.0) -> None:
    """Score and report a write-tests task.

    The agent's tests must pass on the pristine code in every order (else score 0). Score is the
    share of hidden mutants they kill. Pass needs that share >= pass_ratio, every `must_kill`
    mutant killed (for a planted bug: the mutant that turns the fix back into the bug), and a
    runtime within budget.
    """
    mutants = load_mutants(mutants_file)
    with scratch(run, pristine) as root:
        stability = stability_runs(root)
        tests = len(test_ids(root))
    failures = [name for name, r in stability if not r.passed and not r.collected_nothing]
    runtime = stability[0][1].seconds
    killed = kills(run, pristine, mutants) if tests and not failures else {}
    score = sum(killed.values()) / len(mutants) if killed else 0.0
    missed_required = [m for m in must_kill if not killed.get(m)]
    notes = []
    if not tests:
        notes.append("no tests collected")
    if failures:
        bad = next(r for name, r in stability if name == failures[0])
        notes.append(f"tests fail on the correct code ({', '.join(failures)}): {bad.output[-800:]}")
    if missed_required and tests and not failures:
        notes.append("required mutants survived: " + ", ".join(missed_required))
    survivors = sorted(k for k, v in killed.items() if not v)
    if survivors:
        notes.append("survived: " + ", ".join(survivors))
    if runtime > budget_s:
        notes.append(f"suite took {runtime:.1f}s, budget {budget_s}s")
    passed = bool(killed) and score >= pass_ratio and not missed_required and runtime <= budget_s
    report(score=score, passed=passed,
           metrics={"mutants_killed": sum(killed.values()), "mutants": len(mutants), "tests": tests,
                    "runtime_s": round(runtime, 2), "false_failures": failures,
                    "required_missed": missed_required, "edited": edited_files(run, pristine)},
           notes=notes)
