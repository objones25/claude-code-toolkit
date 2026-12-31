"""commit_guard keeps ML artifacts, large files and secrets out of commits."""
from __future__ import annotations

from pathlib import Path

import bash_guard
import pytest
from conftest import git

FAKE_HF = "hf_" + "a1B2c3D4e5" * 4
FAKE_ANTHROPIC = "sk-ant-api03-" + "Ab1_" * 12


def decision(command: str, cwd: Path) -> str:
    found = bash_guard.decide(command, str(cwd))
    return found[0] if found else "allow"


def big(path: Path, mb: float) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("wb") as handle:
        handle.truncate(int(mb * 1_000_000))


@pytest.mark.parametrize("command", ["git add -A", "git add .", "git add model.pt", "git add -A && git commit -m x"])
def test_adding_a_checkpoint_is_denied(repo, command):
    big(repo / "model.pt", 2)
    assert decision(command, repo) == "deny"


@pytest.mark.parametrize("command", ["git add -A", "git add --all", "git add -A && git commit -m x"])
def test_adding_everything_from_a_subfolder_checks_the_whole_repo(repo, command):
    big(repo / "model.pt", 2)
    assert decision(command, repo / "tests") == "deny"
    assert decision("git add .", repo / "tests") == "allow"  # stages only the subfolder


def test_updating_from_a_subfolder_checks_the_whole_repo(repo):
    (repo / "config.py").write_text("x = 1\n")
    git(repo, "add", "config.py")
    (repo / "config.py").write_text(f'TOKEN = "{FAKE_HF}"\n')
    assert decision("git add -u", repo / "tests") == "deny"


def test_small_fixture_artifact_is_allowed(repo):
    big(repo / "tests/fixture.npy", 0.01)
    assert decision("git add tests/fixture.npy", repo) == "allow"


def test_any_huge_file_is_denied(repo):
    big(repo / "data/dump.csv", 11)
    assert decision("git add data", repo) == "deny"


def test_ignored_file_passes_unless_forced(repo):
    big(repo / "ckpt/last.ckpt", 2)
    (repo / ".gitignore").write_text("ckpt/\n")
    assert decision("git add -A", repo) == "allow"
    assert decision("git add -f ckpt/last.ckpt", repo) == "deny"


def test_other_paths_are_not_checked(repo):
    big(repo / "model.pt", 2)
    (repo / "src.py").write_text("x = 1\n")
    assert decision("git add src.py", repo) == "allow"


@pytest.mark.parametrize("secret", [FAKE_HF, FAKE_ANTHROPIC, "AKIA" + "ABCDEFGHIJKLMNOP",
                                    "-----BEGIN OPENSSH " + "PRIVATE KEY-----"])
def test_secret_in_a_file_is_denied(repo, secret):
    (repo / "config.py").write_text(f'TOKEN = "{secret}"\n')
    found = bash_guard.decide("git add config.py", str(repo))
    assert found is not None
    assert "config.py" in found[1]


def test_placeholders_are_allowed(repo):
    (repo / "config.py").write_text('TOKEN = os.environ["HF_TOKEN"]  # hf_xxx\nKEY = "sk-..."\n')
    assert decision("git add config.py", repo) == "allow"


def test_credential_file_name_is_denied(repo):
    (repo / ".env").write_text("A=1\n")
    assert decision("git add .env", repo) == "deny"
    (repo / ".env.example").write_text("A=\n")
    assert decision("git add .env.example", repo) == "allow"


def test_commit_checks_what_is_staged(repo):
    big(repo / "model.safetensors", 2)
    git(repo, "add", "model.safetensors")
    assert decision("git commit -m x", repo) == "deny"


def test_commit_all_checks_tracked_changes(repo):
    (repo / "tests/test_a.py").write_text(f'T = "{FAKE_HF}"\n')
    assert decision("git commit -m x", repo) == "allow"
    assert decision("git commit -am x", repo) == "deny"
