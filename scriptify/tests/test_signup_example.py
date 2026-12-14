"""The browser example, end to end: registered and run the way an agent would, against a local site."""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import store

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "examples" / "signup-form"
sys.path.append(str(EXAMPLE / "tests"))
from fake_site import serve

PERSON = {"name": "Robin Vale", "email": "robin@example.org"}
ANSWERED = {**PERSON, "answers": {"q1": "A friend"}}
INSTALL = "uvx --from playwright==1.65.2 playwright install chromium"

pytestmark = pytest.mark.slow


@pytest.fixture
def cli(home):
    def call(*args, data=None):
        return subprocess.run([sys.executable, str(ROOT / "scripts" / "registry.py"), *args], input=json.dumps(data),
                              capture_output=True, text=True, timeout=300, check=False)
    return call


def test_example_from_registration_to_drift(cli, home, tmp_path, monkeypatch):
    monkeypatch.setenv("SCRIPTIFY_PROFILES", str(tmp_path / "profiles"))
    with serve() as site:
        folder = home / "signup"
        shutil.copytree(EXAMPLE, folder, ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache"))
        config = folder / "config.yaml"
        config.write_text(config.read_text(encoding="utf-8").replace("http://127.0.0.1:8765", site.url), encoding="utf-8")

        registered = cli("register", "signup", "--task", "sign someone up for the workshop", "--input-name", "name",
                         "--input-name", "email", "--side-effect", "submits form")
        if "playwright install" in registered.stderr:
            pytest.skip(f"Chromium is not installed; run: {INSTALL}")
        assert registered.returncode == 0, registered.stderr

        def run(data, *flags):
            done = cli("run", "signup", "--input", "-", *flags, data=data)
            return done.returncode, json.loads(done.stdout) if done.stdout else {}

        code, plan = run(PERSON, "--dry-run")
        assert (code, plan["residue"][0]["id"]) == (0, "q1")
        assert run(ANSWERED)[0] == 5  # the answered input has no dry run of its own yet
        assert run(ANSWERED, "--dry-run")[0] == 0
        assert site.submissions == []

        assert run(ANSWERED)[0] == 0
        assert run(ANSWERED)[0] == 5
        run(ANSWERED, "--dry-run")
        assert run(ANSWERED) == (0, {"status": "complete", "done": 0})
        assert len(site.submissions) == 1

        site.email_field = "contact_email"
        assert run({**ANSWERED, "email": "ash@example.org"}, "--dry-run")[0] == 3
        assert len(site.submissions) == 1
        assert "robin@example.org" not in (folder / "runs.log").read_text(encoding="utf-8")
    assert store.load(home)["signup"].side_effects == ("submits form",)
