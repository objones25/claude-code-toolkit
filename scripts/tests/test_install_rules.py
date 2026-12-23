"""install_rules copies or links rules/ and only ever replaces its own folder."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import install_rules


@pytest.fixture
def source(tmp_path: Path) -> Path:
    rules = tmp_path / "repo" / "rules"
    rules.mkdir(parents=True)
    (rules / "a.md").write_text("# A\n")
    (rules / "b.md").write_text("---\npaths:\n  - '**/*.py'\n---\n# B\n")
    return rules


@pytest.fixture
def target(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, source: Path) -> Path:
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(tmp_path / "config"))
    monkeypatch.setattr(install_rules, "SOURCE", source)
    return tmp_path / "config" / "rules" / "objones"


def names(folder: Path) -> set[str]:
    return {p.name for p in folder.iterdir()}


def test_copy_installs_every_rule_with_a_marker(target):
    assert install_rules.main([]) == 0
    assert names(target) == {"a.md", "b.md", install_rules.MARKER}
    assert not target.is_symlink()


def test_rerun_drops_rules_deleted_upstream(target, source):
    install_rules.main([])
    (source / "a.md").unlink()
    install_rules.main([])
    assert names(target) == {"b.md", install_rules.MARKER}


def test_link_points_at_the_clone_and_replaces_a_copy(target, source):
    install_rules.main([])
    assert install_rules.main(["--link"]) == 0
    assert target.is_symlink()
    assert target.resolve() == source.resolve()


def test_copy_replaces_a_link_without_touching_the_clone(target, source):
    install_rules.main(["--link"])
    install_rules.main([])
    assert not target.is_symlink()
    assert names(source) == {"a.md", "b.md"}


def test_a_folder_it_did_not_make_is_left_alone(target, capsys):
    target.mkdir(parents=True)
    (target / "mine.md").write_text("keep\n")
    assert install_rules.main([]) == 1
    assert "not installed by this script" in capsys.readouterr().err
    assert names(target) == {"mine.md"}


def test_uninstall(target):
    install_rules.main([])
    assert install_rules.main(["--uninstall"]) == 0
    assert not target.exists()
    assert install_rules.main(["--uninstall"]) == 0  # nothing left is fine


def test_empty_source_is_an_error(target, source, capsys):
    for rule in source.glob("*.md"):
        rule.unlink()
    assert install_rules.main([]) == 1
    assert "No rules found" in capsys.readouterr().err
