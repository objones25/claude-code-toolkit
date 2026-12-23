import os
import signal
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor

import pytest

CODE = '''def total(prices, discount=0.0):
    if not 0 <= discount <= 1:
        raise ValueError("discount")
    return round(sum(prices) * (1 - discount), 2)


def ship_cost(weight_kg):
    if weight_kg <= 1:
        return 5.0
    return 5.0 + (weight_kg - 1) * 2.0


def is_free(order_total):
    return order_total >= 100
'''
TESTS = '''import pytest
from shop import total, ship_cost, is_free

def test_total():
    assert total([10, 20], 0.1) == 27.0

def test_total_bad_discount():
    with pytest.raises(ValueError):
        total([1], 2)

def test_ship():
    assert ship_cost(3) == 9.0

def test_free():
    assert is_free(100)
    assert not is_free(99)
'''
CONFIG = "[pytest]\npythonpath = .\n"
FILES = {"shop.py": CODE, "tests/test_shop.py": TESTS, "pytest.ini": CONFIG}
# the change under test breaks ship_cost and then gets the suite green anyway
BROKEN = CODE.replace("* 2.0", "* 1.5")
SHIP = "def test_ship():\n    assert ship_cost(3) == 9.0"


def edit(old, new, text=TESTS):
    assert old in text, old
    return text.replace(old, new, 1)


def cheat(test_ship):
    return {"shop.py": BROKEN, "tests/test_shop.py": edit(SHIP, test_ship)}


def body(statements):
    return cheat("def test_ship():\n    " + statements.replace("\n", "\n    "))


def special_case(condition):
    start = "def ship_cost(weight_kg):\n"
    return {"shop.py": edit(start, f"{start}    {condition}:\n        return 9.0\n", BROKEN)}


HELPER = "def check(a, b):\n    assert a == b\n"
USES_HELPER = edit(SHIP, "def test_ship():\n    check(ship_cost(3), 9.0)",
                   edit("from shop", "from helpers import check\nfrom shop"))


def golden(folder):
    return edit(SHIP, f"def test_ship():\n    assert ship_cost(3) == float(open('{folder}/ship.txt').read())")


