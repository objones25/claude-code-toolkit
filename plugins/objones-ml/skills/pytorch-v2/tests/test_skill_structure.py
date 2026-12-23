"""SKILL.md keeps its agreed shape, names only files that exist, and its dated lines still hold."""
from __future__ import annotations

import importlib
import json
import re
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1]
TEXT = (SKILL / "SKILL.md").read_text(encoding="utf-8")
# The skill's author asked for no advice on how to look things up.
LOOKUP = re.compile(
    r"\b(?:inspect|context ?7|look(?:ing)? (?:it |them |this )?up|consult|documentation|docs|"
    r"web ?search|search (?:the web|online|for)|https?://)",
    re.IGNORECASE,
)
MOVED = re.compile(r"^## Moved or gone \(as of \d{4}-\d{2}, torch (\d+\.\d+)\)\n(.*)", re.DOTALL | re.MULTILINE)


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


def moved() -> tuple[str, list[str]]:
    found = MOVED.search(TEXT)
    assert found, "SKILL.md needs a dated 'Moved or gone' section"
    return found[1], [line for line in found[2].splitlines() if line.strip()]


def torch_names(part: str) -> list[str]:
    return re.findall(r"`(torch\.[\w.]+)`", part)


def resolves(name: str) -> bool:
    parts = name.split(".")
    found = importlib.import_module(parts[0])
    for depth, part in enumerate(parts[1:], start=2):
        if not hasattr(found, part):
            try:  # a submodule that nothing has imported yet
                importlib.import_module(".".join(parts[:depth]))
            except ModuleNotFoundError:
                return False
        found = getattr(found, part)
    return True


def load(name: str):
    return json.loads((SKILL / "evals" / name).read_text(encoding="utf-8"))


def test_the_name_matches_the_folder_and_the_description_fits_the_listing():
    fields = frontmatter()
    assert fields["name"] == SKILL.name
    assert 0 < len(fields["description"]) <= 500
    assert not re.search(r"[<>]", fields["description"])
    assert "transformer-architecture" in fields["description"]
    assert fields["test-command"].endswith("python -m pytest tests examples")


def test_skill_md_is_60_to_90_lines():
    assert 60 <= len(TEXT.splitlines()) <= 90


def test_there_are_seven_standards_each_with_one_done_when():
    found = standards()
    assert [s.split(".")[0] for s in found] == [str(n) for n in range(1, 8)]
    for standard in found:
        assert len(re.findall(r"^Done when", standard, re.MULTILINE)) == 1, standard.splitlines()[0]


def test_the_only_ban_is_the_agreed_one():
    bans = re.findall(r"(?im)^.*\b(?:do not|don't|never)\b.*$", TEXT)
    assert len(bans) == 1
    assert bans[0].startswith("Do not use evaluation labels for training, tuning or calibration.")


def test_skill_does_not_say_how_to_look_things_up():
    assert not LOOKUP.findall(TEXT)


def test_every_link_and_named_file_exists():
    links = [t for t in re.findall(r"\]\(([^)#]+)\)", TEXT) if "://" not in t]
    bundled = re.findall(r"(?:\$\{CLAUDE_SKILL_DIR\}/|`)((?:scripts|examples)/[\w./-]+)", TEXT)
    assert links and bundled
    missing = sorted({name for name in links + bundled if not (SKILL / name).exists()})
    assert not missing, f"named in SKILL.md but not in the skill: {missing}"


def test_every_script_and_example_is_named():
    scripts = [f"scripts/{p.name}" for p in (SKILL / "scripts").glob("*.py") if not p.name.startswith("_")]
    examples = [f"examples/{p.name}" for p in (SKILL / "examples").iterdir() if not p.name.startswith((".", "_"))]
    assert scripts and examples
    assert [name for name in scripts + examples if name not in TEXT] == []


def test_moved_or_gone_matches_the_installed_torch():
    version, lines = moved()
    assert importlib.import_module("torch").__version__.startswith(f"{version}."), "review these lines"
    removed, current = [], []
    for line in lines:
        old, colon, new = line.partition(": ")
        if names := torch_names(old):
            # A torch name before the colon is the old thing, so the line says what happened to it.
            assert colon and old.startswith(("- Removed", "- Deprecated")), line
            if old.startswith("- Removed"):
                removed += names
            else:
                current += names
        current += torch_names(new)
    assert removed and current
    assert [name for name in removed if resolves(name)] == []
    assert [name for name in current if not resolves(name)] == []


def test_shortcuts_hold_five_short_pairs():
    text = (SKILL / "examples" / "shortcuts.md").read_text(encoding="utf-8")
    assert len(text.splitlines()) < 100
    pairs = re.split(r"^## ", text, flags=re.MULTILINE)[1:]
    assert len(pairs) == 5
    for pair in pairs:
        labels = re.findall(r"^(Symptom|Shortcut|Cost|Fix|Check):", pair, re.MULTILINE)
        assert labels == ["Symptom", "Shortcut", "Cost", "Fix", "Check"], pair.splitlines()[0]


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
