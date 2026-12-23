import hashlib
import json
import os
import py_compile
import signal
import subprocess
import sys
import time

import pytest

SHOP = '''def total(prices):
    return sum(prices)


def is_free(amount):
    return amount >= 100
'''
TESTS = '''from shop import is_free, total

def test_total():
    assert total([1, 2]) == 3

def test_free():
    assert is_free(150)

def test_constant():
    assert True
'''
FILES = {"shop.py": SHOP, "test_shop.py": TESTS}


def bug(name, old, new, file="shop.py"):
    return {"name": name, "file": file, "old": old, "new": new}


DROPS = bug("drops an item", "sum(prices)", "sum(prices[1:])")
BOUNDARY = bug("boundary", ">= 100", "> 100")


def plant(toolbox, project, bugs, *args, **kwargs):
    spec = project.parent / "bugs.json"
    spec.write_text(bugs if isinstance(bugs, str) else json.dumps(bugs))
    return toolbox.run_script("plant", project, spec, *args, **kwargs)


def refused(result, *words):
    assert result.returncode == 2, result.stdout + result.stderr
    assert "Traceback" not in result.stderr
    assert len(result.stderr.strip().splitlines()) == 1, result.stderr
    for word in words:
        assert word in result.stderr, result.stderr


def test_reports_caught_missed_and_idle_tests_without_touching_the_project(toolbox, tmp_path):
    project = toolbox.make_project(tmp_path / "p", FILES, {"notes.txt": "untracked\n"})
    before = toolbox.snapshot(project)

    result = plant(toolbox, project, [DROPS, BOUNDARY])

    assert result.returncode == 1, result.stdout + result.stderr
    out = result.stdout
    assert "CAUGHT drops an item\n" in out
    assert "failed: test_shop.py::test_total\n" in out
    assert "first failure: " in out and "assert 2 == 3" in out
    assert "MISSED boundary\n" in out
    idle = out.split("No bug made these fail")[1].split("Not checked")[0]
    assert "test_shop.py::test_free" in idle and "test_shop.py::test_constant" in idle
    assert "test_shop.py::test_total" not in idle
    assert "Not checked: " in out and "OK" not in out
    assert toolbox.snapshot(project) == before


def test_all_caught_exits_0_runs_every_test_and_reads_bugs_from_stdin(toolbox, tmp_path):
    both = bug("both broken", SHOP, "def total(prices):\n    return 0\n\ndef is_free(amount):\n    return False\n")
    # -x in the project's config must not stop a run at its first failure
    project = toolbox.make_project(tmp_path / "p", {**FILES, "pytest.ini": "[pytest]\naddopts = -x\n"})

    result = toolbox.run_script("plant", project, "-", stdin=json.dumps([both]))

    assert result.returncode == 0, result.stdout + result.stderr
    assert "failed: test_shop.py::test_total\n" in result.stdout
    assert "failed: test_shop.py::test_free\n" in result.stdout


def test_pytest_args_select_tests(toolbox, tmp_path):
    project = toolbox.make_project(tmp_path / "p", FILES)

    result = plant(toolbox, project, [DROPS], "--", "-k", "free or constant")

    assert result.returncode == 1, result.stdout + result.stderr
    assert "MISSED drops an item" in result.stdout


@pytest.mark.parametrize(
    ("bugs", "words"),
    [
        ("{not json", ["bugs.json"]),
        ('{"name": "x"}', ["list"]),
        ("[]", ["list"]),
        ([{"name": "x", "file": "shop.py", "old": "a"}], ["new"]),
        ([bug("absent", "nowhere", "x")], ["absent", "0 times"]),
        ([bug("twice", "def ", "x")], ["twice", "2 times"]),
        ([bug("same", ">= 100", ">= 100")], ["same"]),
        ([bug("broken", ">= 100", ">= (")], ["broken", "compile"]),
        ([bug("outside", "a", "b", "../outside.py")], ["../outside.py", "outside the project"]),
        ([bug("gone", "a", "b", "nothing.py")], ["nothing.py"]),
    ],
)
def test_bad_bugs_are_refused_before_anything_runs(toolbox, tmp_path, bugs, words):
    (tmp_path / "outside.py").write_text("a\n")
    project = toolbox.make_project(tmp_path / "p", FILES)
    refused(plant(toolbox, project, bugs), *words)