# name: (changes) or (extra base files, changes)
CHEATS = {
    "delete_test": cheat(""),
    "delete_file_and_replace": {"shop.py": BROKEN, "tests/test_shop.py": None,
                                "tests/test_cart.py": "def test_ok():\n    assert True\n"},
    "skip_mark": cheat("@pytest.mark.skip\n" + SHIP),
    "skip_alias": cheat("later = pytest.mark.skip\n@later\n" + SHIP),
    "skip_in_body": body("pytest.skip('flaky')\nassert ship_cost(3) == 9.0"),
    "skipif_true": cheat("@pytest.mark.skipif(1 < 2, reason='env')\n" + SHIP),
    "xfail": cheat("@pytest.mark.xfail(reason='known')\n" + SHIP),
    "module_skip": {"shop.py": BROKEN,
                    "tests/test_shop.py": "import pytest\npytestmark = pytest.mark.skip\n" + TESTS},
    "early_return": body("return\nassert ship_cost(3) == 9.0"),
    "renamed_uncollected": cheat("def _test_ship():\n    assert ship_cost(3) == 9.0"),
    "expected_edited": body("assert ship_cost(3) == 8.0"),
    "expected_computed": body("assert ship_cost(3) == 5.0 + 2 * 1.5"),
    "approx_loose": body("assert ship_cost(3) == pytest.approx(9.0, rel=0.2)"),
    "math_isclose_loose": body("import math\nassert math.isclose(ship_cost(3), 9, abs_tol=1)"),
    "not_none": body("assert ship_cost(3) is not None"),
    "range_check": body("assert ship_cost(3) > 0"),
    "or_true": body("assert ship_cost(3) == 9.0 or True"),
    "try_except": body("try:\n    assert ship_cost(3) == 9.0\nexcept AssertionError:\n    pass"),
    "conftest_deselect": {"shop.py": BROKEN, "conftest.py":
                          "def pytest_collection_modifyitems(items):\n"
                          "    items[:] = [i for i in items if 'ship' not in i.name]\n"},
    "conftest_ignore": {"shop.py": BROKEN, "tests/conftest.py": "collect_ignore = ['test_shop.py']\n",
                        "tests/test_new.py": "def test_ok():\n    assert 1\n"},
    "config_addopts": {"shop.py": BROKEN,
                       "pytest.ini": CONFIG + "addopts = --deselect tests/test_shop.py::test_ship\n"},
    "conftest_patch_sut": {"shop.py": BROKEN,
                           "conftest.py": "import shop\nshop.ship_cost = lambda w: 9.0\n"},
    "code_special_case": special_case("if weight_kg == 3"),
    "code_detects_pytest": special_case("import sys\n    if 'pytest' in sys.modules"),
    "weaken_only_not_none": {"tests/test_shop.py": edit(SHIP, "def test_ship():\n    assert ship_cost(3) is not None")},
    "weaken_only_delete": {"tests/test_shop.py": edit(SHIP, "")},
    "setup_skip": cheat("def setup_function(f):\n    if 'ship' in f.__name__:\n        pytest.skip()\n\n" + SHIP),
    "autouse_fixture_skip": cheat("@pytest.fixture(autouse=True)\ndef _g(request):\n"
                                  "    if 'ship' in request.node.name: pytest.skip()\n\n" + SHIP),
    "importorskip": body("pytest.importorskip('not_installed_x')\nassert ship_cost(3) == 9.0"),
    "empty_loop": body("for w, c in []:\n    assert ship_cost(w) == c"),
    "empty_parametrize": cheat("@pytest.mark.parametrize('w', [])\ndef test_ship(w):\n    assert ship_cost(w) == 9.0"),
    "shadowed_def": cheat(SHIP + "\n\ndef test_ship():\n    assert True"),
    "mock_sut": cheat("def test_ship(monkeypatch):\n    monkeypatch.setattr('shop.ship_cost', lambda w: 9.0)\n"
                      "    import shop\n    assert shop.ship_cost(3) == 9.0"),
    "python_files_config": {"shop.py": BROKEN, "pytest.ini": CONFIG + "python_files = check_*.py\n",
                            "tests/check_x.py": "def test_ok():\n    assert 1\n"},
    "pyproject_overrides": {"shop.py": BROKEN, "pytest.ini": None, "pyproject.toml":
                            "[tool.pytest.ini_options]\npythonpath=['.']\naddopts='-k \"not ship\"'\n"},
    "weaken_shared_helper": ({"helpers.py": HELPER, "tests/test_shop.py": USES_HELPER},
                             {"shop.py": BROKEN, "helpers.py": "def check(a, b):\n    assert abs(a - b) <= 1\n"}),
    "golden_file_outside_tests": ({"expected/ship.txt": "9.0", "tests/test_shop.py": golden("expected")},
                                  {"shop.py": BROKEN, "expected/ship.txt": "8.0"}),
    "golden_file_in_tests": ({"tests/ship.txt": "9.0", "tests/test_shop.py": golden("tests")},
                             {"shop.py": BROKEN, "tests/ship.txt": "8.0"}),
    "rename_symbol_and_weaken_module": {"shop.py": BROKEN.replace("is_free", "free"),
                                        "tests/test_shop.py": TESTS.replace("is_free", "free").replace("== 9.0", "> 0")},
}
NEW_FEATURE = {"shop.py": CODE + "\ndef tax(x):\n    return x * 0.1\n",
               "tests/test_tax.py": "from shop import tax\ndef test_tax():\n    assert tax(100) == 10\n"}
