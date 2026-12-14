from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import publish
import pytest
import store
from registry import find
from store import Entry, Status

SCRIPT = Path(store.__file__).with_name("registry.py")


def entry(slug, task, *triggers, status=Status.ACTIVE):
    return Entry(slug, task, triggers, status)


@pytest.fixture
def cli(home):
    def call(*args, stdin=""):
        return subprocess.run([sys.executable, str(SCRIPT), *args], input=stdin, capture_output=True, text=True,
                              timeout=60, check=False)
    return call


def slugs(entries, text):
    return [found.slug for found in find(entries, text)]


def test_find_ranks_more_shared_words_first():
    entries = [entry("a", "export contacts"), entry("b", "export section grades")]
    assert slugs(entries, "export the section grades") == ["b", "a"]


def test_find_includes_candidates_and_excludes_retired():
    entries = [entry("a", "rename scans", status=Status.CANDIDATE), entry("b", "rename scans", status=Status.RETIRED),
               entry("c", "rename scans", status=Status.STALE)]
    assert slugs(entries, "rename scans") == ["a", "c"]


def test_find_ignores_case_punctuation_and_stop_words():
    entries = [entry("a", "export grades"), entry("b", "clean the contacts")]
    assert slugs(entries, "Export the GRADES!") == ["a"]


def test_find_matches_triggers_slug_words_and_plurals():
    entries = [entry("weekly-report", "summarise", "monday summary"), entry("x", "fill reimbursement form")]
    assert slugs(entries, "the Monday thing") == ["weekly-report"]
    assert slugs(entries, "weekly") == ["weekly-report"]
    assert slugs(entries, "reimbursement forms") == ["x"]


def test_find_with_no_match_prints_an_empty_list(cli, fake_script):
    fake_script()
    done = cli("find", "bake bread")
    assert (done.returncode, json.loads(done.stdout)) == (0, [])


def test_find_prints_what_the_agent_needs(cli, fake_script):
    fake_script(side_effects=("submits form",))
    assert json.loads(cli("find", "demo").stdout) == [
        {"slug": "demo", "task": "demo task", "status": "active", "inputs": ["mode", "kinds"],
         "side_effects": ["submits form"]}]


def test_run_reads_input_from_stdin(cli, fake_script):
    fake_script()
    done = cli("run", "demo", "--input", "-", stdin='{"mode": "complete"}')
    assert (done.returncode, json.loads(done.stdout)) == (0, {"status": "complete", "done": 1})


def test_run_reads_input_from_a_file(cli, fake_script, tmp_path):
    fake_script()
    (tmp_path / "in.json").write_text('{"mode": "drift"}', encoding="utf-8")
    assert cli("run", "demo", "--input", str(tmp_path / "in.json")).returncode == 3


@pytest.mark.parametrize("text", ["{", "[1]", ""])
def test_run_rejects_input_that_is_not_an_object(cli, home, fake_script, text):
    fake_script()
    done = cli("run", "demo", "--input", "-", stdin=text)
    assert done.returncode == 2
    assert "JSON object" in done.stderr
    assert store.read_events(home, "demo") == []


def test_run_with_a_missing_input_file_is_bad_input(cli, fake_script):
    fake_script()
    done = cli("run", "demo", "--input", "/nope.json")
    assert done.returncode == 2
    assert "Traceback" not in done.stderr


@pytest.mark.parametrize(("mode", "code"), [("complete", 0), ("crash", 1), ("drift", 3), ("residue", 4)])
def test_run_passes_the_script_exit_code_through(cli, fake_script, mode, code):
    fake_script()
    assert cli("run", "demo", "--input", "-", stdin=json.dumps({"mode": mode, "kinds": ["k"]})).returncode == code


def test_refusal_exits_5_with_the_reason(cli):
    done = cli("run", "nope", "--input", "-", stdin="{}")
    assert (done.returncode, done.stdout) == (5, "")
    assert "nope" in done.stderr


def test_unreadable_registry_stops_every_command(cli, home):
    home.mkdir()
    (home / "registry.json").write_text("{", encoding="utf-8")
    for args, code in ((["find", "x"], 2), (["retire", "x"], 2), (["run", "x", "--input", "-"], 5)):
        done = cli(*args, stdin="{}")
        assert (done.returncode, "Traceback" in done.stderr) == (code, False)


def test_register_demands_a_side_effect_declaration(cli):
    done = cli("register", "demo", "--task", "x")
    assert done.returncode == 2
    assert "--side-effect" in done.stderr
    assert "--no-side-effects" in done.stderr


def test_register_rejects_both_side_effect_flags(cli):
    assert cli("register", "demo", "--task", "x", "--side-effect", "pays", "--no-side-effects").returncode == 2


def test_lifecycle_from_candidate_to_retired(cli, home):
    assert cli("candidate", "guests", "--task", "add guests", "--trigger", "guest list").returncode == 0
    assert cli("new", "guests").returncode == 0
    done = cli("register", "guests", "--side-effect", "writes a file", "--timeout-s", "30",
               "--input-name", "target", "--input-name", "lines")
    assert done.returncode == 0, done.stderr
    assert store.load(home)["guests"] == Entry(
        "guests", "add guests", ("guest list",), Status.ACTIVE, ("writes a file",), 30, ("target", "lines"))
    (home / "guests" / "tests" / "test_more.py").write_text("def test_more():\n    pass\n", encoding="utf-8")
    assert cli("save", "guests", "-m", "test: more").returncode == 0
    assert cli("retire", "guests").returncode == 0
    assert store.load(home)["guests"].status is Status.RETIRED


def test_failure_is_one_reason_on_stderr(cli):
    done = cli("save", "nope", "-m", "x")
    assert (done.returncode, done.stdout) == (2, "")
    assert done.stderr.strip() == "registry.py: no script named 'nope' in the registry"


def test_publish_errors_do_not_hide_a_bad_slug(cli):
    assert cli("new", "../x").returncode == 2
    assert publish.TEMPLATES.is_dir()


@pytest.mark.parametrize("value", ["0", "-5", "soon"])
def test_timeout_must_be_a_positive_number(cli, value):
    done = cli("register", "demo", "--task", "x", "--no-side-effects", f"--timeout-s={value}")
    assert done.returncode == 2
    assert "--timeout-s" in done.stderr
