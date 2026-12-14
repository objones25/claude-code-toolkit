#!/usr/bin/env python3
"""PostToolUse hook (matcher "Edit|Write"): run `ruff check` on an edited .py file.

Non-blocking: findings go to Claude as additionalContext. Does nothing when
the file isn't Python, the project doesn't configure ruff (ruff.toml, .ruff.toml or
[tool.ruff] in pyproject.toml), or ruff isn't installed (project .venv first, then PATH).
Type errors are left to the pyright LSP plugin, which already reports them.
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
    try:
        result = subprocess.run(
            [ruff, "check", "--output-format", "concise", "--no-fix", str(path)],
            cwd=root, capture_output=True, text=True, timeout=RUFF_TIMEOUT_S, check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return 0
    if result.returncode != 1:  # 0 = clean; 2 = ruff itself failed (bad config, etc.)
        return 0
    findings = result.stdout.strip()
    if len(findings) > MAX_CHARS:
        findings = findings[:MAX_CHARS] + "\n… (truncated)"
    print(json.dumps({"hookSpecificOutput": {
        "hookEventName": "PostToolUse",
        "additionalContext": f"ruff check reported issues in {path.name}:\n{findings}",
    }}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
