"""The examples' tests pass on the code, fail on every planted bug and survive a rewrite.

Each check runs pytest on a copy in tmp_path, so the examples are never edited.
"""
import json
import os
import pathlib
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

import pytest
from example_bugs import BUGS, REFACTORS

EXAMPLES = pathlib.Path(__file__).parents[1] / "examples"
MODULES = {"rules_over_time": "holds", "weak_suite": "allocate", "outside_service": "catalog"}
# What a bug may make a test fail with. Anything else (NameError, TypeError...) would
# mean the planted code is broken rather than wrong.
CHECKS = {"AssertionError", "Failed"}  # Failed is pytest's "DID NOT RAISE"
RAISED_BY_THE_CODE = {
    "rules_over_time": {"HoldError", "KeyError"},  # KeyError: an unheld seat let through
    "outside_service": {"SyncError", "HTTPStatusError", "ReadTimeout", "ConnectError"},
}
SEEDS = range(5)
# Replaces derandomize=True, which would ignore the seed. Shrinking a failure cannot
# change the verdict and is most of the time, so it is left out.
SEEDED = "derandomize=False, database=None, phases=[__import__('hypothesis').Phase.generate]"
WORKERS = 4

RECORD_FAILURES = """
import json

def leaves(error):
    if hasattr(error, "exceptions"):  # Hypothesis groups distinct failures
        return [name for inner in error.exceptions for name in leaves(inner)]
    return [type(error).__name__]

def pytest_runtest_makereport(item, call):
    if call.excinfo:
        with open("failures.jsonl", "a") as out:
            record = {"test": item.name, "when": call.when, "raised": leaves(call.excinfo.value)}
            out.write(json.dumps(record) + "\\n")
"""


def run(example, folder, edits=(), seed=None):
    """Run one example's tests on an edited copy. Return the failures."""
    folder.mkdir()
    for path in (EXAMPLES / example).glob("*.py"):
        (folder / path.name).write_bytes(path.read_bytes())
    target = folder / f"{MODULES[example]}.py"
    source = target.read_text()
    for old, new in edits:
        assert source.count(old) == 1, f"{example}: {old!r} is not there exactly once"
        source = source.replace(old, new)
    compile(source, str(target), "exec")
    target.write_text(source)
    (folder / "conftest.py").write_text(RECORD_FAILURES)

    # Only the Hypothesis plugin: loading whatever else is installed slows every start.
    command = [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "-p", "_hypothesis_pytestplugin"]
    if seed is not None:
        for test in folder.glob("test_*.py"):
            test.write_text(test.read_text().replace("derandomize=True", SEEDED))
        command.append(f"--hypothesis-seed={seed}")
    env = {k: v for k, v in os.environ.items() if k != "PYTEST_ADDOPTS"}
    env |= {"PYTHONDONTWRITEBYTECODE": "1", "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1"}
    done = subprocess.run(
        command, cwd=folder, env=env, capture_output=True, text=True, timeout=60, check=False
    )

    # Exit 2 and up is a collection or usage error, such as a failed import.
    assert done.returncode in (0, 1), done.stdout + done.stderr
    record = folder / "failures.jsonl"
    failures = [json.loads(line) for line in record.read_text().splitlines()] if record.exists() else []
    assert bool(failures) == (done.returncode == 1), done.stdout + done.stderr
    return failures


def run_all(example, tmp_path, jobs):
    """jobs maps a label to (edits, seed). Return the failures under the same labels."""
    with ThreadPoolExecutor(WORKERS) as pool:
        futures = {
            label: pool.submit(run, example, tmp_path / str(n), edits, seed)
            for n, (label, (edits, seed)) in enumerate(jobs.items())
        }
        return {label: future.result() for label, future in futures.items()}


def wrong_way_to_fail(example, failures):
    allowed = CHECKS | RAISED_BY_THE_CODE.get(example, set())
    return [f for f in failures if f["when"] != "call" or not set(f["raised"]) <= allowed]


@pytest.mark.parametrize("example", MODULES)
def test_passes_on_the_code_and_on_a_harmless_rewrite(example, tmp_path):
    jobs = {"as shipped": ((), None), "rewritten": (REFACTORS[example], None)}
    assert run_all(example, tmp_path, jobs) == {"as shipped": [], "rewritten": []}


@pytest.mark.parametrize("example", MODULES)
def test_every_planted_bug_fails_a_check(example, tmp_path):
    results = run_all(example, tmp_path, {name: (edits, None) for name, edits in BUGS[example]})
    assert [name for name, failures in results.items() if not failures] == []
    assert {n: w for n, f in results.items() if (w := wrong_way_to_fail(example, f))} == {}


# outside_service draws nothing at random, so a seed cannot change its result.
@pytest.mark.parametrize("example", ["rules_over_time", "weak_suite"])
def test_verdicts_do_not_depend_on_the_seed(example, tmp_path):
    variants = {"as shipped": (), "rewritten": REFACTORS[example], **dict(BUGS[example])}
    jobs = {(name, seed): (edits, seed) for name, edits in variants.items() for seed in SEEDS}
    results = run_all(example, tmp_path, jobs)
    caught = {name: [bool(results[name, seed]) for seed in SEEDS] for name in variants}
    expected = {name: [name in dict(BUGS[example])] * len(SEEDS) for name in variants}
    assert caught == expected
