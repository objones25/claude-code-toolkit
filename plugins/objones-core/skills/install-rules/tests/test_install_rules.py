"""install_rules.py shows before it writes, never replaces a changed file unasked, and keeps what it replaces."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

SKILL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SKILL / "scripts"))

import install_rules

MINE = "my own version\n"


@pytest.fixture
def source(tmp_path: Path) -> Path:
    folder = tmp_path / "plugin-rules"
    folder.mkdir()
    for name in ("git.md", "python.md", "testing.md"):
        (folder / name).write_text(f"shipped {name}\n")
    return folder


@pytest.fixture
def target(tmp_path: Path, source: Path) -> Path:
    """git.md is missing, python.md differs, testing.md is identical, mine.md is the user's own."""
    folder = tmp_path / "home" / "rules"
    folder.mkdir(parents=True)
    (folder / "python.md").write_text(MINE)
    (folder / "testing.md").write_bytes((source / "testing.md").read_bytes())
    (folder / "mine.md").write_text(MINE)
    return folder


def files(folder: Path) -> dict[str, str]:
    return {str(path.relative_to(folder)): path.read_text() for path in folder.rglob("*") if path.is_file()}


def install(source: Path, target: Path, *args: str) -> int:
    return install_rules.main(["--target", str(target), *args], source=source)


def test_without_flags_it_lists_every_state_and_writes_nothing(source, target, capsys):
    before = files(target.parent)
    assert install(source, target) == 1
    lines = capsys.readouterr().out.splitlines()
    for state, name in [("new", "git.md"), ("changed", "python.md"), ("identical", "testing.md"), ("yours", "mine.md")]:
        assert any(line.split()[:2] == [state, name] for line in lines), (state, lines)
    assert files(target.parent) == before


def test_add_copies_new_files_and_leaves_changed_ones(source, target, capsys):
    assert install(source, target, "--add") == 1
    after = files(target)
    assert after["git.md"] == "shipped git.md\n"
    assert after["python.md"] == after["mine.md"] == MINE
    assert "python.md" in capsys.readouterr().out


def test_add_creates_a_missing_folder(source, tmp_path):
    target = tmp_path / "fresh" / "rules"
    assert install(source, target, "--add") == 0
    assert files(target) == files(source)


def test_replace_changes_only_the_named_file_and_backs_it_up_outside_the_rules_folder(source, target):
    (target / "git.md").write_text(MINE)
    assert install(source, target, "--replace", "python.md") == 1
    assert files(target) == {"git.md": MINE, "python.md": "shipped python.md\n", "testing.md": "shipped testing.md\n",
                             "mine.md": MINE}
    [backup] = target.parent.glob("rules-backup-*")
    assert files(backup) == {"python.md": MINE}


def test_a_second_run_finds_nothing_to_do(source, target):
    assert install(source, target, "--add", "--replace", "python.md") == 0
    assert install(source, target, "--add") == 0
    assert len(list(target.parent.glob("rules-backup-*"))) == 1


@pytest.mark.parametrize("args", [
    ("--replace", "nope.md"),
    ("--replace", "mine.md"),
    ("--replace", "../rules/python.md"),
    ("--add", "nope.md"),
    ("--add", "python.md"),
    ("--add", "git.md", "--replace", "nope.md"),
])
def test_a_bad_name_stops_before_writing_anything(source, target, args, capsys):
    before = files(target.parent)
    assert install(source, target, *args) == 2
    assert files(target.parent) == before
    assert capsys.readouterr().err


def test_new_files_are_added_only_when_asked_for(source, target, capsys):
    (source / "extra.md").write_text("shipped extra.md\n")
    assert install(source, target, "--replace", "python.md") == 1
    assert not (target / "git.md").exists() and not (target / "extra.md").exists()
    assert install(source, target, "--add", "git.md") == 1
    assert (target / "git.md").exists() and not (target / "extra.md").exists()
    assert "extra.md" in capsys.readouterr().out


def test_a_linked_rules_folder_is_never_written_to(source, target, tmp_path, capsys):
    link = tmp_path / "linked-rules"
    link.symlink_to(target)
    before = files(target)
    assert install(source, link, "--add", "--replace", "python.md") == 2
    assert files(target) == before
    assert str(target.resolve()) in capsys.readouterr().err


def test_the_default_folder_follows_claude_config_dir(monkeypatch, tmp_path):
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.delenv("CLAUDE_CONFIG_DIR", raising=False)
    assert install_rules.default_target() == tmp_path / "home/.claude/rules"
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(tmp_path / "config"))
    assert install_rules.default_target() == tmp_path / "config/rules"


def test_a_failure_halfway_still_says_what_was_done(source, target, capsys):
    (target / "testing.md").write_text(MINE)
    (target / "testing.md").chmod(0o400)
    assert install(source, target, "--replace", "python.md", "testing.md") == 2
    [backup] = target.parent.glob("rules-backup-*")
    out = capsys.readouterr().out
    assert str(backup) in out and "replaced python.md" in out and "replaced testing.md" not in out


def test_a_symlinked_rule_is_reported_and_never_written_through(source, target, tmp_path, capsys):
    elsewhere = tmp_path / "dotfiles.md"
    elsewhere.write_text(MINE)
    (target / "python.md").unlink()
    (target / "python.md").symlink_to(elsewhere)
    assert install(source, target, "--add") == 1
    assert "link" in capsys.readouterr().out
    assert install(source, target, "--replace", "python.md") == 2
    assert elsewhere.read_text() == MINE and (target / "python.md").is_symlink()


def test_a_dangling_symlink_is_not_treated_as_a_new_file(source, target, tmp_path):
    (target / "git.md").symlink_to(tmp_path / "gone.md")
    assert install(source, target, "--add") == 1
    assert not (tmp_path / "gone.md").exists()


def test_an_empty_source_is_an_error(tmp_path, target, capsys):
    empty = tmp_path / "empty"
    empty.mkdir()
    assert install(empty, target, "--add") == 2
    assert "no rule files" in capsys.readouterr().err


def test_the_command_finds_the_plugins_own_rules(tmp_path):
    proc = subprocess.run([sys.executable, str(SKILL / "scripts/install_rules.py"), "--target", str(tmp_path / "rules")],
                          capture_output=True, text=True, timeout=30, check=False)
    assert proc.returncode == 1, proc.stderr
    assert "workflow.md" in proc.stdout
    assert not (tmp_path / "rules").exists()
