"""Made-up contacts only."""
from __future__ import annotations

import csv
import json

import pytest
import run


@pytest.fixture
def clean(tmp_path, capsys):
    def call(phones, column="phone", **extra):
        source, output = tmp_path / "in.csv", tmp_path / "out.csv"
        source.write_text(f"name,{column}\n" + "".join(f"P{n},{phone}\n" for n, phone in enumerate(phones)), encoding="utf-8")
        request = tmp_path / "input.json"
        request.write_text(json.dumps({"source": str(source), "output": str(output), **extra}), encoding="utf-8")
        code = run.main(["--input", str(request)])
        rows = list(csv.DictReader(output.open(encoding="utf-8"))) if output.exists() else None
        return code, json.loads(capsys.readouterr().out), rows
    return call


@pytest.mark.parametrize("phone", ["(805) 555-0199", "805-555-0199"])
def test_known_formats(clean, phone):
    code, _, rows = clean([phone])
    assert (code, rows[0]["phone"]) == (0, "+18055550199")


def test_unknown_format_is_residue_until_answered(clean):
    code, output, _ = clean(["call the office"])
    assert (code, output["residue"][0]["id"]) == (4, "row-1")
    code, _, rows = clean(["call the office"], answers={"row-1": "+18055550123"})
    assert (code, rows[0]["phone"]) == (0, "+18055550123")


def test_missing_column_is_drift_and_writes_nothing(clean):
    code, output, rows = clean(["805-555-0199"], column="mobile")
    assert (code, output["drift"][0]["expected"], rows) == (3, "phone", None)
