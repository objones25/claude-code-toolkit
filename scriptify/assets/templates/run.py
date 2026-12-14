# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml==6.0.2"]
# ///
"""Add lines to a text file. Sample task: replace the parts marked REPLACE and keep the rest.

Started by registry.py run. Prints one JSON object to stdout; anything else goes to stderr.
Exit codes: 0 complete or planned, 1 error, 2 bad input, 3 drift, 4 partial.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import yaml

CONFIG = Path(__file__).with_name("config.yaml")


class BadInput(Exception):
    """The input cannot be used. Exits 2."""


class Drift(Exception):
    """The environment is not what this script expects. Exits 3, before any action."""

    def __init__(self, check: str, expected: str, found: str) -> None:
        super().__init__(check)
        self.detail = {"check": check, "expected": expected, "found": found}


def parse_input(data: dict) -> tuple[Path, list[str | None]]:
    """REPLACE: check the input and fill in answers. An answer is keyed by the id of its residue item."""
    target, lines = data.get("target"), data.get("lines")
    if not isinstance(target, str) or not isinstance(lines, list):
        raise BadInput("input needs 'target' (a path) and 'lines' (a list)")
    if not all(line is None or isinstance(line, str) for line in lines):
        raise BadInput("each line must be text, or null when unknown")
    answers = data.get("answers", {})
    return Path(target), [answers.get(f"line-{n}") if line is None else line for n, line in enumerate(lines, start=1)]


def check_environment(target: Path, config: dict) -> None:
    """REPLACE: check everything the script relies on. Raise Drift here, never after acting."""
    expected = config["expected_header"]
    found = target.read_text(encoding="utf-8").split("\n")[0] if target.is_file() else "no such file"
    if found != expected:
        raise Drift("target_header", expected, found)


def find_work(target: Path, lines: list[str | None]) -> tuple[list[str], list[dict]]:
    """REPLACE: decide what is left to do, skipping what is already done, and what needs an answer."""
    present = set(target.read_text(encoding="utf-8").splitlines())
    todo = list(dict.fromkeys(line for line in lines if line is not None and line not in present))
    residue = [{"id": f"line-{n}", "kind": "missing_value", "step": f"add_line_{n}",
                "reason": "the input has no text for this line", "context": {"position": n, "of": len(lines)}}
               for n, line in enumerate(lines, start=1) if line is None]
    return todo, residue


def act(target: Path, line: str) -> None:
    """REPLACE: do one step for real."""
    text = target.read_text(encoding="utf-8")
    separator = "" if text.endswith("\n") else "\n"
    target.write_text(f"{text}{separator}{line}\n", encoding="utf-8")


def emit(status: str, code: int, **fields) -> int:
    print(json.dumps({"status": status, "done": [], "planned": [], "residue": [], "drift": [], "error": None, **fields}))
    return code


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, type=Path)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)
    try:
        target, lines = parse_input(json.loads(args.input.read_text(encoding="utf-8")))
        check_environment(target, yaml.safe_load(CONFIG.read_text(encoding="utf-8")))
    except BadInput as error:
        return emit("error", 2, error=str(error))
    except Drift as drift:
        return emit("drift", 3, drift=[drift.detail])

    todo, residue = find_work(target, lines)
    steps = [{"step": "add_line", "detail": line} for line in todo]
    if args.dry_run:
        return emit("planned", 0, planned=steps, residue=residue)
    for line in todo:
        act(target, line)
    return emit("partial", 4, done=steps, residue=residue) if residue else emit("complete", 0, done=steps)


if __name__ == "__main__":
    sys.exit(main())
