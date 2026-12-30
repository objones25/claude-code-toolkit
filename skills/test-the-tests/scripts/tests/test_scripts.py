"""Runs the three scripts on a tiny package whose tests check one function well and one not at all."""
import json
import subprocess
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1]

CODE = '''import os
import re

WORD = re.compile(r"^(?:cat|dog)s?$")


def is_pet(text):
    return bool(WORD.match(text))


def big(n):
    return n > 3


def unchecked(n):
    return n + 1 if n > 0 else n


def alive(pid):
    os.kill(pid, 0)
    return True
'''

TESTS = '''from pkg.mod import big, is_pet


def test_big():
    assert [big(n) for n in (3, 4)] == [False, True]


def test_pets():
    assert is_pet("cat") and is_pet("dogs") and not is_pet("cow")
'''


def script(name, *args):
    return subprocess.run([sys.executable, str(SCRIPTS / name), *map(str, args)], capture_output=True, text=True, timeout=300, check=False)


def test_changes_are_planted_and_the_untested_ones_survive(tmp_path):
    repo = tmp_path / "repo"
    (repo / "pkg").mkdir(parents=True)
    (repo / "tests").mkdir()
    (repo / "pkg/__init__.py").write_text("")
    (repo / "pkg/mod.py").write_text(CODE)
    (repo / "tests/test_mod.py").write_text(TESTS)
    work = tmp_path / "work"
    work.mkdir()
    assert script("code_changes.py", repo, "pkg", work / "code.json").returncode == 0
    assert script("regex_changes.py", repo, "pkg", work / "regex.json").returncode == 0
    code, regex = json.loads((work / "code.json").read_text()), json.loads((work / "regex.json").read_text())
    assert {m["kind"] for m in regex} >= {"drop-alternative", "drop-anchor", "repeat"}
    both = work / "all.json"
    both.write_text(json.dumps(code + regex))

    done = script("run.py", repo, both, work / "out.json", "--python", sys.executable, "--jobs", "2")
    assert done.returncode == 0, done.stdout + done.stderr
    results = json.loads((work / "out.json").read_text())
    by_function = {}
    for m in code + regex:
        by_function.setdefault(m["function"], set()).add(results[m["id"]]["status"])
    assert by_function["big"] == {"caught"}
    assert by_function["unchecked"] == {"survived"}
    assert "left out" in by_function["alive"]  # the line that signals a process
    assert "caught" in by_function["<module>"]  # the pattern
    assert (repo / "pkg/mod.py").read_text() == CODE
    assert not list((work / "work").iterdir())


def test_a_suite_that_already_fails_is_refused(tmp_path):
    repo = tmp_path / "repo"
    (repo / "pkg").mkdir(parents=True)
    (repo / "tests").mkdir()
    (repo / "pkg/__init__.py").write_text("")
    (repo / "pkg/mod.py").write_text("def one():\n    return 1 if True else 2\n")
    (repo / "tests/test_mod.py").write_text("from pkg.mod import one\n\n\ndef test_one():\n    assert one() == 2\n")
    assert script("code_changes.py", repo, "pkg", tmp_path / "code.json").returncode == 0
    done = script("run.py", repo, tmp_path / "code.json", tmp_path / "out.json", "--python", sys.executable)
    assert done.returncode != 0 and "does not pass" in done.stderr


def test_a_change_is_caught_by_the_tests_of_a_module_that_uses_the_changed_one(tmp_path):
    repo = tmp_path / "repo"
    (repo / "pkg").mkdir(parents=True)
    (repo / "tests").mkdir()
    (repo / "pkg/__init__.py").write_text("")
    (repo / "pkg/low.py").write_text("def big(n):\n    return n > 3\n\n\ndef unchecked(n):\n    return n > 5\n")
    (repo / "pkg/high.py").write_text("from pkg.low import big\n\n\ndef label(n):\n    return 'big' if big(n) else 'small'\n")
    (repo / "pkg/untested.py").write_text("from pkg import low\n")
    (repo / "tests/test_low.py").write_text("import pkg.low\n\n\ndef test_it_loads():\n    assert pkg.low\n")
    (repo / "tests/test_high.py").write_text("from pkg.high import label\n\n\ndef test_label():\n    assert [label(3), label(4)] == ['small', 'big']\n")
    assert script("code_changes.py", repo, "pkg", tmp_path / "code.json").returncode == 0
    done = script("run.py", repo, tmp_path / "code.json", tmp_path / "out.json", "--python", sys.executable, "--jobs", "2", "--users")
    assert done.returncode == 0, done.stdout + done.stderr
    results = json.loads((tmp_path / "out.json").read_text())
    low = [m for m in json.loads((tmp_path / "code.json").read_text()) if m["file"] == "pkg/low.py"]
    caught = [results[m["id"]] for m in low if m["function"] == "big"]
    assert caught and all(r["status"] == "caught" and r["by"].startswith("tests/test_high.py") for r in caught)
    assert {results[m["id"]]["status"] for m in low if m["function"] == "unchecked"} == {"survived"}
