"""Tests for card_hook.py. Run from this folder: uv run --isolated --no-project --with pytest python -m pytest"""
import io
import json
import time
from datetime import datetime, timedelta

import pytest

import card_hook
import ledger
import plate
from test_ledger import reply, write


@pytest.fixture
def started(monkeypatch, tmp_path):
    """The hook as an attended terminal session runs it, with the background refresh recorded instead of started."""
    calls = []
    monkeypatch.setenv("CLAUDE_CODE_ENTRYPOINT", "cli")
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(tmp_path))
    monkeypatch.setenv("NO_COLOR", "1")
    monkeypatch.setattr(card_hook.subprocess, "Popen", lambda args, **kw: calls.append((args, kw)))
    return calls


def counted(tmp_path, *, note: str = ""):
    """The state a finished refresh leaves: a ledger with one reply an hour ago, and the stored week."""
    home = tmp_path / "usage-plate"
    stamp = datetime.fromtimestamp(time.time() - 3600).astimezone().isoformat()
    write(tmp_path / "projects" / "p" / "s1.jsonl", reply("m1", ts=stamp))
    con = ledger.connect(home / "ledger.sqlite")
    ledger.update(con, tmp_path / "projects")
    con.close()
    (home / "week.json").write_text(json.dumps({"note": note}))
    return home


def run(monkeypatch, capsys, **event) -> str:
    monkeypatch.setattr("sys.stdin", io.StringIO(json.dumps(event)))
    assert card_hook.main() == 0
    return capsys.readouterr().out


def test_a_new_session_shows_the_ship_and_refreshes_behind_it(started, monkeypatch, capsys, tmp_path):
    counted(tmp_path, note="Kinds not labelled: x")
    text = json.loads(run(monkeypatch, capsys, hook_event_name="SessionStart", source="startup"))["systemMessage"]
    assert "Last 7 days: $" in text and "◥━" in text and "Kinds not labelled: x" in text
    (args, kw), = started
    assert args[1].endswith("plate.py") and args[2:] == ["refresh", "--open-daily"]
    assert kw["start_new_session"] is True


def test_only_the_first_session_of_a_day_gets_the_whole_ship(started, monkeypatch, capsys, tmp_path):
    home = counted(tmp_path)
    ships = []
    for _ in range(2):
        ships.append("◥━" in json.loads(run(monkeypatch, capsys, hook_event_name="SessionStart", source="startup"))["systemMessage"])
    (home / "ship-shown").write_text((datetime.now().date() - timedelta(days=1)).isoformat())
    ships.append("◥━" in json.loads(run(monkeypatch, capsys, hook_event_name="SessionStart", source="startup"))["systemMessage"])
    assert ships == [True, False, True]


def test_what_an_older_version_stored_does_not_reach_the_card(started, monkeypatch, capsys, tmp_path):
    home = counted(tmp_path)
    (home / "card.txt").write_text("an older layout")
    (home / "week.json").write_text(json.dumps({"headline": "an older layout", "days": [], "note": ""}))
    out = run(monkeypatch, capsys, hook_event_name="SessionStart", source="startup")
    assert "older layout" not in out and "Last 7 days: $" in out


def test_a_card_that_cannot_be_drawn_fails_loudly_but_still_refreshes(started, monkeypatch, capsys, tmp_path):
    counted(tmp_path)

    def broken(*args, **kw):
        raise ValueError("broken")
    monkeypatch.setattr(plate, "week", broken)
    with pytest.raises(ValueError, match="broken"):
        run(monkeypatch, capsys, hook_event_name="SessionStart", source="startup")
    assert len(started) == 1


def test_the_first_session_ever_says_the_count_has_started(started, monkeypatch, capsys):
    out = run(monkeypatch, capsys, hook_event_name="SessionStart", source="startup")
    assert "being counted" in json.loads(out)["systemMessage"]
    assert len(started) == 1


def test_clearing_or_resuming_shows_the_card_without_opening_the_page(started, monkeypatch, capsys):
    run(monkeypatch, capsys, hook_event_name="SessionStart", source="clear")
    assert started[0][0][2:] == ["refresh"]


def test_the_end_of_a_session_refreshes_and_says_nothing(started, monkeypatch, capsys):
    assert run(monkeypatch, capsys, hook_event_name="SessionEnd") == ""
    assert started[0][0][2:] == ["refresh"]


def test_a_scripted_run_gets_no_card_and_starts_nothing(started, monkeypatch, capsys):
    monkeypatch.setenv("CLAUDE_CODE_ENTRYPOINT", "sdk-cli")
    assert run(monkeypatch, capsys, hook_event_name="SessionStart", source="startup") == ""
    assert started == []


@pytest.mark.parametrize("missing", ["ledger.sqlite", "week.json"])
def test_an_unfinished_first_count_is_not_shown_as_the_week(started, monkeypatch, capsys, tmp_path, missing):
    (counted(tmp_path) / missing).unlink()
    assert "being counted" in json.loads(run(monkeypatch, capsys, hook_event_name="SessionStart", source="startup"))["systemMessage"]


def test_a_ledger_emptied_by_a_new_layout_is_not_shown_as_a_week_of_nothing(started, monkeypatch, capsys, tmp_path):
    con = ledger.connect(counted(tmp_path) / "ledger.sqlite")
    con.execute("pragma user_version = 999")
    con.close()
    assert "being counted" in run(monkeypatch, capsys, hook_event_name="SessionStart", source="startup")
