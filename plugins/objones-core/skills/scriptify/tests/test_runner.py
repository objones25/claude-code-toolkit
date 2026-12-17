from __future__ import annotations

import fcntl
import json
import signal
import subprocess
import sys
import time
from dataclasses import replace
from pathlib import Path

import pytest
import store
from conftest import FAKE_RUN
from contract import ExitCode
from runner import Refused, run
from store import EventKind, Status

SUBMITS = ("submits form",)


def kinds(home, slug="demo"):
    return [event.kind for event in store.read_events(home, slug)]


def test_complete_run_is_logged_and_summarised(home, fake_script):
    outcome = run(home, fake_script(), {}, dry_run=False)
    assert outcome.code is ExitCode.OK
    assert outcome.summary() == {"status": "complete", "done": 1}
    assert kinds(home) == [EventKind.START, EventKind.RUN]
    assert store.read_events(home, "demo")[-1].done_count == 1


def test_partial_summary_carries_the_residue(home, fake_script):
    summary = run(home, fake_script(), {"mode": "residue", "kinds": ["k"]}, dry_run=False).summary()
    assert (summary["status"], summary["done"], summary["residue"][0]["kind"]) == ("partial", 1, "k")


def test_index_is_refreshed_after_a_run(home, fake_script):
    run(home, fake_script(), {}, dry_run=False)
    assert "never" not in (home / "INDEX.md").read_text(encoding="utf-8")


def test_log_holds_no_input_values(home, fake_script):
    run(home, fake_script(inputs=("name",)), {"name": "Zelda-7731"}, dry_run=False)
    assert "Zelda-7731" not in (home / "demo" / "runs.log").read_text(encoding="utf-8")


def test_last_result_is_private_and_complete(home, fake_script):
    run(home, fake_script(), {}, dry_run=False)
    saved = home / "demo" / "last_result.json"
    assert saved.stat().st_mode & 0o777 == 0o600
    assert json.loads(saved.read_text(encoding="utf-8"))["done"] == [{"step": "act", "detail": "long detail"}]


def test_input_file_is_private(home, fake_script):
    body = ("import json, os, stat, sys\nmode = stat.S_IMODE(os.stat(sys.argv[2]).st_mode)\n"
            "print(json.dumps({'status': 'complete', 'done': [{'step': oct(mode)}], 'planned': [], 'residue': [],"
            " 'drift': [], 'error': None}))\n")
    assert run(home, fake_script(body=body), {}, dry_run=False).result.done == [{"step": "0o600"}]


def test_input_file_is_deleted_after_the_run(home, fake_script):
    run(home, fake_script(), {}, dry_run=False)
    assert not Path((home / "input-path.txt").read_text(encoding="utf-8")).exists()


@pytest.mark.parametrize("status", [Status.CANDIDATE, Status.STALE, Status.RETIRED])
def test_refuses_inactive_script(home, fake_script, status):
    with pytest.raises(Refused, match=status.value):
        run(home, fake_script(status=status), {}, dry_run=False)


def test_refuses_unknown_slug(home):
    with pytest.raises(Refused, match="nope"):
        run(home, "nope", {}, dry_run=False)


def test_refuses_without_uv(home, fake_script, monkeypatch):
    slug = fake_script()
    monkeypatch.setenv("PATH", "")
    with pytest.raises(Refused, match="uv"):
        run(home, slug, {}, dry_run=False)


def test_side_effects_need_a_dry_run(home, fake_script, action_count):
    with pytest.raises(Refused, match="dry run"):
        run(home, fake_script(side_effects=SUBMITS), {}, dry_run=False)
    assert action_count() == 0


def test_dry_run_permits_one_real_run(home, fake_script, action_count):
    slug = fake_script(side_effects=SUBMITS)
    assert run(home, slug, {}, dry_run=True).summary()["planned"] == [{"step": "act", "detail": "append a line"}]
    assert action_count() == 0
    assert run(home, slug, {}, dry_run=False).code is ExitCode.OK
    with pytest.raises(Refused, match="already used"):
        run(home, slug, {}, dry_run=False)
    assert action_count() == 1


