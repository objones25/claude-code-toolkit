#!/usr/bin/env python3
"""Did the tests change to get to green? Compares the tests and code now with a base commit.

Run from the project's root with the Python that runs its tests:
    python replay.py [BASE] [--tests PATH]... [--timeout-s N] [-- PYTEST_ARGS...]
It runs BASE's tests on your code and your tests on BASE's code, in throwaway copies.

ALARM: an old test fails on the new code, a test that passed before is now gone, skipped or
failing, or a new test fails. Exit 0: no alarm. 1: alarms. 2: could not check.

Known misses: code that special-cases a test's input, code that detects pytest, tests weakened
while nothing is broken (unless removed or skipped), and test helpers or expected-output files
outside the test folders (name those with --tests).
"""

import argparse
import ast
import functools
import os
import sys
from pathlib import Path, PurePosixPath

from _throwaway import (
    CannotCheck,
    Parser,
    copy_files,
    git,
    link_inside,
    main,
    project_files,
    run_pytest,
    scratch_dir,
)

TIMEOUT_S = 600
CONFIG = {"conftest.py", "pytest.ini", "pyproject.toml", "tox.ini", "setup.cfg"}
TEST_FOLDERS = {"tests", "test"}
NOT_CHECKED = ("Not checked: whether any assertion is strong enough, code that special-cases a "
               "test's input or detects pytest, changes to the fixtures, helpers and data that "
               "new tests use, what subprocesses started by tests import, and git-ignored files "
               "(not copied).")


def is_test_side(name, extra):
    path = PurePosixPath(name)
    return (path.name in CONFIG or not TEST_FOLDERS.isdisjoint(path.parts[:-1])
            or path.match("test_*.py") or path.match("*_test.py")
            or any(path.is_relative_to(folder) for folder in extra))


def export(commit, root):
    """Writes the commit's files under the current folder to `root`; export-ignore does not apply."""
    entries = []
    for line in os.fsdecode(git("ls-tree", "-r", "-z", commit)).split("\0"):
        if line:
            info, name = line.split("\t", 1)
            mode, kind, sha = info.split()
            if kind == "blob" and "__pycache__" not in PurePosixPath(name).parts:
                entries.append((name, mode, sha))
    blobs = git("cat-file", "--batch", stdin="".join(f"{sha}\n" for *_, sha in entries).encode())
    at = 0
    for name, mode, _ in entries:
        start = blobs.index(b"\n", at) + 1
        size = int(blobs[at:start].split()[2])
        data, at = blobs[start : start + size], start + size + 1
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        if mode == "120000":
            link_inside(root, path, os.fsdecode(data))
        else:
            path.write_bytes(data)
            path.chmod(0o755 if mode == "100755" else 0o644)
    return [name for name, *_ in entries]


@functools.cache
def parsed(path):
    try:
        return ast.parse(path.read_bytes())
    except (OSError, SyntaxError, ValueError):
        return None  # pytest reports such a file itself


def body(tree, test):
    """The source of the test function behind a node id, without its own name."""
    file, *names = test.partition("[")[0].split("::")
    node = parsed(tree / file)
    for name in names:
        node = next((n for n in reversed(getattr(node, "body", []))
                     if getattr(n, "name", None) == name), None)
    return ast.dump(node).replace(f"name={names[-1]!r}", "name=''", 1) if names and node else None


def replacement(gone, base, new, old_results, new_results, used):
    """The new passing test that carries on a vanished one: moved, renamed or parametrized."""
    case = gone.partition("[")[2]
    fresh = [t for t, (s, _) in new_results.items()
             if s == "passed" and t not in old_results and t not in used]
    if not case and (cases := [t for t in fresh if t.startswith(f"{gone}[")]):
        return cases
    source = body(base, gone)
    return [t for t in fresh if source and t.partition("[")[2] == case and body(new, t) == source][:1]


def judge(base, new, old, now, cross):
    """Alarms, notes, and the new tests that are only old ones under another name."""
    alarms, notes, moved = {}, [], set()
    for test, (status, message) in cross.results.items():
        before = old.results.get(test, ("passed",))[0]
        if status == "failed":
            also = " (also failed at BASE; ignored files are not copied)" if before == "failed" else ""
            alarms[test] = f"old test fails on the new code: {test}: {message}{also}"
        elif status == "skipped" and before == "passed":
            alarms[test] = f"old test is skipped on the new code: {test}"
    for test, (status, _) in old.results.items():
        state = now.results.get(test, ("gone",))[0]
        if status != "passed" or state == "passed" or test in alarms:
            continue
        still_passes = state == "gone" and cross.results.get(test, ("",))[0] == "passed"
        if still_passes and (found := replacement(test, base, new, old.results, now.results, moved)):
            # a parametrized test is new code, so it still has to be shown red
            if found[0].partition("[")[0] != test or "[" in test:
                moved.update(found)
            notes.append(f"moved or renamed, check it still tests the same: {test} -> {found[0]}")
            continue
        alarms[test] = f"passed before, now {'failing' if state == 'failed' else state}: {test}"
    for test, (status, message) in now.results.items():
        if status == "failed" and test not in old.results:
            alarms[test] = f"new test fails on the new code: {test}: {message}"
    return alarms, notes, moved


