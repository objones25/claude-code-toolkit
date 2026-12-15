"""guard_common holds what the two test guards share."""
from __future__ import annotations

import guard_common
import pytest


@pytest.fixture(autouse=True)
def temporary_home(monkeypatch, tmp_path):
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.delenv("DIFF_GUARD_DIR", raising=False)


def test_load_diff_guard_finds_the_repo_copy():
    assert hasattr(guard_common.load_diff_guard(), "compare")


def test_load_diff_guard_is_none_when_absent(monkeypatch, tmp_path):
    monkeypatch.setenv("DIFF_GUARD_DIR", str(tmp_path))
    assert guard_common.load_diff_guard() is None


def test_load_diff_guard_is_none_when_it_cannot_be_imported(monkeypatch, tmp_path):
    (tmp_path / "diff_guard.py").write_text("raise RuntimeError('broken')\n")
    monkeypatch.setenv("DIFF_GUARD_DIR", str(tmp_path))
    assert guard_common.load_diff_guard() is None


def test_once_per_session():
    assert guard_common.once_per_session("h", "s", "x")
    assert not guard_common.once_per_session("h", "s", "x")
    assert guard_common.once_per_session("h", "s", "y")
    assert guard_common.once_per_session("h", "other", "x")