def test_permit_matches_reordered_keys(home, fake_script):
    slug = fake_script(side_effects=SUBMITS, inputs=("a", "b"))
    run(home, slug, {"a": 1, "b": 2}, dry_run=True)
    assert run(home, slug, {"b": 2, "a": 1}, dry_run=False).code is ExitCode.OK


def test_permit_needs_the_same_input(home, fake_script, action_count):
    slug = fake_script(side_effects=SUBMITS, inputs=("a", "b"))
    run(home, slug, {"a": 1}, dry_run=True)
    with pytest.raises(Refused, match="dry run"):
        run(home, slug, {"a": 2}, dry_run=False)
    assert action_count() == 0


def test_permit_dies_when_a_helper_module_changes(home, fake_script):
    slug = fake_script(side_effects=SUBMITS)
    (home / slug / "helper.py").write_text("x = 1\n", encoding="utf-8")
    run(home, slug, {}, dry_run=True)
    (home / slug / "helper.py").write_text("x = 2\n", encoding="utf-8")
    with pytest.raises(Refused):
        run(home, slug, {}, dry_run=False)


def test_permit_survives_a_test_file_change(home, fake_script):
    slug = fake_script(side_effects=SUBMITS)
    run(home, slug, {}, dry_run=True)
    (home / slug / "tests").mkdir()
    (home / slug / "tests" / "test_run.py").write_text("", encoding="utf-8")
    assert run(home, slug, {}, dry_run=False).code is ExitCode.OK


def test_drifted_dry_run_gives_no_permit(home, fake_script):
    slug = fake_script(side_effects=SUBMITS)
    assert run(home, slug, {"mode": "drift"}, dry_run=True).code is ExitCode.DRIFT
    with pytest.raises(Refused):
        run(home, slug, {"mode": "drift"}, dry_run=False)


def test_expired_permit_says_so(home, fake_script):
    slug = fake_script(side_effects=SUBMITS)
    run(home, slug, {}, dry_run=True, clock=lambda: 1000.0)
    with pytest.raises(Refused, match="expired"):
        run(home, slug, {}, dry_run=False, clock=lambda: 4601.0)
    assert run(home, slug, {}, dry_run=False, clock=lambda: 4600.0).code is ExitCode.OK


def test_crash_uses_up_the_permit_and_warns(home, fake_script, action_count):
    slug = fake_script(side_effects=SUBMITS)
    run(home, slug, {"mode": "crash"}, dry_run=True)
    outcome = run(home, slug, {"mode": "crash"}, dry_run=False)
    assert outcome.code is ExitCode.ERROR
    assert "boom" in str(outcome.result.error)
    assert any("may already have happened" in note for note in outcome.notes)
    with pytest.raises(Refused):
        run(home, slug, {"mode": "crash"}, dry_run=False)
    assert action_count() == 1


def test_timeout_is_an_error_and_kills_the_script(home, fake_script):
    started = time.monotonic()
    outcome = run(home, fake_script(timeout_s=1), {"mode": "sleep"}, dry_run=False)
    assert outcome.code is ExitCode.ERROR
    assert "1 s" in str(outcome.result.error)
    assert time.monotonic() - started < 10
    assert subprocess.run(["pgrep", "-f", str(home / "demo" / "run.py")], check=False, capture_output=True).returncode == 1


def test_second_concurrent_run_is_refused(home, fake_script, action_count):
    slug = fake_script()
    with (home / slug / ".run.lock").open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        with pytest.raises(Refused, match="already running"):
            run(home, slug, {}, dry_run=False)
    assert action_count() == 0