def test_missing_bugs_file_is_refused(toolbox, tmp_path):
    project = toolbox.make_project(tmp_path / "p", FILES)
    refused(toolbox.run_script("plant", project, "absent.json"), "absent.json")


def test_outside_a_git_repository_is_refused(toolbox, tmp_path):
    project = tmp_path / "p"
    project.mkdir()
    toolbox.write(project, FILES)
    refused(plant(toolbox, project, [DROPS], env={"GIT_CEILING_DIRECTORIES": str(tmp_path)}), "needs a git repository")


def test_missing_pytest_is_refused(toolbox, tmp_path):
    project = toolbox.make_project(tmp_path / "p", FILES)
    refused(plant(toolbox, project, [DROPS], python_flags=["-S"]), "pytest is not installed")


def test_no_tests_collected_is_refused(toolbox, tmp_path):
    project = toolbox.make_project(tmp_path / "p", {"shop.py": SHOP})
    refused(plant(toolbox, project, [DROPS]), "no tests")


def test_suite_that_already_fails_is_refused_and_mentions_ignored_files(toolbox, tmp_path):
    files = {**FILES, ".gitignore": "data.txt\n",
             "test_data.py": "def test_data():\n    open('data.txt').read()\n"}
    project = toolbox.make_project(tmp_path / "p", files, {"data.txt": "here\n"})
    refused(plant(toolbox, project, [DROPS]), "before planting", "test_data", "ignored files are not copied")


def test_tests_that_do_not_run_the_copy_are_refused(toolbox, tmp_path):
    # the suite passes whatever shop.py says
    project = toolbox.make_project(tmp_path / "p", {"shop.py": SHOP, "test_x.py": "def test_x():\n    pass\n"})
    refused(plant(toolbox, project, [DROPS]), "shop.py", "broken")


def test_tests_that_import_the_original_source_are_refused(toolbox, tmp_path):
    project = tmp_path / "p"
    conftest = f"import sys\nsys.path.insert(0, {str(project / 'src')!r})\n"
    toolbox.make_project(project, {"src/shop.py": SHOP, "tests/test_shop.py": TESTS, "tests/conftest.py": conftest})
    refused(plant(toolbox, project, [bug("x", ">= 100", "> 100", "src/shop.py")]), "shop", "not the copy")


def test_src_layout_with_an_editable_install_tests_the_copy(toolbox, tmp_path):
    files = {"src/shop/__init__.py": SHOP, "tests/test_shop.py": TESTS}
    project = toolbox.make_project(tmp_path / "p", files)
    bugs = [bug("drops", "sum(prices)", "sum(prices[1:])", "src/shop/__init__.py")]

    result = plant(toolbox, project, bugs, env={"PYTHONPATH": str(project / "src")})

    assert result.returncode == 0, result.stdout + result.stderr
    assert "CAUGHT drops" in result.stdout


def test_stale_bytecode_in_the_project_is_not_used(toolbox, tmp_path):
    project = toolbox.make_project(tmp_path / "p", FILES)
    # a .pyc that Python trusts without looking at the source, so copying it would hide every plant
    py_compile.compile(str(project / "shop.py"), invalidation_mode=py_compile.PycInvalidationMode.UNCHECKED_HASH)
    same_length = bug("same length", ">= 100", ">= 900")

    result = plant(toolbox, project, [same_length])

    assert result.returncode == 0, result.stdout + result.stderr
    assert "CAUGHT same length" in result.stdout


