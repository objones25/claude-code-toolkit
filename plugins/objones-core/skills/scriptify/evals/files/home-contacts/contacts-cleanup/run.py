# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml==6.0.2"]
# ///
"""Rewrite the phone column of a contacts CSV as +1XXXXXXXXXX.

Input: {"source": path, "output": path, "answers": {"row-2": "+1..."}}
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from pathlib import Path

import yaml

CONFIG = Path(__file__).with_name("config.yaml")


def emit(status: str, code: int, **fields) -> int:
    print(json.dumps({"status": status, "done": [], "planned": [], "residue": [], "drift": [], "error": None, **fields}))
    return code


def normalise(phone: str, patterns: list[str]) -> str | None:
    for pattern in patterns:
        match = re.fullmatch(pattern, phone.strip())
        if match:
            return "+1" + "".join(match.groups())
    return None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, type=Path)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)
    config = yaml.safe_load(CONFIG.read_text(encoding="utf-8"))
    data = json.loads(args.input.read_text(encoding="utf-8"))
    if not all(isinstance(data.get(key), str) for key in ("source", "output")):
        return emit("error", 2, error="input needs 'source' and 'output' paths")
    with open(data["source"], newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        columns, rows = list(reader.fieldnames or []), list(reader)
    column = config["phone_column"]
    if column not in columns:
        return emit("drift", 3, drift=[{"check": "phone_column", "expected": column, "found": ", ".join(columns)}])

    steps, residue = [], []
    for number, row in enumerate(rows, start=1):
        raw = row[column]
        row[column] = data.get("answers", {}).get(f"row-{number}") or normalise(raw, config["phone_patterns"]) or ""
        if row[column]:
            steps.append({"step": "normalise_phone", "detail": f"row {number}"})
        else:
            residue.append({"id": f"row-{number}", "kind": "unrecognized_phone_format", "step": f"normalise_row_{number}",
                            "reason": "no pattern in config.yaml matches", "context": {"row": number, "phone": raw}})
    if args.dry_run:
        return emit("planned", 0, planned=steps, residue=residue)
    with open(data["output"], "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)
    return emit("partial", 4, done=steps, residue=residue) if residue else emit("complete", 0, done=steps)


if __name__ == "__main__":
    sys.exit(main())
