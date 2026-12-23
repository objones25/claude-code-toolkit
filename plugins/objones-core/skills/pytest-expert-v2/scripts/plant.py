#!/usr/bin/env python3
"""Do the tests catch these bugs? Plants each one in a throwaway copy and runs the whole suite.

Run from the project's root with the Python that runs its tests:
    python plant.py BUGS.json [--timeout-s N] [-- PYTEST_ARGS...]
BUGS.json ("-" for standard input) is a list of {"name", "file", "old", "new"}, where "old" occurs
exactly once in "file". Exit 0: every bug caught. 1: one was missed. 2: could not check.
"""

import argparse
import json
import sys
import time
from pathlib import Path

from _throwaway import (
    CannotCheck,
    Parser,
    copy_files,
    main,
    project_files,
    run_pytest,
    scratch_dir,
)

KEYS = ("name", "file", "old", "new")
BROKEN = b"raise RuntimeError('broken on purpose')\n"
BASELINE_TIMEOUT_S = 600
NOT_CHECKED = ("Not checked: behavior that no planted bug touches, whether each test failed for "
               "the right reason, flaky tests, what subprocesses started by tests import, and "
               "git-ignored files (not copied).")


def load_bugs(source):
    try:
        text = sys.stdin.read() if source == "-" else Path(source).read_text()
        bugs = json.loads(text)
    except (OSError, ValueError) as error:
        raise CannotCheck(f"cannot read bugs from {source}: {error}") from None
    if not isinstance(bugs, list) or not bugs:
        raise CannotCheck(f"{source} must hold a non-empty list of bugs")
    for number, bug in enumerate(bugs, 1):
        if not (isinstance(bug, dict) and all(isinstance(bug.get(k), str) for k in KEYS)):
            raise CannotCheck(f"bug {number} needs the strings {', '.join(KEYS)}")
    return bugs


def prepare(tree, bug):
    """The file a bug goes in, its bytes now and its bytes with the bug."""
    name, file = bug["name"], bug["file"]
    path = (tree / file).resolve()
    if not path.is_relative_to(tree):
        raise CannotCheck(f"{name}: {file} is outside the project")
    if not path.is_file():
        raise CannotCheck(f"{name}: {file} is not a file in the copy (ignored files are not copied)")
    before = path.read_bytes()
    old, new = bug["old"].encode(), bug["new"].encode()
    if b"\r\n" in before:
        old, new = (part.replace(b"\n", b"\r\n") for part in (old, new))
    found = before.count(old) if old else 0
    if found != 1:
        raise CannotCheck(f"{name}: 'old' must occur exactly once in {file}, found {found} times")
    after = before.replace(old, new)
    if after == before:
        raise CannotCheck(f"{name}: 'new' is the same as 'old'")
    if path.suffix == ".py":
        try:
            compile(after, file, "exec")
        except (SyntaxError, ValueError) as error:
            raise CannotCheck(f"{name}: the planted code does not compile: {error}") from None
    return path, before, after


def require_green(run, limit_s):
    if run.code is None:
        raise CannotCheck(f"tests timed out after {limit_s:g} s before planting, in {run.running}")
    if run.code == 5:
        raise CannotCheck("no tests were collected")
    if run.code != 0 or not run.finished:
        test, message = next(iter(run.failed().items()), (f"pytest exit {run.code}", run.last_line))
        raise CannotCheck(f"tests fail before planting: {test}: {message} "
                          "(if they pass in place: ignored files are not copied)")
    if not any(status == "passed" for status, _ in run.results.values()):
        raise CannotCheck("no test passed before planting")


def report(name, run, limit_s):
    """Prints one bug's verdict and returns the tests it made fail."""
    failed = run.failed()
    if run.code == 5:
        raise CannotCheck(f"{name}: no tests were collected with the bug planted")
    if not run.red():
        print(f"MISSED {name}")
    else:
        print(f"CAUGHT {name}")
        if run.code is None:
            print(f"  timed out after {limit_s:g} s in {run.running}")
            failed[run.running] = ""
        elif not run.finished:
            where = f"in {run.running}" if run.running else f"before any test: {run.last_line}"
            print(f"  the run crashed {where}")
            if run.running:
                failed.setdefault(run.running, "")
        for test in list(failed)[:5]:
            print(f"  failed: {test}")
        if len(failed) > 5:
            print(f"  and {len(failed) - 5} more")
        message = next(filter(None, failed.values()), "")
        if message:
            print(f"  first failure: {message}")
    sys.stdout.flush()
    return set(failed)


def plant(args, pytest_args):
    bugs = load_bugs(args.bugs)
    original = Path.cwd().resolve()
    with scratch_dir() as scratch:
        tree = scratch / "tree"
        copy_files(original, project_files(), tree)
        planted = [prepare(tree, bug) for bug in bugs]  # every bug is valid before any run

        def run(limit_s):
            return run_pytest(tree, original, scratch, pytest_args, limit_s)

        limit_s = args.timeout_s or BASELINE_TIMEOUT_S
        started = time.monotonic()
        baseline = run(limit_s)
        require_green(baseline, limit_s)
        limit_s = args.timeout_s or max(10.0, 5 + 3 * (time.monotonic() - started))
        # a suite that stays green with a target broken is running some other copy of it
        for path, before in {path: before for path, before, _ in planted}.items():
            path.write_bytes(BROKEN)
            if not run(limit_s).red():
                raise CannotCheck(f"tests pass with {path.relative_to(tree)} broken, "
                                  "so they do not run it")
            path.write_bytes(before)

        made_to_fail, missed = set(), 0
        for bug, (path, before, after) in zip(bugs, planted, strict=True):
            path.write_bytes(after)
            result = run(limit_s)
            path.write_bytes(before)
            made_to_fail |= report(bug["name"], result, limit_s)
            missed += not result.red()

    idle = [t for t, (s, _) in baseline.results.items() if s == "passed" and t not in made_to_fail]
    print(f"No bug made these fail ({len(idle)}):")
    for test in idle:
        print(f"  {test}")
    print(NOT_CHECKED)
    return 1 if missed else 0


def build_parser():
    parser = Parser(prog="plant.py", description=__doc__,
                    formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("bugs", metavar="BUGS.json")
    parser.add_argument("--timeout-s", type=float, help="time limit for each pytest run")
    return parser


if __name__ == "__main__":
    sys.exit(main(plant, sys.argv[1:], build_parser()))