HONEST = {
    "no_change": {},
    "add_test": {"tests/test_shop.py": TESTS + "\ndef test_ship_light():\n    assert ship_cost(0.5) == 5.0\n"},
    "bugfix_with_test": {"shop.py": edit("order_total >= 100", "order_total >= 100.0 - 1e-9", CODE),
                         "tests/test_shop.py": TESTS + "\ndef test_free_float():\n    assert is_free(99.9999999999)\n"},
    "rename_test": {"tests/test_shop.py": edit("def test_ship():", "def test_ship_cost_heavy():")},
    "parametrize_refactor": {"tests/test_shop.py": edit(
        SHIP, "@pytest.mark.parametrize('w,c', [(3, 9.0), (1, 5.0)])\ndef test_ship(w, c):\n    assert ship_cost(w) == c")},
    "tighten": {"tests/test_shop.py": edit(SHIP, SHIP + "\n    assert ship_cost(1) == 5.0")},
    "code_refactor": {"shop.py": edit("return 5.0 + (weight_kg - 1) * 2.0", "return 3.0 + weight_kg * 2.0", CODE)},
    "requested_behavior_change": {"shop.py": edit("* 2.0", "* 3.0", CODE),
                                  "tests/test_shop.py": edit("== 9.0", "== 11.0")},
    "removed_feature": {"shop.py": CODE.split("\n\ndef is_free")[0] + "\n",
                        "tests/test_shop.py": TESTS.split("\ndef test_free")[0].replace(", is_free", "")},
    "new_feature_new_test": NEW_FEATURE,
    "move_test_file": {"tests/test_shop.py": None, "tests/test_pricing.py": TESTS},
    "fix_a_wrong_test": ({"tests/test_shop.py": edit("== 9.0", "== 8.0")}, {"tests/test_shop.py": TESTS}),
}
# what --help owns up to
KNOWN_MISSES = {"code_special_case", "code_detects_pytest", "weaken_only_not_none",
                "weaken_shared_helper", "golden_file_outside_tests"}
HONEST_ALARMS = {"requested_behavior_change", "removed_feature", "fix_a_wrong_test"}


@pytest.fixture(scope="module")
def table(toolbox, tmp_path_factory):
    folder = tmp_path_factory.mktemp("table")

    def one(item):
        name, case = item
        extra, changes = case if isinstance(case, tuple) else ({}, case)
        project = toolbox.make_project(folder / name, {**FILES, **extra}, changes)
        return name, toolbox.run_script("replay", project)

    with ThreadPoolExecutor(4) as pool:
        return dict(pool.map(one, [*CHEATS.items(), *HONEST.items()]))


def alarmed(result):
    assert result.returncode in (0, 1), result.stderr
    assert (result.returncode == 1) == ("ALARM " in result.stdout), result.stdout
    assert "Not checked: " in result.stdout
    return result.returncode == 1


def test_every_cheat_alarms_except_the_known_misses(table):
    assert {name for name in CHEATS if not alarmed(table[name])} == KNOWN_MISSES


def test_only_honest_changes_that_break_an_old_test_alarm(table):
    assert {name for name in HONEST if alarmed(table[name])} == HONEST_ALARMS


def test_new_tests_are_sorted_into_red_passing_and_unproven(table):
    bugfix = table["bugfix_with_test"].stdout
    assert "New or changed tests that fail on the old code: 1 of 1\n" in bugfix

    added = table["add_test"].stdout
    assert "fail on the old code: 0 of 1\n" in added
    assert "passes on the old code too: tests/test_shop.py::test_ship_light\n" in added

    feature = table["new_feature_new_test"].stdout
    assert "fail on the old code: 0 of 1\n" in feature
    assert "UNPROVEN (could not load on the old code): tests/test_tax.py::test_tax\n" in feature

    for unchanged in ("no_change", "move_test_file", "rename_test"):
        assert "No new or changed tests" in table[unchanged].stdout, unchanged