def test_script_that_outlives_a_killed_runner_still_blocks_a_second_run(home, fake_script, action_count):
    slug = fake_script()
    code = ("import sys, pathlib; sys.path.insert(0, sys.argv[1]); import runner; "
            "runner.run(pathlib.Path(sys.argv[2]), 'demo', {'mode': 'sleep'}, dry_run=False)")
    scripts = str(Path(store.__file__).parent)
    process = subprocess.Popen([sys.executable, "-c", code, scripts, str(home)])
    try:
        deadline = time.monotonic() + 20
        while action_count() == 0 and time.monotonic() < deadline:
            time.sleep(0.02)
        process.send_signal(signal.SIGKILL)
        process.wait(timeout=5)
        with pytest.raises(Refused, match="already running"):
            run(home, slug, {}, dry_run=False)
    finally:
        subprocess.run(["pkill", "-9", "-f", str(home / "demo" / "run.py")], check=False)


def test_third_drift_marks_stale(home, fake_script):
    slug = fake_script()
    outcomes = [run(home, slug, {"mode": "drift"}, dry_run=False) for _ in range(3)]
    assert [len(outcome.notes) for outcome in outcomes] == [0, 0, 1]
    assert "stale" in outcomes[-1].notes[0]
    assert store.load(home)[slug].status is Status.STALE


def test_mostly_residue_marks_stale(home, fake_script):
    slug = fake_script()
    for _ in range(3):
        run(home, slug, {"mode": "residue", "kinds": ["a", "b"]}, dry_run=False)
    assert store.load(home)[slug].status is Status.STALE


def test_half_residue_stays_active(home, fake_script):
    slug = fake_script()
    for _ in range(3):
        run(home, slug, {"mode": "residue", "kinds": ["a"]}, dry_run=False)
    assert store.load(home)[slug].status is Status.ACTIVE


def test_repeated_residue_kind_is_a_patch_candidate(home, fake_script):
    slug = fake_script()
    data = {"mode": "residue", "kinds": ["k"]}
    assert run(home, slug, data, dry_run=False).patch_candidates == ()
    assert run(home, slug, data, dry_run=False).patch_candidates == ("k",)


def test_later_failed_dry_run_cancels_the_permit(home, fake_script, action_count):
    slug = fake_script(side_effects=SUBMITS)
    run(home, slug, {}, dry_run=True)
    earlier = store.read_events(home, slug)[-1]
    store.append_event(home, slug, replace(earlier, exit_code=3))
    with pytest.raises(Refused, match="latest dry run"):
        run(home, slug, {}, dry_run=False)
    assert action_count() == 0


def test_permit_from_the_future_is_refused(home, fake_script):
    slug = fake_script(side_effects=SUBMITS)
    run(home, slug, {}, dry_run=True, clock=lambda: 9000.0)
    with pytest.raises(Refused, match="clock"):
        run(home, slug, {}, dry_run=False, clock=lambda: 1000.0)


def test_refuses_when_the_script_file_is_missing(home, fake_script):
    slug = fake_script()
    (home / slug / "run.py").unlink()
    with pytest.raises(Refused, match=r"run\.py"):
        run(home, slug, {}, dry_run=False)


def test_unreadable_log_refuses_before_acting(home, fake_script, action_count):
    slug = fake_script()
    (home / slug / "runs.log").write_text("garbage\n", encoding="utf-8")
    with pytest.raises(Refused, match="line 1"):
        run(home, slug, {}, dry_run=False)
    assert action_count() == 0


def test_result_survives_a_registry_that_breaks_during_the_run(home, fake_script):
    body = FAKE_RUN.replace("act()\nif mode", '(here.parent / "registry.json").write_text("{")\nact()\nif mode')
    outcome = run(home, fake_script(body=body), {}, dry_run=False)
    assert (outcome.code, len(outcome.result.done)) == (ExitCode.OK, 1)
    assert any("could not be recorded" in note for note in outcome.notes)


def test_child_left_behind_does_not_hide_the_result(home, fake_script):
    body = FAKE_RUN.replace("act()\nif mode", 'import subprocess\nsubprocess.Popen(["sleep", "30"])\nact()\nif mode')
    slug = fake_script(body=body, timeout_s=5)
    started = time.monotonic()
    assert run(home, slug, {}, dry_run=False).code is ExitCode.OK
    assert run(home, slug, {}, dry_run=False).code is ExitCode.OK
    assert time.monotonic() - started < 4


