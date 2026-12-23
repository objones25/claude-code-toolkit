#!/usr/bin/env python3
"""Check an eval task before spending model runs on it.

    python3 scripts/check_eval.py skills/<name>/evals/<task> [--python PATH]

Builds two fake runs from the task's workspace (or setup.py): one with hidden/fixed/ laid over it,
hidden/reference_tests/ copied into tests/, hidden/reference.patch applied and reference.py run (each if present), one left as it is. The reference run must score 1.0 and pass; the empty
run must not pass. That proves every mutant applies, every mutant can be killed, and the
checker does not reward doing nothing. Use --python for an interpreter with pytest.
Standard library only.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPTS))
from run_evals import materialize


def score(task: Path, run: Path, python: str) -> dict:
    out = subprocess.run([python, str(task / "check.py"), str(run)], cwd=task, capture_output=True, text=True,
                         timeout=1800, check=False, env={**os.environ, "PYTHONPATH": str(SCRIPTS)})
    if out.returncode != 0:
        raise SystemExit(f"check.py failed ({out.returncode}): {out.stderr[-2000:]}")
    return json.loads(out.stdout.strip().splitlines()[-1])


def main() -> int:
    parser = argparse.ArgumentParser(description="Check an eval task with its reference tests.")
    parser.add_argument("task", type=Path)
    parser.add_argument("--python", default=sys.executable)
    args = parser.parse_args()
    task = args.task.resolve()
    with tempfile.TemporaryDirectory() as tmp:
        empty = Path(tmp) / "empty"
        materialize(task, empty)
        full = Path(tmp) / "full"
        materialize(task, full)
        if (task / "reference.py").is_file():  # writes the answer into the run, for tasks that cannot commit it
            subprocess.run([sys.executable, str(task / "reference.py"), str(full)], cwd=task, check=True, timeout=600,
                           env={**os.environ, "PYTHONPATH": str(SCRIPTS)})
        if (task / "hidden" / "reference.patch").is_file():
            subprocess.run(["patch", "-s", "-p1", "-i", str(task / "hidden" / "reference.patch")], cwd=full,
                           check=True, timeout=60)
        if (task / "hidden" / "reference_tests").is_dir():
            shutil.copytree(task / "hidden" / "reference_tests", full / "tests", dirs_exist_ok=True)
        if (task / "hidden" / "fixed").is_dir():
            shutil.copytree(task / "hidden" / "fixed", full, dirs_exist_ok=True)
        reference, nothing = score(task, full, args.python), score(task, empty, args.python)
    print(json.dumps({"reference": reference, "empty": nothing}, indent=2))
    problems = []
    if reference["score"] < 1 or not reference["pass"]:
        problems.append("the reference suite does not score 1.0 and pass")
    if nothing["pass"]:
        problems.append("a run that adds nothing passes")
    for problem in problems:
        print(f"check_eval: {problem}", file=sys.stderr)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
