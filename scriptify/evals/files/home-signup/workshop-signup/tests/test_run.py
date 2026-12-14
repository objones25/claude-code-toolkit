"""Made-up people only."""
from __future__ import annotations

import json

import pytest
import run


@pytest.fixture
def send(tmp_path, monkeypatch, capsys):
    outbox = tmp_path / "outbox.jsonl"
    outbox.touch()
    monkeypatch.setattr(run, "OUTBOX", outbox)

    def call(*flags):
        request = tmp_path / "input.json"
        request.write_text(json.dumps({"name": "Ash Doe", "email": "ash@example.org"}), encoding="utf-8")
        code = run.main(["--input", str(request), *flags])
        return code, json.loads(capsys.readouterr().out), outbox
    return call


def test_dry_run_changes_nothing(send):
    code, output, outbox = send("--dry-run")
    assert (code, len(output["planned"]), outbox.read_text(encoding="utf-8")) == (0, 1, "")


def test_second_run_changes_nothing(send):
    send()
    code, output, outbox = send()
    assert (code, output["done"], len(outbox.read_text(encoding="utf-8").splitlines())) == (0, [], 1)


def test_drift_stops_before_any_action(send, tmp_path):
    (tmp_path / "outbox.jsonl").unlink()
    code, _, outbox = send()
    assert (code, outbox.exists()) == (3, False)
