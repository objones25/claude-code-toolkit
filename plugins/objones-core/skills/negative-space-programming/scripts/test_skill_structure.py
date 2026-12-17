"""Keeps the skill's files consistent with each other."""

from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILL = (ROOT / "SKILL.md").read_text(encoding="utf-8")
MARKDOWN = [p for p in ROOT.rglob("*.md") if "evals" not in p.relative_to(ROOT).parts]


def test_paths_in_skill_md_exist() -> None:
    paths = re.findall(r"`((?:references|scripts|assets|evals)/[\w./-]+)`", SKILL)
    assert paths
    assert [p for p in paths if not (ROOT / p).exists()] == []


def test_every_reference_and_script_is_listed_in_skill_md() -> None:
    files = [*(ROOT / "references").glob("*.md"), *(ROOT / "scripts").glob("*.py")]
    assert [p.name for p in files if f"`{p.parent.name}/{p.name}`" not in SKILL] == []


def test_every_cited_page_is_in_sources() -> None:
    sources = (ROOT / "references" / "sources.md").read_text(encoding="utf-8")
    cited = {
        url
        for path in (ROOT / "references").glob("*.md")
        for url in re.findall(r"https?://[^\s)|`>,]+", path.read_text(encoding="utf-8"))
    }
    assert [url for url in sorted(cited) if url not in sources] == []


def test_no_em_dashes() -> None:
    assert [p.name for p in MARKDOWN if "\u2014" in p.read_text(encoding="utf-8")] == []


def test_changelog_starts_with_the_current_version() -> None:
    version = re.search(r"^  version: (\S+)$", SKILL, re.MULTILINE)
    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    entry = re.search(r"^## (\S+),", changelog, re.MULTILINE)
    assert version is not None
    assert entry is not None
    assert entry.group(1) == version.group(1)


def test_evals_are_well_formed() -> None:
    data = json.loads((ROOT / "evals" / "evals.json").read_text(encoding="utf-8"))
    ids = [case["id"] for case in data["evals"]]
    assert data["skill_name"] == ROOT.name
    assert len(ids) == len(set(ids))
    assert [f for case in data["evals"] for f in case["files"] if not (ROOT / f).is_file()] == []
    triggers = json.loads((ROOT / "evals" / "trigger_evals.json").read_text(encoding="utf-8"))
    assert {case["should_trigger"] for case in triggers} == {True, False}