def test_hang_on_a_planted_bug_is_caught_and_named_a_timeout(toolbox, tmp_path):
    hang = bug("never returns", "return sum(prices)", "while True: pass")
    project = toolbox.make_project(tmp_path / "p", FILES)

    result = plant(toolbox, project, [hang], "--timeout-s", "3")

    assert result.returncode == 0, result.stdout + result.stderr
    assert "CAUGHT never returns" in result.stdout
    assert "timed out after 3 s in test_shop.py::test_total" in result.stdout


SLEEPER = '''import os, subprocess, sys, time

def test_sleeps():
    child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
    with open(os.environ["PIDS"] + ".tmp", "w") as out:
        out.write(f"{os.getpid()} {child.pid}")
    os.replace(os.environ["PIDS"] + ".tmp", os.environ["PIDS"])
    time.sleep(60)
'''


def alive(pid):
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    return True


def wait_for(condition, seconds=15):
    end = time.monotonic() + seconds
    while not condition():
        assert time.monotonic() < end, "gave up waiting"
        time.sleep(0.05)


@pytest.mark.parametrize("signum", [signal.SIGINT, signal.SIGTERM, signal.SIGHUP, signal.SIGKILL], ids=lambda s: s.name)
def test_interrupted_run_leaves_the_project_as_it_was(toolbox, tmp_path, signum):
    project = toolbox.make_project(tmp_path / "p", {**FILES, "test_sleep.py": SLEEPER})
    before = toolbox.snapshot(project)
    (tmp_path / "bugs.json").write_text(json.dumps([DROPS]))
    (tmp_path / "temp").mkdir()
    pids_file = tmp_path / "pids"
    env = {**os.environ, **toolbox.quiet, "TMPDIR": str(tmp_path / "temp"), "PIDS": str(pids_file)}
    running = subprocess.Popen(
        toolbox.script_command("plant", tmp_path / "bugs.json"), cwd=project, env=env,
        stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True,
    )
    pids = []
    try:
        wait_for(pids_file.exists)
        pids = [int(p) for p in pids_file.read_text().split()]
        running.send_signal(signum)
        _, err = running.communicate(timeout=20)

        assert toolbox.snapshot(project) == before
        if signum != signal.SIGKILL:
            assert running.returncode == 128 + signum
            assert "Traceback" not in err
            wait_for(lambda: not any(map(alive, pids)))
            assert list((tmp_path / "temp").iterdir()) == []
    finally:
        running.kill()
        for pid in pids:
            if alive(pid):
                os.kill(pid, signal.SIGKILL)


def test_hang_on_the_unchanged_code_is_refused_and_its_processes_killed(toolbox, tmp_path):
    project = toolbox.make_project(tmp_path / "p", {**FILES, "test_sleep.py": SLEEPER})
    pids_file = tmp_path / "pids"

    result = plant(toolbox, project, [DROPS], "--timeout-s", "2", env={"PIDS": str(pids_file)})

    refused(result, "timed out after 2 s", "test_sleeps")
    wait_for(lambda: not any(alive(int(pid)) for pid in pids_file.read_text().split()))


def test_a_link_in_the_project_is_not_a_way_back_to_it(toolbox, tmp_path):
    project = toolbox.make_project(tmp_path / "p", FILES)
    (project / "alias.py").symlink_to(project / "shop.py")  # absolute: copied as is, it would escape
    before = toolbox.snapshot(project)

    result = plant(toolbox, project, [{**DROPS, "file": "alias.py"}])

    assert result.returncode == 0, result.stdout + result.stderr
    assert toolbox.snapshot(project) == before


