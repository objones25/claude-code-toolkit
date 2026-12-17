"""Claims the skill makes about itself. Needs pytest; a test skips if its tool is missing."""

from __future__ import annotations

import importlib.util
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent


def _run(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(  # noqa: S603  fixed argv, no shell
        [sys.executable, *args], cwd=ROOT, capture_output=True, text=True, timeout=120,
        check=False,
    )


def _gate_command() -> str:
    """The CI gate line exactly as SKILL.md documents it."""
    text = (ROOT / "SKILL.md").read_text(encoding="utf-8")
    return next(line for line in text.splitlines() if line.endswith("# gate"))


def test_frontmatter_parses_with_a_strict_yaml_parser() -> None:
    yaml = pytest.importorskip("yaml")
    text = (ROOT / "SKILL.md").read_text(encoding="utf-8")
    block = re.match(r"^---\n(.*?)\n---\n", text, re.DOTALL)
    assert block is not None
    data = yaml.safe_load(block.group(1))
    assert data["name"] == "negative-space-programming"
    assert data["description"].startswith("Write and review code")


def test_shipped_helper_and_audit_script_audit_clean() -> None:
    """The audit script's docstring promises this; hold it to that."""
    result = _run("scripts/audit_negative_space.py", "assets/negative_space.py",
                  "scripts/audit_negative_space.py", "--min-assertions", "1")
    assert result.returncode == 0, result.stdout


def test_after_examples_audit_clean() -> None:
    result = _run("scripts/audit_negative_space.py", "assets/examples/after.py",
                  "assets/examples/typing_after.py")
    assert result.returncode == 0, result.stdout


@pytest.mark.parametrize(("tool", "args"), [
    ("mypy", ["--cache-dir", "/dev/null"]),
    ("ruff", ["check", "--no-cache"]),
])
def test_documented_checker_commands_pass(tool: str, args: list[str]) -> None:
    """pyproject.toml says `mypy` and `ruff check` pass from the skill root."""
    if importlib.util.find_spec(tool) is None:
        pytest.skip(f"{tool} is not installed")
    result = _run("-m", tool, *args)
    assert result.returncode == 0, result.stdout + result.stderr


def test_documented_gate_selects_every_error_code() -> None:
    sys.path.insert(0, str(ROOT / "scripts"))
    severity = importlib.import_module("audit_negative_space").SEVERITY
    errors = {code for code, level in severity.items() if level == "error"}
    assert set(re.findall(r"NSP\d{3}", _gate_command())) == errors


def test_eval_fixtures_have_the_findings_the_evals_state() -> None:
    audit = "scripts/audit_negative_space.py"
    broken = _run(audit, "evals/files/ingest.py", "--select", "NSP002,NSP005,NSP007")
    assert "NSP002=1, NSP005=2, NSP007=1" in broken.stdout
    assert _run(audit, "evals/files/slugs.py").returncode == 0


def test_label_range_example_follows_rule_6() -> None:
    """A checklist line once broke the rule against compound checks."""
    text = (ROOT / "references" / "python.md").read_text(encoding="utf-8")
    assert re.findall(r"`require\([^`]* and [^`]*\)`", text) == []


def test_pytest_still_catches_failures_under_optimize(tmp_path: Path) -> None:
    """python.md: pytest rewrites asserts in test files, so `-O` does not hide them."""
    test_file = tmp_path / "test_it.py"
    test_file.write_text("def test_it():\n    assert 1 == 2\n", encoding="utf-8")
    command = ["-O", "-m", "pytest", "-q", "-p", "no:cacheprovider", str(test_file)]
    assert _run(*command).returncode == 1
    assert _run(*command, "--assert=plain").returncode == 0
