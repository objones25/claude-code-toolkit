from __future__ import annotations

import io
import json

import load_warning
import pytest


@pytest.mark.parametrize("load", [3.3, 14.0, 28.0])
def test_silent_up_to_twice_the_cores(load):
    assert load_warning.warning(load, 14) is None


@pytest.mark.parametrize("load", [28.1, 58.57, 189.74])
def test_warns_above_twice_the_cores(load):
    text = load_warning.warning(load, 14)
    assert text is not None
    assert f"{load:.0f} on 14 cores" in text
    assert "under 14" in text
    assert "without a browser" in text and "under a minute" in text and "without waiting" in text


@pytest.mark.parametrize("event_name", ["PostToolUse", "PostToolUseFailure"])
def test_overload_reaches_claude_and_the_user(event_name, monkeypatch, capsys):
    monkeypatch.setattr(load_warning.os, "getloadavg", lambda: (58.57, 46.67, 32.23))
    monkeypatch.setattr(load_warning.os, "cpu_count", lambda: 14)
    monkeypatch.setattr("sys.stdin", io.StringIO(json.dumps({"hook_event_name": event_name})))
    assert load_warning.main() == 0
    out = json.loads(capsys.readouterr().out)
    assert out["hookSpecificOutput"]["hookEventName"] == event_name
    assert "Don't start" in out["hookSpecificOutput"]["additionalContext"]
    assert "59 on 14" in out["systemMessage"]


def test_silent_when_the_load_cannot_be_read(monkeypatch, capsys):
    def unavailable():
        raise OSError
    monkeypatch.setattr(load_warning.os, "getloadavg", unavailable)
    monkeypatch.setattr("sys.stdin", io.StringIO("{}"))
    assert load_warning.main() == 0
    assert capsys.readouterr().out == ""
