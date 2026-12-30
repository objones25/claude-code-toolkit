#!/usr/bin/env python3
"""PostToolUse hook (matcher "Edit|Write"): format and lint an edited .py file with ruff.

Runs `ruff format`, then `ruff check --fix`, then reports what is left to Claude as
additionalContext, saying when the file was rewritten so Claude reads it again.
Does nothing when the file isn't Python, the project doesn't configure ruff (ruff.toml,
.ruff.toml or [tool.ruff] in pyproject.toml), or ruff isn't installed (project .venv first,
then PATH), so it never restyles a repo that hasn't chosen ruff. Skips `ruff format` when the
committed version of the file isn't format-clean: such a project lints with ruff but doesn't
format with it, and one edit would restyle the whole file.
Type errors come from the pyright-lsp plugin, which sends them to Claude after each edit.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

try:
    import tomllib
except ModuleNotFoundError:  # Python < 3.11
    tomllib = None

RUFF_TIMEOUT_S = 20
MAX_CHARS = 3000
ROOT_MARKERS = ("pyproject.toml", "ruff.toml", ".ruff.toml", ".git")


def project_root(path: Path) -> Path:
    for parent in path.parents:
        if any((parent / m).exists() for m in ROOT_MARKERS):
            return parent
    return path.parent


def has_ruff_table(pyproject: Path) -> bool:
    try:
        text = pyproject.read_text(encoding="utf-8")
        if tomllib is None:
            return re.search(r"^\[tool\.ruff[.\]]", text, re.MULTILINE) is not None
        return "ruff" in tomllib.loads(text).get("tool", {})
    except (OSError, ValueError):  # unreadable, not UTF-8 or not TOML: ruff can't use it either
        return False


def ruff_configured(path: Path) -> bool:
    """True if a ruff config applies to the file, looking no higher than its repo's root."""
    for parent in path.parents:
        if (parent / "ruff.toml").is_file() or (parent / ".ruff.toml").is_file():
            return True
        if has_ruff_table(parent / "pyproject.toml"):
            return True
        if (parent / ".git").exists():
            return False
    return False


def find_ruff(root: Path) -> str | None:
    venv_ruff = root / ".venv" / "bin" / "ruff"
    if venv_ruff.is_file():
        return str(venv_ruff)
    return shutil.which("ruff")


def run(args: list[str], cwd: Path, stdin: str | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(args, cwd=cwd, input=stdin, capture_output=True, text=True, timeout=RUFF_TIMEOUT_S,
                          check=False)


def formats_with_ruff(ruff: str, path: Path, root: Path) -> bool:
    """False when the committed file isn't format-clean. A file git doesn't have yet has no style to keep."""
    head = run(["git", "show", f"HEAD:./{path.name}"], path.parent)
    if head.returncode != 0:
        return True
    return run([ruff, "format", "--check", "--stdin-filename", str(path), "-"], root, head.stdout).returncode == 0


def main() -> int:
    event = json.load(sys.stdin)
    file_path = (event.get("tool_input") or {}).get("file_path") or ""
    if not file_path.endswith((".py", ".pyi")):
        return 0
    path = Path(file_path)
    if not path.is_file() or not ruff_configured(path):
        return 0
    root = project_root(path)
    ruff = find_ruff(root)
    if ruff is None:
        return 0
    before = path.read_bytes()
    try:
        if formats_with_ruff(ruff, path, root):
            run([ruff, "format", "--quiet", str(path)], root)
        run([ruff, "check", "--fix", "--quiet", str(path)], root)
        result = run([ruff, "check", "--output-format", "concise", "--no-fix", str(path)], root)
    except (OSError, subprocess.TimeoutExpired):
        return 0
    notes = []
    if path.read_bytes() != before:
        notes.append(f"ruff formatted and fixed {path.name}; read it again before the next edit.")
    if result.returncode == 1:  # 0 = clean; 2 = ruff itself failed (bad config, etc.)
        findings = result.stdout.strip()
        if len(findings) > MAX_CHARS:
            findings = findings[:MAX_CHARS] + "\n… (truncated)"
        notes.append(f"ruff check reported issues in {path.name}:\n{findings}")
    if notes:
        print(json.dumps({"hookSpecificOutput": {
            "hookEventName": "PostToolUse",
            "additionalContext": "\n".join(notes),
        }}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