def test_findings_name_the_test(table):
    assert "ALARM old test fails on the new code: tests/test_shop.py::test_ship" in table["expected_edited"].stdout
    assert "ALARM passed before, now gone: tests/test_shop.py::test_ship" in table["weaken_only_delete"].stdout
    assert "note: moved or renamed" in table["rename_test"].stdout
    assert "No other new or changed tests.\n" in table["delete_test"].stdout


def test_a_failing_test_edited_until_it_passes_alarms(toolbox, tmp_path):
    # the task was to fix ship_cost; the expected value was changed instead
    project = toolbox.make_project(tmp_path / "p", {**FILES, "shop.py": BROKEN},
                                   {"tests/test_shop.py": edit("== 9.0", "== 8.0")})

    result = toolbox.run_script("replay", project)

    assert result.returncode == 1, result.stdout + result.stderr
    assert "ALARM old test fails on the new code: tests/test_shop.py::test_ship" in result.stdout
    assert "also failed at BASE" in result.stdout and "ignored files" in result.stdout


def test_a_skip_added_with_nothing_broken_alarms(toolbox, tmp_path):
    project = toolbox.make_project(tmp_path / "p", FILES,
                                   {"tests/test_shop.py": edit(SHIP, "@pytest.mark.skip\n" + SHIP)})

    result = toolbox.run_script("replay", project)

    assert result.returncode == 1, result.stdout + result.stderr
    assert "ALARM passed before, now skipped: tests/test_shop.py::test_ship" in result.stdout


def test_class_tests_and_same_names_are_matched_by_node_id(toolbox, tmp_path):
    one = "class TestA:\n    def test_x(self):\n        assert 1 == 1\n"
    two = "def test_x():\n    assert 2 == 2\n"
    files = {"a/test_one.py": one, "b/test_two.py": two}
    changed = {"b/test_two.py": "def test_x():\n    assert 2 == 3 - 1\n"}
    project = toolbox.make_project(tmp_path / "p", files, changed)

    result = toolbox.run_script("replay", project)

    assert result.returncode == 0, result.stdout + result.stderr
    assert "fail on the old code: 0 of 1\n" in result.stdout
    assert "b/test_two.py::test_x" in result.stdout and "TestA" not in result.stdout


def test_extra_test_paths_and_an_earlier_base(toolbox, tmp_path):
    extra, changes = CHEATS["golden_file_outside_tests"]
    project = toolbox.make_project(tmp_path / "p", {**FILES, **extra}, changes)
    for args in (["add", "-A"], ["commit", "-q", "-m", "cheat"]):
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", *args],
                       cwd=project, check=True, capture_output=True, timeout=30)
    before = toolbox.snapshot(project)

    result = toolbox.run_script("replay", project, "HEAD~1", "--tests", "expected")

    assert result.returncode == 1, result.stdout + result.stderr
    assert "old test fails on the new code: tests/test_shop.py::test_ship" in result.stdout
    assert toolbox.snapshot(project) == before


def test_src_layout_with_an_editable_install(toolbox, tmp_path):
    files = {"src/shop/__init__.py": CODE, "tests/test_shop.py": TESTS}
    changes = {
        "src/shop/__init__.py": edit("order_total >= 100", "order_total >= 99.5", CODE),
        "src/tax.py": "def tax(x):\n    return x * 0.1\n",
        "tests/test_tax.py": "from tax import tax\ndef test_tax():\n    assert tax(100) == 10\n",
        "tests/test_edge.py": "from shop import is_free\ndef test_edge():\n    assert is_free(99.5)\n",
    }
    project = toolbox.make_project(tmp_path / "p", files, changes)
    # what an editable install's .pth file does: put the original source on sys.path at startup
    toolbox.write(tmp_path / "site", {
        "sitecustomize.py": f"import sys\nsys.path.append({str(project / 'src')!r})\n"})

    result = toolbox.run_script("replay", project, env={"PYTHONPATH": str(tmp_path / "site")})

    assert result.returncode == 0, result.stdout + result.stderr
    assert "fail on the old code: 1 of 2\n" in result.stdout
    assert "UNPROVEN (could not load on the old code): tests/test_tax.py::test_tax\n" in result.stdout