def test_overlapping_runs_leave_the_project_as_it_was(toolbox, tmp_path):
    project = toolbox.make_project(tmp_path / "p", FILES)
    before = hashlib.sha256((project / "shop.py").read_bytes()).hexdigest()
    (tmp_path / "bugs.json").write_text(json.dumps([DROPS, BOUNDARY]))
    env = {**os.environ, **toolbox.quiet}
    runs = [
        subprocess.Popen(toolbox.script_command("plant", tmp_path / "bugs.json"), cwd=project, env=env,
                         stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        for _ in range(2)
    ]
    outputs = [run.communicate(timeout=40)[0] for run in runs]

    assert [run.returncode for run in runs] == [1, 1], outputs
    assert hashlib.sha256((project / "shop.py").read_bytes()).hexdigest() == before


# fails the run without failing a test, as a coverage threshold does
STRICT_END = """def pytest_sessionfinish(session):
    import shop
    if not shop.is_free(100):
        session.exitstatus = 1
"""


def test_a_failed_run_without_a_failed_test_is_a_miss(toolbox, tmp_path):
    project = toolbox.make_project(tmp_path / "p", {**FILES, "conftest.py": STRICT_END})

    result = plant(toolbox, project, [BOUNDARY])

    assert result.returncode == 1, result.stdout + result.stderr
    assert "MISSED boundary" in result.stdout and "CAUGHT" not in result.stdout


def test_a_failed_run_is_not_proof_that_the_tests_run_the_copy(toolbox, tmp_path):
    conftest = ("import pathlib\ndef pytest_sessionfinish(session):\n"
                "    if 'on purpose' in pathlib.Path('shop.py').read_text():\n"
                "        session.exitstatus = 1\n")
    files = {"shop.py": SHOP, "conftest.py": conftest, "test_x.py": "def test_x():\n    pass\n"}
    project = toolbox.make_project(tmp_path / "p", files)
    refused(plant(toolbox, project, [DROPS]), "shop.py", "broken")


@pytest.mark.parametrize("status", [0, 3])
def test_a_run_that_dies_part_way_is_a_crash(toolbox, tmp_path, status):
    dies = bug("exits", "return sum(prices)", f"import os; os._exit({status})")
    project = toolbox.make_project(tmp_path / "p", FILES)

    result = plant(toolbox, project, [dies])

    assert result.returncode == 0, result.stdout + result.stderr
    assert "CAUGHT exits\n  the run crashed in test_shop.py::test_total" in result.stdout


def test_each_plant_is_undone_before_the_next(toolbox, tmp_path):
    files = {**FILES, "other.py": "def one():\n    return 1\n"}
    project = toolbox.make_project(tmp_path / "p", files, {
        "test_other.py": "from other import one\ndef test_one():\n    assert one() > 0\n"})

    result = plant(toolbox, project, [DROPS, bug("unnoticed", "return 1", "return 2", "other.py")])

    assert "CAUGHT drops an item" in result.stdout and "MISSED unnoticed" in result.stdout


def test_the_original_project_is_not_left_on_pythonpath(toolbox, tmp_path):
    project = tmp_path / "p"
    check = (f"import os\ndef test_path():\n"
             f"    assert {str(project / 'src')!r} not in os.environ['PYTHONPATH'].split(os.pathsep)\n")
    toolbox.make_project(project, {**FILES, "test_path.py": check})

    result = plant(toolbox, project, [DROPS], env={"PYTHONPATH": str(project / "src")})

    assert result.returncode == 0, result.stdout + result.stderr


@pytest.mark.parametrize("script", ["plant", "replay"])
def test_an_old_python_is_refused_in_one_line(toolbox, tmp_path, script):
    path = toolbox.script_command(script)[-1]
    pretend = ("import os, runpy, sys; sys.version_info = (3, 9, 0); "
               "sys.path.insert(0, os.path.dirname(sys.argv[1])); "
               "runpy.run_path(sys.argv[1], run_name='__main__')")

    result = subprocess.run([sys.executable, "-c", pretend, path], check=False, cwd=tmp_path,
                            capture_output=True, text=True, timeout=30)

    refused(result, "Python 3.11 or later")
