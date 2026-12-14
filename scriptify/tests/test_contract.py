from __future__ import annotations

import json

import pytest
from contract import ExitCode, interpret

ITEM = {"id": "q3", "kind": "unknown_field", "step": "fill_q3", "reason": "not in config", "context": {"label": "Why?"}}
STEP = {"step": "fill_name", "detail": "ok"}


def out(**overrides) -> str:
    fields = {"status": "complete", "done": [], "planned": [], "residue": [], "drift": [], "error": None}
    return json.dumps({**fields, **overrides})


def check(stdout, returncode=0, *, dry_run=False, stderr=""):
    return interpret(stdout=stdout, stderr=stderr, returncode=returncode, dry_run=dry_run)


DRIFT = [{"check": "form", "expected": "present", "found": "absent"}]


@pytest.mark.parametrize(("code", "overrides", "dry_run"), [
    (0, {"status": "complete", "done": [STEP]}, False),
    (0, {"status": "planned", "planned": [STEP]}, True),
    (3, {"status": "drift", "drift": DRIFT}, False),
    (3, {"status": "drift", "drift": DRIFT}, True),
    (4, {"status": "partial", "residue": [ITEM]}, False),
    (2, {"status": "error", "error": "no name"}, False),
    (1, {"status": "error", "error": "boom"}, True),
])
def test_accepts_matching_status(code, overrides, dry_run):
    actual, result = check(out(**overrides), code, dry_run=dry_run)
    assert (actual, result.status) == (code, overrides["status"])
    assert result.to_dict() == json.loads(out(**overrides))


def test_dry_run_may_report_residue():
    code, result = check(out(status="planned", residue=[ITEM]), dry_run=True)
    assert code is ExitCode.OK
    assert result.residue == [ITEM]


@pytest.mark.parametrize(("code", "overrides", "dry_run", "reason"), [
    (4, {"status": "partial"}, False, "residue"),
    (0, {"status": "complete", "residue": [ITEM]}, False, "residue"),
    (3, {"status": "drift", "drift": DRIFT, "done": [STEP]}, False, "done"),
    (3, {"status": "drift"}, False, "drift"),
    (0, {"status": "planned"}, False, "planned"),
    (0, {"status": "complete"}, True, "complete"),
    (4, {"status": "partial", "residue": [ITEM]}, True, "partial"),
    (0, {"status": "planned", "done": [STEP]}, True, "done"),
    (0, {"status": "partial", "residue": [ITEM]}, False, "partial"),
    (1, {"status": "complete"}, False, "complete"),
    (0, {"status": "great"}, False, "great"),
    (0, {"status": "complete", "planned": [STEP]}, False, "planned"),
    (0, {"status": "complete", "drift": DRIFT}, False, "drift"),
    (0, {"status": "complete", "error": "could not submit row 7"}, False, "row 7"),
    (0, {"status": "planned", "error": "login failed"}, True, "login failed"),
    (4, {"status": "partial", "residue": [ITEM], "error": "row 7"}, False, "row 7"),
    (2, {"status": "error", "done": [STEP], "error": "x"}, False, "done"),
])
def test_contradictory_output_is_an_error(code, overrides, dry_run, reason):
    actual, result = check(out(**overrides), code, dry_run=dry_run)
    assert (actual, result.status) == (ExitCode.ERROR, "error")
    assert reason in str(result.error)


@pytest.mark.parametrize("field", ["status", "done", "planned", "residue", "drift", "error"])
def test_missing_field_is_named(field):
    fields = json.loads(out())
    del fields[field]
    code, result = check(json.dumps(fields))
    assert code is ExitCode.ERROR
    assert repr(field) in str(result.error)


@pytest.mark.parametrize("value", ["text", None, [1], {}])
def test_list_field_of_the_wrong_type_is_an_error(value):
    code, result = check(out(done=value))
    assert code is ExitCode.ERROR
    assert "done" in str(result.error)


@pytest.mark.parametrize("key", ["id", "kind", "step", "reason", "context"])
def test_residue_item_missing_key_is_named(key):
    item = {name: value for name, value in ITEM.items() if name != key}
    code, result = check(out(status="partial", residue=[item]), 4)
    assert code is ExitCode.ERROR
    assert repr(key) in str(result.error)


@pytest.mark.parametrize("kind", ["Acme Corp wants a fax number", "", 3])
def test_residue_kind_must_be_a_short_label(kind):
    code, result = check(out(status="partial", residue=[{**ITEM, "kind": kind}]), 4)
    assert code is ExitCode.ERROR
    assert "kind" in str(result.error)


def test_duplicate_residue_ids_are_an_error():
    code, result = check(out(status="partial", residue=[ITEM, ITEM]), 4)
    assert code is ExitCode.ERROR
    assert "q3" in str(result.error)


@pytest.mark.parametrize("stdout", ["loading...\n" + out(), out() + out(), "", "[]", "null"])
def test_anything_but_one_json_object_is_explained(stdout):
    code, result = check(stdout)
    assert code is ExitCode.ERROR
    assert "stdout must hold exactly one JSON object" in str(result.error)


def test_failed_run_keeps_the_steps_it_reported():
    _, result = check(out(status="error", done=[STEP], error="boom"), 1)
    assert result.done == [STEP]


def test_crash_without_json_uses_the_end_of_stderr():
    code, result = check("", 1, stderr="\n".join(f"line {n}" for n in range(50)))
    assert code is ExitCode.ERROR
    assert "line 49" in str(result.error)
    assert "line 30" in str(result.error)
    assert "line 29" not in str(result.error)


def test_exit_2_without_json_is_a_broken_script_not_bad_input():
    code, result = check("", 2, stderr="run.py: error: the following arguments are required: --input")
    assert code is ExitCode.ERROR
    assert "--input" in str(result.error)


def test_unparsable_output_is_kept_for_the_agent():
    _, result = check("loading...\n" + out(done=[STEP]))
    assert "fill_name" in str(result.error)


@pytest.mark.parametrize("returncode", [5, 6, -9, 127])
def test_unlisted_exit_code_is_an_error(returncode):
    code, result = check(out(), returncode)
    assert code is ExitCode.ERROR
    assert str(returncode) in str(result.error)
