"""Keep this skill's files consistent with each other. Runs with pytest and the standard library."""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

import pytest
import registry
import runner
import session_index
import store
from contract import FIELDS, RESIDUE_KEYS, ExitCode
from publish import REQUIRED_TESTS

ROOT = Path(__file__).resolve().parents[1]
SKILL = (ROOT / "SKILL.md").read_text(encoding="utf-8")
MARKDOWN = [p for p in ROOT.rglob("*.md") if "evals" not in p.relative_to(ROOT).parts]
PATH_RE = re.compile(r"`((?:references|scripts|assets|examples|evals)/[A-Za-z0-9_./-]+)`")
MAX_SKILL_LINES = 500


def test_paths_in_skill_md_exist():
    missing = [m for m in PATH_RE.findall(SKILL) if not (ROOT / m.rstrip(".,")).exists()]
    assert not missing


def test_description_is_within_the_limit():
    block = re.search(r"^description:(.*?)^(?=[A-Za-z_-]+:|---)", SKILL, re.MULTILINE | re.DOTALL)
    assert block is not None
    text = re.sub(r"^\s*[>|][+-]?\s*$", "", block.group(1).strip(), count=1, flags=re.MULTILINE).strip()
    assert text and len(text) <= 1024 and "<" not in text and ">" not in text


def test_skill_md_is_short():
    assert SKILL.count("\n") <= MAX_SKILL_LINES


def test_every_reference_is_routed_from_skill_md():
    references = ROOT / "references"
    orphans = [p.name for p in references.glob("*.md") if p.name not in SKILL and p.name != "sources.md"] if references.is_dir() else []
    assert not orphans


def test_every_script_has_a_test():
    scripts = ROOT / "scripts"
    tested = {p.stem.removeprefix("test_") for p in (ROOT / "tests").glob("test_*.py")}
    untested = [p.stem for p in scripts.glob("*.py") if p.stem not in tested] if scripts.is_dir() else []
    assert not untested


def test_no_em_dashes():
    assert not [p.name for p in MARKDOWN if "—" in p.read_text(encoding="utf-8")]


def test_evals_are_well_formed():
    data = json.loads((ROOT / "evals" / "evals.json").read_text(encoding="utf-8"))
    assert data["skill_name"] == ROOT.name
    ids = [case["id"] for case in data["evals"]]
    assert len(ids) == len(set(ids))
    assert all(case["prompt"] and case["expectations"] for case in data["evals"])


def test_trigger_evals_have_both_kinds():
    cases = json.loads((ROOT / "evals" / "trigger_evals.json").read_text(encoding="utf-8"))
    assert {case["should_trigger"] for case in cases} == {True, False}


def _reference(name: str) -> str:
    return (ROOT / "references" / name).read_text(encoding="utf-8")


def test_contract_doc_lists_every_exit_code():
    rows = re.findall(r"^\| (\d) \| ([^|]+?) \|", _reference("script-contract.md"), re.MULTILINE)
    assert [int(code) for code, _ in rows] == [code.value for code in ExitCode]


@pytest.mark.parametrize("name", [*FIELDS, *RESIDUE_KEYS])
def test_contract_doc_shows_every_output_field(name):
    assert f'"{name}":' in _reference("script-contract.md")


def test_contract_doc_names_the_required_tests():
    assert not [name for name in REQUIRED_TESTS if name not in _reference("script-contract.md")]


def _subcommands() -> dict[str, argparse.ArgumentParser]:
    return next(dict(action.choices) for action in registry._parser()._actions
                if isinstance(action, argparse._SubParsersAction))


def test_documented_commands_exist():
    subcommands = _subcommands()
    documented = {command for page in MARKDOWN for command in
                  re.findall(r"registry\.py ([a-z]+)", page.read_text(encoding="utf-8"))}
    assert documented == set(subcommands)


def test_documented_flags_exist():
    subcommands = _subcommands()
    known = {flag for parser in subcommands.values() for flag in parser._option_string_actions}
    used = {flag for page in MARKDOWN for line in re.findall(r"registry\.py [^`\n]+", page.read_text(encoding="utf-8"))
            for flag in re.findall(r"(?<![\w-])--[a-z][a-z-]+", line)}
    assert used <= known


@pytest.mark.parametrize(("page", "phrase"), [
    ("script-contract.md", f"{runner.PERMIT_VALID_S // 60} minutes"),
    ("script-contract.md", f"{store.DEFAULT_TIMEOUT_S} seconds"),
    ("registry-format.md", f"{runner.DRIFTS_MAX} runs in a row"),
    ("registry-format.md", f"last {store.RESIDUE_WINDOW_RUNS} finished runs"),
    ("registry-format.md", f"{session_index.ACTIVE_MAX} active scripts"),
    ("registry-format.md", f"{session_index.CANDIDATES_MAX} candidates"),
    ("registry-format.md", f"{session_index.LINE_LENGTH_MAX} characters"),
])
def test_documented_limits_match_the_code(page, phrase):
    assert phrase in _reference(page)


@pytest.mark.parametrize("status", list(store.Status))
def test_registry_doc_explains_every_status(status):
    assert f"| `{status.value}` |" in _reference("registry-format.md")


def test_install_doc_points_at_the_hook():
    assert "scriptify/hooks/session_index.py" in (ROOT / "INSTALL.md").read_text(encoding="utf-8")
    assert (ROOT / "hooks" / "session_index.py").is_file()


def test_every_module_has_a_test():
    tested = {path.stem.removeprefix("test_") for path in (ROOT / "tests").glob("test_*.py")}
    modules = [*(ROOT / "scripts").glob("*.py"), *(ROOT / "hooks").glob("*.py")]
    assert not [path.stem for path in modules if path.stem not in tested]
