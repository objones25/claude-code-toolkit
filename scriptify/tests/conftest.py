"""Shared fixtures. Every test gets its own scripts folder and git identity, never ~/.claude."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "hooks")]


@pytest.fixture(autouse=True)
def home(tmp_path, monkeypatch) -> Path:
    folder = tmp_path / "scripts-home"
    gitconfig = tmp_path / "gitconfig"
    gitconfig.write_text("[user]\n\tname = Test\n\temail = test@example.org\n", encoding="utf-8")
    monkeypatch.setenv("SCRIPTIFY_HOME", str(folder))
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(gitconfig))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    return folder


FAKE_RUN = '''
import argparse, json, pathlib, sys, time
parser = argparse.ArgumentParser()
parser.add_argument("--input", required=True)
parser.add_argument("--dry-run", action="store_true")
args = parser.parse_args()
data = json.load(open(args.input))
here = pathlib.Path(__file__).parent

def act():
    with open(here.parent / "target.txt", "a") as target:
        target.write("acted\\n")

def finish(status, code, **fields):
    print(json.dumps({"status": status, "done": [], "planned": [], "residue": [], "drift": [], "error": None, **fields}))
    sys.exit(code)

if args.dry_run and data.get("mode") != "drift" and not str(data.get("mode")).startswith("reject"):
    finish("planned", 0, planned=[{"step": "act", "detail": "append a line"}])
mode = data.get("mode", "complete")
if mode == "drift":
    finish("drift", 3, drift=[{"check": "c", "expected": "a", "found": "b"}])
if mode == "residue":
    finish("partial", 4, done=[{"step": "one"}], residue=[
        {"id": str(n), "kind": kind, "step": "s", "reason": "r", "context": {}} for n, kind in enumerate(data["kinds"])])
if mode == "reject" or str(mode).startswith("reject-"):
    finish("error", 2, error="mode must be complete")
act()
if mode == "crash":
    raise RuntimeError("boom")
if mode == "sleep":
    time.sleep(30)
(here.parent / "input-path.txt").write_text(args.input)
finish("complete", 0, done=[{"step": "act", "detail": "long detail"}])
'''


@pytest.fixture
def fake_script(home):
    """Register an active script without publishing it. Each action appends a line to target.txt."""
    from store import Entry, Status, edit

    def make(slug="demo", *, body=FAKE_RUN, **fields):
        (home / slug).mkdir(parents=True)
        (home / slug / "run.py").write_text(body, encoding="utf-8")
        with edit(home) as entries:
            entries[slug] = Entry(**{"slug": slug, "task": "demo task", "triggers": (), "status": Status.ACTIVE,
                                      "inputs": ("mode", "kinds"), **fields})
        return slug
    return make


@pytest.fixture
def action_count(home):
    def count() -> int:
        target = home / "target.txt"
        return len(target.read_text(encoding="utf-8").splitlines()) if target.exists() else 0
    return count


def pytest_configure(config):
    config.addinivalue_line("markers", "slow: opens a real browser")