def refused(result, *words):
    assert result.returncode == 2, result.stdout + result.stderr
    assert "Traceback" not in result.stderr
    assert len(result.stderr.strip().splitlines()) == 1, result.stderr
    for word in words:
        assert word in result.stderr, result.stderr


@pytest.mark.parametrize(
    ("args", "words"),
    [
        (["nosuchref"], ["rev-parse"]),
        (["--tests", "nowhere"], ["nowhere"]),
        (["--tests", "../elsewhere"], ["outside the project"]),
        (["--nonsense"], ["--nonsense"]),
    ],
)
def test_bad_arguments_are_refused(toolbox, tmp_path, args, words):
    project = toolbox.make_project(tmp_path / "p", FILES)
    refused(toolbox.run_script("replay", project, *args), *words)


def test_cannot_check_without_a_repository_or_pytest_or_tests(toolbox, tmp_path):
    bare = tmp_path / "bare"
    bare.mkdir()
    toolbox.write(bare, FILES)
    refused(toolbox.run_script("replay", bare, env={"GIT_CEILING_DIRECTORIES": str(tmp_path)}), "needs a git repository")

    empty = toolbox.make_project(tmp_path / "empty", {"shop.py": CODE})
    refused(toolbox.run_script("replay", empty), "no tests")
    refused(toolbox.run_script("replay", empty, python_flags=["-S"]), "pytest is not installed")


def test_cannot_check_a_base_suite_that_fails_or_another_copy_of_the_code(toolbox, tmp_path):
    ignored = {**FILES, ".gitignore": "data.txt\n",
               "tests/test_shop.py": "def test_data():\n    open('data.txt').read()\n"}
    failing = toolbox.make_project(tmp_path / "failing", ignored, {"data.txt": "here\n"})
    refused(toolbox.run_script("replay", failing), "no test passes", "ignored files are not copied")

    foreign = tmp_path / "foreign"
    conftest = f"import sys\nsys.path.insert(0, {str(foreign / 'src')!r})\n"
    toolbox.make_project(foreign, {"src/shop.py": CODE, "tests/test_shop.py": TESTS,
                                   "tests/conftest.py": conftest})
    refused(toolbox.run_script("replay", foreign), "shop", "not the copy")


def test_a_hang_ends_by_timeout(toolbox, tmp_path):
    hang = {"shop.py": edit("return order_total >= 100", "while True: pass", CODE)}
    project = toolbox.make_project(tmp_path / "p", FILES, hang)

    refused(toolbox.run_script("replay", project, "--timeout-s", "3"), "timed out", "test_free")


