"""Tests for this script. Use made-up values only, never a real person's data.

The three tests marked REQUIRED must exist and pass before a script with side effects can be registered.
Each new case the script learns gets a test here, with its sample under tests/fixtures/ when it is more than a line.
"""
from __future__ import annotations

import json

import pytest
import run

START = "# guest list\nAda\n"


@pytest.fixture
def target(tmp_path):
    path = tmp_path / "target.txt"
    path.write_text(START, encoding="utf-8")
    return path


@pytest.fixture
def call(tmp_path, capsys):
    def invoke(data, *flags):
        source = tmp_path / "input.json"
        source.write_text(json.dumps(data), encoding="utf-8")
        code = run.main(["--input", str(source), *flags])
        return code, json.loads(capsys.readouterr().out)
    return invoke


def test_dry_run_changes_nothing(call, target):  # REQUIRED
    code, output = call({"target": str(target), "lines": ["Grace"]}, "--dry-run")
    assert (code, output["planned"]) == (0, [{"step": "add_line", "detail": "Grace"}])
    assert target.read_text(encoding="utf-8") == START


def test_second_run_changes_nothing(call, target):  # REQUIRED
    data = {"target": str(target), "lines": ["Grace"]}
    assert call(data)[0] == 0
    after_first = target.read_text(encoding="utf-8")
    code, output = call(data)
    assert (code, output["done"]) == (0, [])
    assert target.read_text(encoding="utf-8") == after_first == f"{START}Grace\n"


def test_drift_stops_before_any_action(call, target):  # REQUIRED
    target.write_text("# renamed list\n", encoding="utf-8")
    code, output = call({"target": str(target), "lines": ["Grace"]})
    assert (code, output["drift"][0]["check"]) == (3, "target_header")
    assert target.read_text(encoding="utf-8") == "# renamed list\n"


def test_missing_value_is_residue_until_answered(call, target):
    data = {"target": str(target), "lines": [None]}
    code, output = call(data)
    assert (code, output["residue"][0]["id"]) == (4, "line-1")
    assert call({**data, "answers": {"line-1": "Alan"}})[0] == 0
    assert target.read_text(encoding="utf-8") == f"{START}Alan\n"


def test_bad_input_is_rejected(call):
    assert call({})[0] == 2
