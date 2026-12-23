"""Keep this skill's files consistent with each other. Runs with pytest and the standard library."""
from __future__ import annotations

import json
import re
from pathlib import Path

NAME = "building-effective-agents-v2"
ROOT = Path(__file__).resolve().parents[1]
SKILL = (ROOT / "SKILL.md").read_text(encoding="utf-8")
FRONTMATTER, BODY = re.match(r"(?s)\A---\n(.*?)\n---\n(.*)\Z", SKILL).groups()
MARKDOWN = [p for p in ROOT.rglob("*.md") if "evals" not in p.relative_to(ROOT).parts]


def test_skill_is_named():
    assert re.search(rf"^name: {NAME}$", FRONTMATTER, re.M)


def test_description_is_within_the_limit():
    text = re.search(r'^description: "(.*)"$', FRONTMATTER, re.M).group(1)
    assert 0 < len(text) <= 500 and "<" not in text and ">" not in text
    assert "claude-api" in text and "mcp-builder" in text


def test_test_command_runs_every_test_folder():
    command = re.search(r"^  test-command: (.*)$", FRONTMATTER, re.M).group(1)
    folders = {p.relative_to(ROOT).parts[0] for p in ROOT.rglob("test_*.py")}
    assert folders <= set(command.split("-m pytest")[1].split())


def test_skill_md_is_at_most_90_lines():
    assert len(SKILL.splitlines()) <= 90


def test_skill_names_nothing_that_ages():
    names = (r"claude|anthropic|openai|gpt|gemini|llama|langchain|langgraph|crewai|autogen|temperature"
             r"|sonnet|opus|haiku|mistral|\$\s?\d")
    assert not re.search(names, BODY, re.I)


def test_skill_does_not_say_how_to_look_things_up():
    assert not re.search(r"\binspect\b|context ?7|look (it|this|them) up|check the docs", SKILL, re.I)


def test_every_standard_has_a_done_when():
    standards = re.findall(r"(?ms)^### .*?(?=^##|\Z)", BODY)
    assert len(standards) == 7 and all("Done when" in s for s in standards)


def test_every_path_named_in_skill_md_exists():
    for path in re.findall(r"(?:scripts|examples)/[\w/.]+", SKILL):
        assert (ROOT / path).exists(), path


def test_every_script_has_a_test_or_serves_one_that_has():
    scripts = {p.stem: p.read_text(encoding="utf-8") for p in (ROOT / "scripts").glob("*.py")}
    tested = {p.stem.removeprefix("test_") for p in (ROOT / "tests").glob("test_*.py")}
    helpers = {name for stem in tested & scripts.keys()
               for name in re.findall(r"^(?:from|import) (\w+)", scripts[stem], re.M)}
    assert not scripts.keys() - tested - helpers


def test_no_em_dashes():
    assert not [p.name for p in MARKDOWN if "\u2014" in p.read_text(encoding="utf-8")]


def test_evals_are_well_formed():
    data = json.loads((ROOT / "evals" / "evals.json").read_text(encoding="utf-8"))
    assert data["skill_name"] == NAME
    assert data["evals"]
    ids = [case["id"] for case in data["evals"]]
    assert len(ids) == len(set(ids))
    assert all(case["prompt"] and case["expectations"] for case in data["evals"])


def test_trigger_evals_have_enough_of_both_kinds():
    cases = json.loads((ROOT / "evals" / "trigger_evals.json").read_text(encoding="utf-8"))
    for wanted in (True, False):
        assert len({c["query"] for c in cases if c["should_trigger"] is wanted}) >= 10


def test_every_eval_file_exists():
    data = json.loads((ROOT / "evals" / "evals.json").read_text(encoding="utf-8"))
    assert not [name for case in data["evals"] for name in case["files"] if not (ROOT / name).is_file()]