def test_action_then_bad_input_warns(home, fake_script):
    body = FAKE_RUN.replace('if mode == "crash":', 'if mode == "late":\n    finish("error", 2, done=[{"step": "act"}], error="x")\nif mode == "crash":')
    slug = fake_script(body=body, side_effects=SUBMITS)
    run(home, slug, {"mode": "late"}, dry_run=True)
    outcome = run(home, slug, {"mode": "late"}, dry_run=False)
    assert outcome.code is ExitCode.ERROR
    assert any("may already have happened" in note for note in outcome.notes)


def test_relative_paths_mean_the_callers_folder(home, fake_script, tmp_path, monkeypatch):
    body = FAKE_RUN.replace("act()\nif mode", 'pathlib.Path("out.txt").write_text("x")\nact()\nif mode')
    monkeypatch.chdir(tmp_path)
    slug = fake_script(body=body)
    run(home, slug, {}, dry_run=False)
    assert (tmp_path / "out.txt").exists()
    assert not (home / slug / "out.txt").exists()


def test_active_virtual_environment_is_not_passed_on(home, fake_script, monkeypatch):
    monkeypatch.setenv("VIRTUAL_ENV", "/somewhere")
    body = FAKE_RUN.replace('detail": "long detail"', 'detail": __import__("os").environ.get("VIRTUAL_ENV", "unset")')
    assert run(home, fake_script(body=body), {}, dry_run=False).result.done[0]["detail"] != "/somewhere"


@pytest.mark.parametrize("stop", [signal.SIGTERM, signal.SIGHUP, signal.SIGINT])
def test_stopped_runner_cleans_up_and_reports(home, fake_script, action_count, stop):
    fake_script(side_effects=SUBMITS)
    run(home, "demo", {"mode": "sleep"}, dry_run=True)
    registry = Path(store.__file__).with_name("registry.py")
    process = subprocess.Popen([sys.executable, str(registry), "run", "demo", "--input", "-"], stdin=subprocess.PIPE,
                               stdout=subprocess.PIPE, text=True)
    assert process.stdin is not None
    assert process.stdout is not None
    process.stdin.write('{"mode": "sleep"}')
    process.stdin.close()
    deadline = time.monotonic() + 20
    while action_count() == 0 and time.monotonic() < deadline:
        time.sleep(0.02)
    process.send_signal(stop)
    output = json.loads(process.stdout.read())
    assert process.wait(timeout=5) == 1
    assert "stopped" in output["error"]
    assert "may already have happened" in output["notes"][0]
    assert store.read_events(home, "demo")[-1].kind is EventKind.RUN
    assert not list((home / "demo").glob(".input*"))
    assert subprocess.run(["pgrep", "-f", str(home / "demo" / "run.py")], check=False, capture_output=True).returncode == 1


def test_undeclared_input_is_refused_before_the_script_starts(home, fake_script, action_count):
    slug = fake_script(inputs=("email", "dietary"))
    with pytest.raises(Refused, match=r"'diet'.*takes: email, dietary"):
        run(home, slug, {"email": "a@example.org", "diet": "vegetarian"}, dry_run=False)
    assert action_count() == 0


def test_answers_need_no_declaration(home, fake_script):
    assert run(home, fake_script(inputs=()), {"answers": {"q1": "x"}}, dry_run=False).code is ExitCode.OK


def test_repeated_rejection_asks_for_a_patch_when_it_happens(home, fake_script):
    slug = fake_script()
    assert run(home, slug, {"mode": "reject-1"}, dry_run=True).notes == ()
    second = run(home, slug, {"mode": "reject-2"}, dry_run=True)
    assert second.patch_candidates == ("rejected_input",)
    assert "make it accept" in second.notes[0]


def test_accepted_input_does_not_mention_earlier_rejections(home, fake_script):
    slug = fake_script()
    for mode in ("reject-1", "reject-2"):
        run(home, slug, {"mode": mode}, dry_run=True)
    outcome = run(home, slug, {}, dry_run=False)
    assert (outcome.patch_candidates, outcome.notes) == ((), ())
