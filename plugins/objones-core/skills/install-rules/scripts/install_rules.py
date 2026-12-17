#!/usr/bin/env python3
"""Copy this plugin's rule files into ~/.claude/rules, which is the only place Claude Code loads them from.

Without --apply it lists each file as new, changed, identical, link or yours, and writes nothing.
Exit codes: 0 nothing left to decide, 1 some files differ and were left alone, 2 could not run.
"""
from __future__ import annotations

import argparse
import shutil
import sys
from datetime import datetime
from pathlib import Path

RULES = Path(__file__).resolve().parents[3] / "rules"
NOTES = {
    "new": "not installed yet",
    "changed": "differs from the plugin's version",
    "identical": "up to date",
    "link": "is a symbolic link, so it is never written; replace the link yourself",
    "yours": "not from this plugin, so it is never touched",
}


class InstallError(Exception):
    """The request can't be carried out, and nothing was written."""


def compare(source: Path, target: Path) -> dict[str, str]:
    """Map each rule file name, shipped or installed, to a key of NOTES."""
    shipped = {path.name for path in source.glob("*.md")}
    if not shipped:
        raise InstallError(f"no rule files in {source}")
    states = {}
    for name in sorted(shipped):
        installed = target / name
        if installed.is_symlink():
            states[name] = "link"
        elif not installed.exists():
            states[name] = "new"
        else:
            same = installed.read_bytes() == (source / name).read_bytes()
            states[name] = "identical" if same else "changed"
    return states | {path.name: "yours" for path in sorted(target.glob("*.md")) if path.name not in shipped}


def check_replacements(names: list[str], states: dict[str, str]) -> None:
    for name in names:
        if states.get(name) != "changed":
            raise InstallError(f"can't replace {name}: {NOTES.get(states.get(name, ''), 'no such rule file')}")


def apply(source: Path, target: Path, states: dict[str, str], replace: list[str]) -> Path | None:
    """Copy new files and the named changed ones. Return the backup folder if anything was replaced."""
    target.mkdir(parents=True, exist_ok=True)
    backup = None
    if replace:
        # Beside the rules folder: Claude Code loads every .md file inside it, subfolders included.
        backup = target.parent / f"rules-backup-{datetime.now():%Y%m%d-%H%M%S}"
        backup.mkdir()
        for name in replace:
            shutil.copy2(target / name, backup / name)
    for name in [name for name, state in states.items() if state == "new"] + replace:
        shutil.copyfile(source / name, target / name)
    return backup


def main(argv: list[str] | None = None, source: Path = RULES) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--target", type=Path, default=Path.home() / ".claude" / "rules", help="default: ~/.claude/rules")
    parser.add_argument("--apply", action="store_true", help="copy the new files")
    parser.add_argument("--replace", nargs="+", default=[], metavar="NAME",
                        help="with --apply, also replace these changed files, after backing them up")
    args = parser.parse_args(argv)
    replace = sorted(set(args.replace))
    try:
        if replace and not args.apply:
            raise InstallError("--replace only works together with --apply")
        states = compare(source, args.target)
        check_replacements(replace, states)
        backup = apply(source, args.target, states, replace) if args.apply else None
        if args.apply:
            states = compare(source, args.target)
    except (InstallError, OSError) as error:
        print(f"install_rules: {error}", file=sys.stderr)
        return 2
    print(f"from {source}\nto   {args.target}\n")
    for name, state in states.items():
        print(f"{state:<10}{name:<20}{NOTES[state]}")
    if backup:
        print(f"\nThe replaced files are in {backup}")
    return int(any(state in ("changed", "link") for state in states.values()))


if __name__ == "__main__":
    raise SystemExit(main())
