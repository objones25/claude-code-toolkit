# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Submit one workshop signup. Input: {"name": ..., "email": ...}. The outbox file stands in for the service."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

OUTBOX = Path(__file__).resolve().parents[1] / "outbox.jsonl"


def emit(status: str, code: int, **fields) -> int:
    print(json.dumps({"status": status, "done": [], "planned": [], "residue": [], "drift": [], "error": None, **fields}))
    return code


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, type=Path)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)
    data = json.loads(args.input.read_text(encoding="utf-8"))
    if not all(isinstance(data.get(key), str) and data[key] for key in ("name", "email")):
        return emit("error", 2, error="input needs 'name' and 'email'")
    if not OUTBOX.is_file():
        return emit("drift", 3, drift=[{"check": "outbox", "expected": "outbox.jsonl exists", "found": "missing"}])
    sent = [json.loads(line)["email"] for line in OUTBOX.read_text(encoding="utf-8").splitlines()]
    steps = [] if data["email"] in sent else [{"step": "submit_signup", "detail": f"{data['name']} <{data['email']}>"}]
    if args.dry_run:
        return emit("planned", 0, planned=steps)
    if steps:
        with OUTBOX.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps({"name": data["name"], "email": data["email"]}) + "\n")
    return emit("complete", 0, done=steps)


if __name__ == "__main__":
    sys.exit(main())