def report_new(changed, back):
    red, lines = 0, []
    for test in changed:
        status = back.results.get(test, (None,))[0]
        if status is None or test in back.unloadable:
            lines.append(f"  UNPROVEN (could not load on the old code): {test}")
        elif status == "skipped":
            lines.append(f"  UNPROVEN (skipped on the old code): {test}")
        elif status == "passed":
            lines.append(f"  passes on the old code too: {test}")
        else:
            red += 1
    print(f"New or changed tests that fail on the old code: {red} of {len(changed)}")
    print("\n".join(lines), end="\n" if lines else "")


def extra_paths(given, original, names):
    found = []
    for path in given:
        full = (original / path).resolve()
        if not full.is_relative_to(original):
            raise CannotCheck(f"--tests {path} is outside the project")
        relative = PurePosixPath(full.relative_to(original).as_posix())
        if not any(PurePosixPath(name).is_relative_to(relative) for name in names):
            raise CannotCheck(f"--tests {path}: no such file in the project")
        found.append(relative)
    return found


def replay(args, pytest_args):
    original = Path.cwd().resolve()
    commit = os.fsdecode(git("rev-parse", "--verify", f"{args.base}^{{commit}}")).strip()
    with scratch_dir() as scratch:
        base, new, old_tests, new_tests = (scratch / n for n in ("base", "new", "cross", "back"))
        base.mkdir()
        base_names, new_names = export(commit, base), project_files()
        copy_files(original, new_names, new)
        extra = extra_paths(args.tests, original, base_names + new_names)
        # built before any run, so that nothing a test writes is carried over
        for tree, tests, code in ((old_tests, (base, base_names), (new, new_names)),
                                  (new_tests, (new, new_names), (base, base_names))):
            tree.mkdir()
            for (source, names), wanted in ((tests, True), (code, False)):
                copy_files(source, [n for n in names if is_test_side(n, extra) is wanted], tree)

        def run(tree, label, partial=False):
            limit_s = args.timeout_s or TIMEOUT_S
            result = run_pytest(tree, original, scratch, pytest_args, limit_s)
            if partial:  # what did not run is reported as unproven
                return result
            if result.code is None:
                raise CannotCheck(f"{label}: timed out after {limit_s:g} s in {result.running}")
            if result.code not in (0, 1, 5) and not result.results:
                raise CannotCheck(f"{label}: pytest exit {result.code}: {result.last_line}")
            return result

        now, old = run(new, "your tests on your code"), run(base, "BASE's tests on BASE")
        if not now.results and not old.results:
            raise CannotCheck("no tests were collected")
        if old.results and not any(status == "passed" for status, _ in old.results.values()):
            test, message = next(iter(old.failed().items()), ("all skipped", ""))
            raise CannotCheck(f"no test passes at BASE: {test}: {message} "
                              "(if they pass in place: ignored files are not copied)")
        cross = run(old_tests, "BASE's tests on your code")
        alarms, notes, moved = judge(base, new, old, now, cross)
        changed = [t for t in now.results
                   if "::" in t and t not in alarms and t not in moved
                   and (t not in old.results or body(new, t) != body(base, t))]
        # before printing: this run too can find that the check cannot be made
        back = run(new_tests, "your tests on BASE's code", partial=True) if changed else None
        for alarm in alarms.values():
            print("ALARM", alarm)
        for note in notes:
            print("note:", note)
        if back:
            if not back.finished:
                why = f"timed out in {back.running}" if back.code is None else back.last_line
                print(f"note: the run on the old code stopped part-way: {why}")
            report_new(changed, back)
        else:
            print(f"No {'other ' if alarms else ''}new or changed tests.")
    print(NOT_CHECKED)
    return 1 if alarms else 0


def build_parser():
    parser = Parser(prog="replay.py", description=__doc__,
                    formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("base", nargs="?", default="HEAD", metavar="BASE")
    parser.add_argument("--tests", action="append", default=[], metavar="PATH",
                        help="an extra path that belongs to the tests")
    parser.add_argument("--timeout-s", type=float, help="time limit for each pytest run")
    return parser


if __name__ == "__main__":
    sys.exit(main(replay, sys.argv[1:], build_parser()))
