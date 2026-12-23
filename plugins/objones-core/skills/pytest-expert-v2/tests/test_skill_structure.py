"""SKILL.md keeps its agreed shape, names only files that exist, and the evals can be run."""
from __future__ import annotations

import json
import re
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1]
TEXT = (SKILL / "SKILL.md").read_text(encoding="utf-8")
# Phrasings that send Claude off to find things out. The skill's author asked for none.
LOOKUP = re.compile(
    r"\b(?:look(?:ing)? (?:it |them |this )?up|consult|documentation|docs|context7|web ?search|"
    r"search (?:the web|online|for)|read the (?:manual|reference)|https?://)",
    re.IGNORECASE,
)


def frontmatter() -> dict[str, str]:
    # A hand parser keeps the tests free of PyYAML, which the test command does not install.
    block = re.match(r"---\n(.*?)\n---\n", TEXT, re.DOTALL)
    assert block, "SKILL.md must start with a frontmatter block"
    fields = {}
    for line in block[1].splitlines():
        key, _, raw = line.strip().partition(":")
        raw = raw.strip()
        assert raw.startswith('"') or ": " not in raw, f"unquoted colon breaks YAML: {line}"
        fields[key] = json.loads(raw) if raw.startswith('"') else raw
    return fields


def standards() -> list[str]:
    [section] = re.findall(r"^## Standards\n(.*?)(?=^## )", TEXT, re.DOTALL | re.MULTILINE)
    return re.split(r"^### ", section, flags=re.MULTILINE)[1:]


def load(name: str):
    return json.loads((SKILL / "evals" / name).read_text(encoding="utf-8"))


def test_the_name_matches_the_folder_and_the_description_fits_the_listing():
    fields = frontmatter()
    assert fields["name"] == SKILL.name
    assert 0 < len(fields["description"]) <= 500
    assert not re.search(r"[<>]", fields["description"])
    assert "pytest tests" in fields["test-command"]


def test_skill_md_stays_small():
    assert 60 <= len(TEXT.splitlines()) <= 90


def test_there_are_seven_standards_each_with_one_done_when():
    found = standards()
    assert [s.split(".")[0] for s in found] == [str(n) for n in range(1, 8)]
    for standard in found:
        assert len(re.findall(r"^Done when", standard, re.MULTILINE)) == 1, standard.splitlines()[0]


def test_every_link_and_named_file_exists():
    links = [t for t in re.findall(r"\]\(([^)#]+)\)", TEXT) if "://" not in t]
    bundled = re.findall(r"(?:\$\{CLAUDE_SKILL_DIR\}/|`)((?:scripts|examples)/[\w./-]+)", TEXT)
    assert links and bundled
    missing = sorted({name for name in links + bundled if not (SKILL / name).exists()})
    assert not missing, f"named in SKILL.md but not in the skill: {missing}"


def test_both_scripts_and_all_three_examples_are_named():
    for name in ("scripts/plant.py", "scripts/replay.py",
                 "examples/rules_over_time/", "examples/weak_suite/", "examples/outside_service/"):
        assert name in TEXT, name


def test_skill_md_gives_no_lookup_instructions():
    assert not LOOKUP.findall(TEXT)


def test_the_changelog_starts_with_the_current_version():
    log = (SKILL / "CHANGELOG.md").read_text(encoding="utf-8")
    first = re.search(r"^## (\S+)", log, re.MULTILINE)
    assert first and first[1] == frontmatter()["version"]


def test_evals_have_the_expected_shape():
    data = load("evals.json")
    assert data["skill_name"] == SKILL.name
    cases = data["evals"]
    assert len(cases) >= 5
    assert len({case["id"] for case in cases}) == len(cases)
    for case in cases:
        assert case["prompt"].strip() and case["expected_output"].strip(), case["id"]
        assert case["expectations"] and all(e.strip() for e in case["expectations"]), case["id"]


def test_trigger_evals_hold_ten_of_each_kind():
    cases = load("trigger_evals.json")
    assert all(set(case) == {"query", "should_trigger"} for case in cases)
    assert len({case["query"] for case in cases}) == len(cases) == 20
    assert sum(case["should_trigger"] is True for case in cases) == 10
    assert sum(case["should_trigger"] is False for case in cases) == 10
