#!/usr/bin/env python3
"""PreToolUse hook (matcher "Edit|Write"): keep Claude from loosening the linters.

Denies an Edit or Write that changes an existing ruff, pyright or mypy configuration:
ruff.toml, .ruff.toml, pyrightconfig.json, mypy.ini, and the [tool.ruff], [tool.pyright]
and [tool.mypy] tables of pyproject.toml. Creating a configuration where none exists is
allowed, and so is any other change to pyproject.toml. Changes made through Bash
(sed -i, echo >>) are not seen. If the file can't be read or parsed, the edit goes through.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

try:
    import tomllib
except ModuleNotFoundError:  # Python < 3.11: pyproject.toml tables can't be compared
    tomllib = None

CONFIG_FILES = {"ruff.toml", ".ruff.toml", "pyrightconfig.json", "mypy.ini", ".mypy.ini"}
PYPROJECT_TOOLS = ("ruff", "pyright", "mypy")
REASON = ("{what} is the project's linter configuration, and changing it is blocked. Fix the code "
          "the linter reports instead. If a rule is wrong for this project, tell the user which rule and why.")


def new_text(tool: str, tool_input: dict, old: str) -> str | None:
    if tool == "Write":
        return tool_input.get("content")
    find, replace = tool_input.get("old_string"), tool_input.get("new_string")
    if find is None or replace is None or find not in old:
        return None
    return old.replace(find, replace) if tool_input.get("replace_all") else old.replace(find, replace, 1)


def linter_tables(text: str) -> dict | None:
    if tomllib is None:
        return None
    try:
        tools = tomllib.loads(text).get("tool", {})
    except ValueError:
        return None
    return {name: tools.get(name) for name in PYPROJECT_TOOLS}


def reason(tool: str, tool_input: dict) -> str | None:
    path = Path(tool_input.get("file_path") or "")
    if path.name not in CONFIG_FILES and path.name != "pyproject.toml":
        return None
    try:
        old = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return None  # a new file, or one nothing can read
    new = new_text(tool, tool_input, old)
    if new is None or new == old:
        return None
    if path.name in CONFIG_FILES:
        return REASON.format(what=path.name)
    before, after = linter_tables(old), linter_tables(new)
    if before is None or after is None:
        return None
    changed = [name for name in PYPROJECT_TOOLS if before[name] is not None and before[name] != after[name]]
    if not changed:
        return None
    return REASON.format(what=" and ".join(f"[tool.{name}] in pyproject.toml" for name in changed))


def main() -> int:
    try:
        event = json.load(sys.stdin)
        found = reason(event.get("tool_name") or "", event.get("tool_input") or {})
    except Exception as error:  # noqa: BLE001 - a bug here must not block every edit
        print(f"config_guard: internal error, edit allowed ({type(error).__name__}: {error})", file=sys.stderr)
        return 0
    if found:
        print(json.dumps({"hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": found,
        }}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
