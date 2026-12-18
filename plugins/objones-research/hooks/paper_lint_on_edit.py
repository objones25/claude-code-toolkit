#!/usr/bin/env python3
"""PostToolUse hook (matcher "Edit|Write|MultiEdit"): lint an edited paper .tex or .bib file.

Non-blocking: findings go to Claude as additionalContext. Runs the paper-writing skill's
paper_lint.py, so the rules and their IDs are those of references/rules.md.

A .tex file counts as a paper when it, or a main.tex in its folder or the folder above,
has an abstract. Other LaTeX (worksheets, slides, letters) is left alone.

Environment:
  PAPER_LINT_HOOK=off       switch the hook off
  PAPER_LINT_PROFILE=lab    add the Zhuang Liu lab's house conventions
Standard library only.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

LINTER_DIR = Path(__file__).resolve().parents[1] / "skills" / "paper-writing" / "scripts"
sys.path.insert(0, str(LINTER_DIR))

from paper_lint import Finding, Profile, lint_bib, lint_paths  # path set above

MAX_CHARS = 3000
ABSTRACT = "\\begin{abstract}"


def is_paper(path: Path) -> bool:
    candidates = [path, path.parent / "main.tex", path.parent.parent / "main.tex"]
    for candidate in candidates:
        if candidate.is_file() and ABSTRACT in candidate.read_text(encoding="utf-8", errors="replace"):
            return True
    return False


def findings_for(path: Path, profile: Profile) -> list[Finding]:
    if path.suffix == ".bib":
        return lint_bib(path.read_text(encoding="utf-8"), path=str(path), profile=profile)
    found = lint_paths([path], profile=profile)
    return [f for f in found if Path(f.path).resolve() == path.resolve()]


def render(path: Path, found: list[Finding]) -> str:
    ordered = sorted(found, key=lambda f: (f.heuristic, f.line))
    lines = []
    used = 0
    for i, finding in enumerate(ordered):
        line = f"{path.name}:{finding.line}: {finding.rule} {finding.message}" + (" [heuristic]" if finding.heuristic else "")
        if used + len(line) > MAX_CHARS:
            lines.append(f"... and {len(ordered) - i} more; run paper_lint.py on the file for all of them")
            break
        lines.append(line)
        used += len(line) + 1
    header = (f"paper_lint found {len(found)} issue(s) in {path.name} (rule IDs are in the paper-writing skill's "
              "references/rules.md; [heuristic] ones need your judgement):")
    return header + "\n" + "\n".join(lines)


def main() -> int:
    if os.environ.get("PAPER_LINT_HOOK", "").lower() == "off":
        return 0
    event = json.load(sys.stdin)
    file_path = (event.get("tool_input") or {}).get("file_path") or ""
    path = Path(file_path)
    if path.suffix not in (".tex", ".bib") or not path.is_file():
        return 0
    if path.suffix == ".tex" and not is_paper(path):
        return 0
    profile: Profile
    match os.environ.get("PAPER_LINT_PROFILE", "core").lower():
        case "core":
            profile = "core"
        case "lab":
            profile = "lab"
        case other:
            message = f"paper_lint did not run: PAPER_LINT_PROFILE is {other!r}; use core or lab"
            print(json.dumps({"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": message}}))
            return 0
    try:
        found = findings_for(path, profile)
    except (OSError, UnicodeDecodeError, ValueError) as exc:
        message = f"paper_lint could not check {path.name}: {exc}"
    else:
        if not found:
            return 0
        message = render(path, found)
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": message}}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
