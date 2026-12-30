"""Run from this folder: uv run --isolated --no-project --with pytest python -m pytest"""

import os
import time
from pathlib import Path

import pytest
import worker_smoke

ERROR = "service core:user:w: Uncaught TypeError: Incorrect type for map entry 'LIMIT'"


@pytest.fixture
def make_worker(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Worker folders, with an npx that runs each folder's own fake wrangler."""
    (tmp_path / "bin").mkdir()
    npx = tmp_path / "bin" / "npx"
    npx.write_text("#!/bin/sh\nexec sh ./fake.sh\n")
    npx.chmod(0o755)
    monkeypatch.setenv("PATH", f"{tmp_path / 'bin'}{os.pathsep}{os.environ['PATH']}")

    def make(name: str, script: str) -> str:
        folder = tmp_path / name
        folder.mkdir()
        (folder / "wrangler.toml").touch()
        (folder / "fake.sh").write_text(script)
        return str(folder)

    return make


def test_reports_each_worker_and_fails_when_one_does(make_worker, capsys):
    good = make_worker("good", "echo Ready on http://localhost:1\nexec sleep 30\n")
    bad = make_worker("bad", f'echo "{ERROR}"\necho "The Workers runtime failed to start."\n')

    assert worker_smoke.main([good, bad]) == 1

    out = capsys.readouterr().out
    assert "good: ready" in out
    assert "bad: FAILED" in out
    assert ERROR in out


def test_a_worker_that_exits_without_starting_fails(make_worker, capsys):
    assert worker_smoke.main([make_worker("w", "echo no wrangler here\nexit 1\n")]) == 1
    assert "no wrangler here" in capsys.readouterr().out


def test_a_silent_worker_times_out(make_worker, capsys):
    folder = make_worker("w", "exec sleep 30\n")

    assert worker_smoke.main(["--timeout-s", "0.3", folder]) == 1

    assert "not ready after 0.3 s" in capsys.readouterr().out


def test_stops_the_processes_the_worker_started(make_worker):
    folder = make_worker("w", "sleep 30 &\necho $! > child\necho Ready on x\nwait\n")

    assert worker_smoke.main([folder]) == 0

    child = int((Path(folder) / "child").read_text())
    deadline = time.monotonic() + 3
    while time.monotonic() < deadline:
        try:
            os.kill(child, 0)
        except ProcessLookupError:
            return
        time.sleep(0.05)
    pytest.fail("the child is still running")


def test_nothing_to_check_is_an_error(tmp_path: Path):
    assert worker_smoke.main([str(tmp_path)]) == 2
