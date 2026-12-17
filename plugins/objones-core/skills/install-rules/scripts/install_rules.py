#!/usr/bin/env python3
"""Copy this plugin's rule files into ~/.claude/rules, which is the only place Claude Code loads them from.

Without --add or --replace it lists each file as new, changed, identical, link or yours, and writes nothing.
Exit codes: 0 everything is installed, 1 some files are new or differ and were left alone, 2 could not run or stopped
partway (the lines already printed say what was written).
"""
from __future__ import annotations

import argparse
import os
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
    """The request can't be carried out."""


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


def chosen(flag: str, names: list[str], wanted: str, states: dict[str, str]) -> list[str]:
    """Return the names once each, or raise if one is not in the state the flag is for."""
    for name in names:
        if states.get(name) != wanted:
            raise InstallError(f"can't {flag} {name}: {NOTES.get(states.get(name, ''), 'no such rule file')}")
    return sorted(set(names))


def write(source: Path, target: Path, add: list[str], replace: list[str]) -> None:
    """Copy the chosen files, saying so after each one, so a failure halfway leaves a record."""
    if target.is_symlink():
        raise InstallError(f"{target} is a symbolic link. To write to the folder it points at, "
                           f"run this again with --target {target.resolve()}")
    target.mkdir(parents=True, exist_ok=True)
    if replace:
        # Beside the rules folder: Claude Code loads every .md file inside it, subfolders included.
        backup = target.parent / f"rules-backup-{datetime.now():%Y%m%d-%H%M%S}"
        backup.mkdir()
        for name in replace:
            shutil.copy2(target / name, backup / name)
        print(f"backed up the old files to {backup}")
    for verb, names in (("added", add), ("replaced", replace)):
        for name in names:
            shutil.copyfile(source / name, target / name)
            print(f"{verb} {name}")


def default_target() -> Path:
    return Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude") / "rules"


def main(argv: list[str] | None = None, source: Path = RULES) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--target", type=Path, default=default_target(),
                        help="default: rules/ in CLAUDE_CONFIG_DIR if that is set, otherwise ~/.claude/rules")
    parser.add_argument("--add", nargs="*", metavar="NAME", help="copy these new files, or every new file if none is named")
    parser.add_argument("--replace", nargs="+", default=[], metavar="NAME",
                        help="replace these changed files, after backing them up")
    args = parser.parse_args(argv)
    try:
        states = compare(source, args.target)
        every_new = [name for name, state in states.items() if state == "new"]
        add = every_new if args.add == [] else chosen("add", args.add or [], "new", states)
        replace = chosen("replace", args.replace, "changed", states)
        if add or replace:
            write(source, args.target, add, replace)
            states = compare(source, args.target)
    except (InstallError, OSError) as error:
        print(f"install_rules: {error}", file=sys.stderr)
        return 2
    print(f"from {source}\nto   {args.target}\n")
    for name, state in states.items():
        print(f"{state:<10}{name:<20}{NOTES[state]}")
    return int(any(state in ("new", "changed", "link") for state in states.values()))


if __name__ == "__main__":
    raise SystemExit(main())
