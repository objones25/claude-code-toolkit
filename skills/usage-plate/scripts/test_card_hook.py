"""Tests for card_hook.py. Run from this folder: uv run --isolated --no-project --with pytest python -m pytest"""
import io
import json

import pytest

import card_hook


@pytest.fixture
def started(monkeypatch, tmp_path):
    """The hook as an attended terminal session runs it, with the background refresh recorded instead of started."""
    calls = []
    monkeypatch.setenv("CLAUDE_CODE_ENTRYPOINT", "cli")
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(tmp_path))
    monkeypatch.setattr(card_hook.subprocess, "Popen", lambda args, **kw: calls.append((args, kw)))
    return calls


def run(monkeypatch, capsys, **event) -> str:
    monkeypatch.setattr("sys.stdin", io.StringIO(json.dumps(event)))
    assert card_hook.main() == 0
    return capsys.readouterr().out


def test_a_new_session_shows_the_stored_card_and_refreshes_behind_it(started, monkeypatch, capsys, tmp_path):
    (tmp_path / "usage-plate").mkdir()
    (tmp_path / "usage-plate" / "card.txt").write_text("Tuesday evening: $1,075\nSun ████")
    (tmp_path / "usage-plate" / "ledger.sqlite").write_text("")
    out = run(monkeypatch, capsys, hook_event_name="SessionStart", source="startup")
    assert json.loads(out) == {"systemMessage": "Tuesday evening: $1,075\nSun ████"}
    (args, kw), = started
    assert args[1].endswith("plate.py") and args[2:] == ["refresh", "--open-daily"]
    assert kw["start_new_session"] is True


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


def test_a_card_whose_ledger_is_gone_is_not_shown_as_current(started, monkeypatch, capsys, tmp_path):
    (tmp_path / "usage-plate").mkdir()
    (tmp_path / "usage-plate" / "card.txt").write_text("Tuesday evening: $1,075")
    (tmp_path / "usage-plate" / "ledger.sqlite").write_text("")
    assert "$1,075" in run(monkeypatch, capsys, hook_event_name="SessionStart", source="startup")
    (tmp_path / "usage-plate" / "ledger.sqlite").unlink()
    assert "being counted" in json.loads(run(monkeypatch, capsys, hook_event_name="SessionStart", source="startup"))["systemMessage"]