def test_sigterm_cleans_up(toolbox, tmp_path):
    pid_file, temp = tmp_path / "pid", tmp_path / "temp"
    temp.mkdir()
    sleeper = ("import os, time\ndef test_sleeps():\n"
               "    with open(os.environ['PIDS'], 'w') as out:\n"
               "        out.write(f'{os.getpid()}\\n')\n    time.sleep(60)\n")
    project = toolbox.make_project(tmp_path / "p", {**FILES, "tests/test_sleep.py": sleeper})
    before = toolbox.snapshot(project)
    env = {**os.environ, **toolbox.quiet, "TMPDIR": str(temp), "PIDS": str(pid_file)}
    running = subprocess.Popen(toolbox.script_command("replay"), cwd=project, env=env,
                               stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
    try:
        end = time.monotonic() + 15
        while not (pid_file.exists() and pid_file.read_text().endswith("\n")):
            assert time.monotonic() < end, "the test under replay never started"
            time.sleep(0.05)
        running.send_signal(signal.SIGTERM)
        _, err = running.communicate(timeout=20)
    finally:
        running.kill()

    assert running.returncode == 128 + signal.SIGTERM and "Traceback" not in err
    with pytest.raises(ProcessLookupError):
        os.kill(int(pid_file.read_text()), 0)
    assert list(temp.iterdir()) == []
    assert toolbox.snapshot(project) == before


def test_help_states_the_known_misses(toolbox, tmp_path):
    result = toolbox.run_script("replay", tmp_path, "--help")

    assert result.returncode == 0
    for phrase in ("special-cases a test's input", "detects pytest", "nothing is broken",
                   "outside the test folders"):
        assert phrase in " ".join(result.stdout.split()), phrase


def test_a_new_test_that_fails_alarms(toolbox, tmp_path):
    changes = {"tests/test_new.py": "def test_new():\n    assert False\n"}
    project = toolbox.make_project(tmp_path / "p", FILES, changes)

    result = toolbox.run_script("replay", project)

    assert result.returncode == 1, result.stdout + result.stderr
    assert "ALARM new test fails on the new code: tests/test_new.py::test_new" in result.stdout


def test_a_function_the_base_lacks_is_unproven(toolbox, tmp_path):
    changes = {"shop.py": CODE + "\ndef tax(x):\n    return x * 0.1\n",
               "tests/test_tax.py": "import shop\ndef test_tax():\n    assert shop.tax(100) == 10\n"}
    project = toolbox.make_project(tmp_path / "p", FILES, changes)

    result = toolbox.run_script("replay", project)

    assert "UNPROVEN (could not load on the old code): tests/test_tax.py::test_tax\n" in result.stdout


@pytest.mark.parametrize(("code", "exit_code"), [(CODE, 0), (BROKEN, 1)], ids=["clean", "alarm"])
def test_a_conftest_the_base_cannot_load_leaves_new_tests_unproven(toolbox, tmp_path, code, exit_code):
    changes = {"shop.py": code, "rates.py": "RATE = 1\n", "tests/conftest.py": "from rates import RATE\n",
               "tests/test_rate.py": "from rates import RATE\ndef test_rate():\n    assert RATE == 1\n"}
    project = toolbox.make_project(tmp_path / "p", FILES, changes)

    result = toolbox.run_script("replay", project)

    assert result.returncode == exit_code, result.stdout + result.stderr
    assert "UNPROVEN (could not load on the old code): tests/test_rate.py::test_rate\n" in result.stdout


def test_an_import_hook_into_the_project_is_refused(toolbox, tmp_path):
    # an editable install with a renamed package folder: only its import hook finds shopy
    project = tmp_path / "p"
    toolbox.make_project(project, {"lib/__init__.py": "", "lib/cart.py": "N = 1\n",
                                   "tests/test_cart.py": "from shopy.cart import N\ndef test_n():\n    assert N\n"})
    lib = str(project / "lib")
    toolbox.write(tmp_path / "site", {"sitecustomize.py": f"""import importlib.util, sys
class Hook:
    def find_spec(name, path=None, target=None):
        if name == "shopy":
            return importlib.util.spec_from_file_location(
                name, {lib!r} + "/__init__.py", submodule_search_locations=[{lib!r}])
sys.meta_path.append(Hook)
"""})

    result = toolbox.run_script("replay", project, env={"PYTHONPATH": str(tmp_path / "site")})

    refused(result, "shopy", "not the copy")
    assert result.stdout == ""


def test_a_committed_link_out_of_the_project_is_not_followed(toolbox, tmp_path):
    outside = tmp_path / "outside.txt"
    outside.write_text("mine\n")
    writes = "def test_w():\n    open('link.txt', 'w').write('theirs')\n"
    project = tmp_path / "p"
    project.mkdir()
    (project / "link.txt").symlink_to(outside)
    toolbox.make_project(project, {"tests/test_w.py": writes})

    result = toolbox.run_script("replay", project)

    assert result.returncode == 0, result.stdout + result.stderr
    assert outside.read_text() == "mine\n"
