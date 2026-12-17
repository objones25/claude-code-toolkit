"""Tests for the network guard and the directory markers in assets/conftest.py.

Each test copies the asset conftest into a hermetic project and runs pytest on it in a
subprocess. No inner test can reach a network: hosts are loopback, or end in the reserved
`.invalid` domain, which never resolves.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ASSET_CONFTEST = Path(__file__).resolve().parents[1] / "assets" / "conftest.py"


def run_pytest(project: Path, test_source: str, *args: str) -> subprocess.CompletedProcess[str]:
    """Run pytest from `project`, whose tests/ holds the asset conftest and one test file."""
    tests = project / "tests"
    tests.mkdir(parents=True)
    (project / "pytest.ini").write_text("[pytest]\n", encoding="utf-8")
    shutil.copy(ASSET_CONFTEST, tests / "conftest.py")
    (tests / "test_inner.py").write_text(test_source, encoding="utf-8")
    env = {**os.environ, "PYTEST_EXPERT_BUDGET_S": "0"}
    env.pop("PYTEST_ADDOPTS", None)
    return subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-p", "no:randomly", "-p", "no:cacheprovider", *args],
        cwd=project, env=env, capture_output=True, text=True, timeout=120, check=False,
    )


@pytest.mark.parametrize("host", ["None", "b'localhost'", "'LOCALHOST'", "'localhost'", "'127.0.0.1'"])
def test_network_guard_allows_every_spelling_of_this_machine(tmp_path, host):
    # A sandbox without a resolver raises gaierror for 'LOCALHOST'; the guard's own refusal is a different error.
    source = ("import contextlib, socket\n\ndef test_lookup():\n    with contextlib.suppress(socket.gaierror):\n"
              f"        assert socket.getaddrinfo({host}, 0)\n")

    run = run_pytest(tmp_path, source)

    assert "1 passed" in run.stdout, run.stdout


@pytest.mark.parametrize("call", ["getaddrinfo('host.invalid', 80)", "gethostbyname('host.invalid')", "gethostbyname_ex('host.invalid')"])
def test_network_guard_blocks_every_forward_name_lookup(tmp_path, call):
    source = f"import socket\n\ndef test_lookup():\n    socket.{call}\n"

    run = run_pytest(tmp_path, source)

    assert "Test tried to reach 'host.invalid'" in run.stdout, run.stdout


def test_network_guard_still_resolves_localhost_by_name(tmp_path):
    source = "import socket\n\ndef test_lookup():\n    assert socket.gethostbyname('localhost') == '127.0.0.1'\n"

    run = run_pytest(tmp_path, source)

    assert "1 passed" in run.stdout, run.stdout


def test_a_project_stored_under_a_folder_called_integration_is_not_marked(tmp_path):
    run = run_pytest(tmp_path / "integration" / "svc", "def test_one():\n    assert 1 + 1 == 2\n", "-m", "not integration")

    assert "1 passed" in run.stdout, run.stdout


def test_a_test_below_an_integration_folder_in_the_project_is_marked(tmp_path):
    project = tmp_path / "svc"
    (project / "tests" / "integration").mkdir(parents=True)
    shutil.copy(ASSET_CONFTEST, project / "tests" / "conftest.py")
    (project / "pytest.ini").write_text("[pytest]\n", encoding="utf-8")
    (project / "tests" / "integration" / "test_db.py").write_text("def test_db():\n    assert 1 + 1 == 2\n", encoding="utf-8")

    run = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-p", "no:randomly", "-p", "no:cacheprovider", "-m", "integration"],
        cwd=project, capture_output=True, text=True, timeout=120, check=False,
    )

    assert "1 passed" in run.stdout, run.stdout
