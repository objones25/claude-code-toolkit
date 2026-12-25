#!/usr/bin/env python3
"""PostToolUse hook (matcher "Edit|Write"): measure an edited CSS theme's contrast.

When Claude writes a .css file holding a full atelier theme (a [data-theme="..."] block that sets
--bg and --ink), runs the atelier skill's check-theme.mjs on it and reports failing pairs to Claude
as additionalContext, with what to change. Mapped brand colors are where contrast fails, and a
failure is invisible until someone squints at the page.
Says nothing for other CSS, passing themes, partial override blocks, or when node is missing.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

CHECKER = Path(__file__).resolve().parents[1] / "skills" / "atelier" / "scripts" / "check-theme.mjs"
NODE_TIMEOUT_S = 20
FULL_THEME = re.compile(r'\[data-theme="[^"]+"\][^{]*\{[^}]*--bg\s*:[^}]*--ink\s*:', re.DOTALL)


def report(path: Path) -> str | None:
    """The note for Claude about this file, or None when there is nothing to say."""
    if path.suffix != ".css" or not path.is_file():
        return None
    if not FULL_THEME.search(path.read_text(encoding="utf-8", errors="replace")):
        return None
    node = shutil.which("node")
    if node is None or not CHECKER.is_file():
        return None
    result = subprocess.run([node, str(CHECKER), str(path)], capture_output=True, text=True,
                            timeout=NODE_TIMEOUT_S, check=False)
    if result.returncode == 1:
        fails = "\n".join(line for line in result.stdout.splitlines() if line.startswith("FAIL"))
        return (f"{path.name} has theme colors below WCAG contrast. Move each foreground's lightness away "
                f"from its background until it passes, then save again:\n{fails}")
    if result.returncode == 2 and "so it can be measured" in result.stderr:
        return (f"{path.name}: {result.stderr.strip().removeprefix('check-theme: ')}. "
                "Its contrast is unchecked until then.")
    return None  # 0 = passes; other exit-2 cases are partial blocks the checker can't judge


def main() -> int:
    event = json.load(sys.stdin)
    file_path = (event.get("tool_input") or {}).get("file_path") or ""
    try:
        note = report(Path(file_path)) if file_path else None
    except (OSError, subprocess.TimeoutExpired):
        return 0
    if note:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": note}}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
