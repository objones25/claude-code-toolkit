"""Tests for the shell steps in assets/github/workflows/.

Each test takes a step's `run:` script out of the workflow file and executes it the way
GitHub Actions does (`bash -e`), with stub commands first on PATH.
"""

from __future__ import annotations

import os
import re
import subprocess
import textwrap
from pathlib import Path

import pytest

ASSETS = Path(__file__).resolve().parents[1] / "assets"
WORKFLOWS = ASSETS / "github" / "workflows"


def step_script(workflow: str, step: str) -> str:
    """The `run:` text of the step called `step`: one line, or a block scalar."""
    text = (WORKFLOWS / workflow).read_text(encoding="utf-8")
    found = re.search(rf"^      - name: {re.escape(step)}\n        run: (.*)\n((?:(?:          .*)?\n)*)", text, re.MULTILINE)
    assert found, f"{workflow} has no run step called {step!r}"
    return textwrap.dedent(found.group(2)) if found.group(1) == "|" else found.group(1)


def run_step(tmp_path: Path, script: str, stubs: dict[str, str], **env: str) -> subprocess.CompletedProcess[str]:
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    for name, body in stubs.items():
        stub = bin_dir / name
        stub.write_text(f"#!/bin/bash\n{body}\n", encoding="utf-8")
        stub.chmod(0o755)
    work = tmp_path / "work"
    work.mkdir()
    return subprocess.run(
        ["bash", "-e", "-c", script], cwd=work, env={**os.environ, **env, "PATH": f"{bin_dir}:{os.environ['PATH']}"},
        capture_output=True, text=True, timeout=60, check=False,
    )


def mutmut_stub(*statuses: str) -> dict[str, str]:
    lines = "".join(f"    pkg.x_f__mutmut_{n}: {status}\n" for n, status in enumerate(statuses, 1))
    return {"mutmut": f"cat <<'OUT'\n{lines}OUT"}


@pytest.mark.parametrize("status", ["survived", "suspicious", "no tests", "segfault", "not checked", "skipped"])
def test_mutation_gate_fails_on_every_status_that_is_not_a_detection(tmp_path, status):
    script = step_script("nightly.yml", "Gate on undetected mutants")

    run = run_step(tmp_path, script, mutmut_stub(status, status), MUTATION_MAX_UNDETECTED="1")

    assert run.returncode == 1, run.stdout + run.stderr
    assert "undetected mutants: 2 (limit 1)" in run.stdout


@pytest.mark.parametrize("statuses", [(), ("timeout", "caught by type check"), ("survived", "timeout")], ids=["all-killed", "detected", "at-the-limit"])
def test_mutation_gate_passes_up_to_the_limit(tmp_path, statuses):
    script = step_script("nightly.yml", "Gate on undetected mutants")

    run = run_step(tmp_path, script, mutmut_stub(*statuses), MUTATION_MAX_UNDETECTED="1")

    assert run.returncode == 0, run.stdout + run.stderr


STEPS_WITHOUT_TESTS_ON_DAY_ONE = [("tests.yml", "Integration tests"), ("nightly.yml", "Solver-backed property tests")]


@pytest.mark.parametrize(("workflow", "step"), STEPS_WITHOUT_TESTS_ON_DAY_ONE)
def test_a_layer_with_no_tests_yet_warns_and_passes(tmp_path, workflow, step):
    run = run_step(tmp_path, step_script(workflow, step), {"pytest": "exit 5"})

    assert run.returncode == 0, run.stdout + run.stderr
    assert "::warning::" in run.stdout


@pytest.mark.parametrize(("workflow", "step"), STEPS_WITHOUT_TESTS_ON_DAY_ONE)
@pytest.mark.parametrize("status", [1, 2, 4])
def test_a_red_or_broken_layer_still_fails(tmp_path, workflow, step, status):
    run = run_step(tmp_path, step_script(workflow, step), {"pytest": f"exit {status}"})

    assert run.returncode != 0


@pytest.mark.parametrize(("workflow", "step"), STEPS_WITHOUT_TESTS_ON_DAY_ONE)
@pytest.mark.parametrize(("summary", "warns"), [("1 skipped, 4 deselected in 0.02s", True), ("3 passed, 1 skipped in 0.02s", False)])
def test_a_layer_where_every_test_skips_warns(tmp_path, workflow, step, summary, warns):
    run = run_step(tmp_path, step_script(workflow, step), {"pytest": f"echo '{summary}'"})

    assert run.returncode == 0, run.stdout + run.stderr
    assert summary in run.stdout
    assert ("::warning::" in run.stdout) is warns


NO_CONTRACTS = "echo 'WARNING: Targets found, but contain no checkable functions.' >&2"


@pytest.mark.parametrize(("stub", "status", "warns"), [(NO_CONTRACTS, 0, True), ("exit 0", 0, False), ("echo 'src/a.py:3: error'; exit 1", 1, False)])
def test_contract_check_warns_when_there_are_no_contracts(tmp_path, stub, status, warns):
    run = run_step(tmp_path, step_script("nightly.yml", "Contract check (PEP 316 docstrings)"), {"crosshair": stub})

    assert run.returncode == status, run.stdout + run.stderr
    assert ("::warning::" in run.stdout) is warns


@pytest.mark.parametrize(("has_src", "ruff_status", "expected"), [(False, 0, 1), (True, 0, 0), (True, 1, 1)])
def test_security_lint_fails_when_its_folder_does_not_exist(tmp_path, has_src, ruff_status, expected):
    """ruff only warns about a missing folder and exits 0."""
    script = step_script("security.yml", "Bandit rules via ruff (S)")

    run = run_step(tmp_path, ("mkdir src\n" if has_src else "") + script, {"ruff": f"exit {ruff_status}"})

    assert run.returncode == expected, run.stdout + run.stderr
    assert ("::error::" in run.stdout) is not has_src


def test_fuzz_job_warns_and_passes_when_there_is_no_target(tmp_path):
    run = run_step(tmp_path, step_script("nightly.yml", "Fuzz every target for 5 minutes"), {"python": "echo ran; exit 1"})

    assert run.returncode == 0, run.stdout + run.stderr
    assert "::warning::" in run.stdout
    assert "ran" not in run.stdout


def test_dependency_audit_does_not_fail_on_the_project_itself():
    """pip-audit --strict turns every skipped package into an error, and the project is always skipped."""
    script = step_script("security.yml", "pip-audit (installed environment)")

    assert script == "pip-audit --skip-editable"


def test_history_secret_scan_runs_a_hook_that_reads_commits():
    """The upstream gitleaks hook scans the staged diff, and in CI nothing is staged."""
    script = step_script("security.yml", "gitleaks over full history")
    hook = re.search(r"pre-commit run ([\w-]+) --hook-stage manual ", script)
    assert hook, script

    config = (ASSETS / ".pre-commit-config.yaml").read_text(encoding="utf-8")
    definition = re.search(rf"alias: {hook.group(1)}\n((?: {{8}}.*\n)+)", config)
    assert definition, f"no hook with alias {hook.group(1)}"
    assert "stages: [manual]" in definition.group(1)
    entry = re.search(r"entry: (.+)", definition.group(1))
    assert entry, definition.group(1)
    assert entry.group(1).startswith("gitleaks git ")
    assert "--staged" not in entry.group(1)
    assert "--pre-commit" not in entry.group(1)
