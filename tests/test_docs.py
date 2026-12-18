"""The README and the hooks guide cover everything in the repo, and their links and commands are right."""
from __future__ import annotations

import re
import subprocess
from pathlib import Path

import pytest
from test_packaging import EXPECTED, HOOKS, PLUGINS, REPO, RESEARCH_HOOKS

README = REPO / "README.md"
HOOKS_GUIDE = PLUGINS / "objones-core/hooks/README.md"
OLD_NAME = re.compile(r"my[-_]skills", re.IGNORECASE)
DATED = {"AUDIT.md", "CHANGELOG.md", "SKILL_AUDIT.md"}  # records of what was true that day


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def anchors(text: str) -> set[str]:
    headings = re.findall(r"^#+ (.+)$", text, re.MULTILINE)
    return {re.sub(r"[^\w\- ]", "", heading.lower()).replace(" ", "-") for heading in headings}


@pytest.mark.parametrize("doc", [README, HOOKS_GUIDE], ids=["README", "hooks"])
def test_relative_links_resolve(doc):
    broken = []
    for link in re.findall(r"\]\(([^)\s]+)\)", read(doc)):
        if "://" in link:
            continue
        path, _, anchor = link.partition("#")
        target = (doc.parent / path).resolve() if path else doc
        if not target.exists() or (anchor and anchor not in anchors(read(target))):
            broken.append(link)
    assert not broken


@pytest.mark.parametrize("plugin", EXPECTED)
def test_readme_has_an_install_command_for_every_plugin(plugin):
    assert f"/plugin install {plugin} --marketplace objones25/claude-code-toolkit" in read(README)


def test_readme_links_every_skill_hook_and_rule():
    expected = {f"plugins/{plugin}/skills/{skill}/" for plugin, skills in EXPECTED.items() for skill in skills}
    expected |= {f"plugins/objones-core/{script}" for _, _, script in HOOKS if script.startswith("hooks/")}
    expected |= {f"plugins/objones-research/{script}" for _, _, script in RESEARCH_HOOKS}
    expected |= {f"plugins/objones-core/rules/{path.name}" for path in (PLUGINS / "objones-core/rules").glob("*.md")}
    links = set(re.findall(r"\]\(([^)\s]+)\)", read(README)))
    assert not expected - links


def test_current_docs_use_the_new_repo_name():
    tracked = subprocess.run(["git", "ls-files", "-z", "--", ".", ":!archive"], cwd=REPO, capture_output=True, text=True,
                             check=True).stdout.split("\0")
    stale = []
    for name in filter(None, tracked):
        path = REPO / name
        if path.name in DATED or path == Path(__file__) or not path.is_file():
            continue
        if OLD_NAME.search(path.read_bytes().decode("utf-8", "ignore")):
            stale.append(name)
    assert not stale


@pytest.mark.parametrize("folder", [".", *(f"plugins/{plugin}" for plugin in EXPECTED)])
def test_the_licence_ships_with_the_repo_and_every_plugin(folder):
    text = read(REPO / folder / "LICENSE")
    assert "Apache License" in text and "Version 2.0, January 2004" in text


def test_readme_rule_count_for_paper_writing_matches_its_skill():
    skill = read(PLUGINS / "objones-research/skills/paper-writing/SKILL.md")
    [in_skill] = re.findall(r"checks for (\d+) rule IDs", skill)
    [in_readme] = re.findall(r"a linter for (\d+) rule IDs", read(README))
    assert in_readme == in_skill
