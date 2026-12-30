"""Tests for statusline.py. Run from this folder: uv run --isolated --no-project --with pytest python -m pytest"""
import io
import json

import statusline

EVENT = {"model": {"display_name": "Fable 5.2"}, "context_window": {"used_percentage": 23.4},
         "rate_limits": {"five_hour": {"used_percentage": 12, "resets_at": 5000}, "seven_day": {"used_percentage": 41.2, "resets_at": 9000}}}


def run(monkeypatch, capsys, tmp_path, event) -> str:
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(tmp_path))
    monkeypatch.setattr("sys.stdin", io.StringIO(json.dumps(event)))
    monkeypatch.setattr(statusline.time, "time", lambda: 1000.0)
    assert statusline.main() == 0
    return capsys.readouterr().out.strip()


def test_the_line_shows_the_limits_and_the_reading_is_kept_for_the_plate(monkeypatch, capsys, tmp_path):
    assert run(monkeypatch, capsys, tmp_path, EVENT) == "Fable 5.2 · week 41% · 5 h 12% · context 23%"
    assert json.loads((tmp_path / "usage-plate" / "limits.json").read_text()) == {**EVENT["rate_limits"], "read_at": 1000.0}


def test_before_the_first_reply_there_are_no_limits_and_the_last_reading_stays(monkeypatch, capsys, tmp_path):
    run(monkeypatch, capsys, tmp_path, EVENT)
    assert run(monkeypatch, capsys, tmp_path, {"model": {"display_name": "Fable 5.2"}}) == "Fable 5.2"
    assert json.loads((tmp_path / "usage-plate" / "limits.json").read_text())["seven_day"]["used_percentage"] == 41.2
