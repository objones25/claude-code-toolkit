#!/usr/bin/env python3
"""Install this repo's rules/ into ~/.claude/rules/objones/ (or $CLAUDE_CONFIG_DIR/rules/objones/).

    python3 scripts/install_rules.py              copy the rules; rerun after updating to refresh
    python3 scripts/install_rules.py --link       symlink the folder to this clone instead
    python3 scripts/install_rules.py --uninstall  remove what an earlier run installed

A plugin cannot ship rules, so this script does it. It only ever replaces its own folder:
a copy carries a marker file, and a folder without one is left alone with an error.
Replacing the whole folder also removes rules that were deleted upstream.
Standard library only.
"""
from __future__ import annotations

import argparse
import os
import shutil
import sys
from pathlib import Path

FOLDER = "objones"
MARKER = ".installed-by-objones"
SOURCE = Path(__file__).resolve().parent.parent / "rules"


class InstallError(Exception):
    """Something is in the way; the message says what and how to fix it."""


def target_dir() -> Path:
    config = os.environ.get("CLAUDE_CONFIG_DIR", "").strip()
    base = Path(config).expanduser() if config else Path.home() / ".claude"
    return base / "rules" / FOLDER


def remove(target: Path) -> None:
    """Remove a symlink or a folder this script copied; refuse anything else."""
    if target.is_symlink():
        target.unlink()
    elif target.is_dir():
        if not (target / MARKER).is_file():
            raise InstallError(f"{target} exists but was not installed by this script (no {MARKER} in it). "
                               "Move it away or delete it yourself, then run this again.")
        shutil.rmtree(target)
    elif target.exists():
        raise InstallError(f"{target} is a file. Move it away or delete it yourself, then run this again.")


def install(source: Path, target: Path, *, link: bool) -> str:
    rules = sorted(source.glob("*.md"))
    if not rules:
        raise InstallError(f"No rules found in {source}. Run this script from a full clone of the repo.")
    remove(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    if link:
        target.symlink_to(source, target_is_directory=True)
        return f"Linked {target} -> {source} ({len(rules)} rules). Edits in the clone take effect in new sessions."
    target.mkdir()
    for rule in rules:
        shutil.copy2(rule, target / rule.name)
    (target / MARKER).write_text("Installed by scripts/install_rules.py. Rerunning it replaces this folder.\n")
    return f"Copied {len(rules)} rules to {target}. Rerun after updating the repo to refresh them."


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Install the rules into ~/.claude/rules/objones/.")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--link", action="store_true", help="symlink to this clone instead of copying")
    group.add_argument("--uninstall", action="store_true", help="remove the installed rules")
    args = parser.parse_args(argv)
    target = target_dir()
    try:
        if args.uninstall:
            if not (target.exists() or target.is_symlink()):
                print(f"Nothing to remove at {target}.")
                return 0
            remove(target)
            print(f"Removed {target}.")
        else:
            print(install(SOURCE, target, link=args.link))
    except (InstallError, OSError) as error:
        print(f"install_rules: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
