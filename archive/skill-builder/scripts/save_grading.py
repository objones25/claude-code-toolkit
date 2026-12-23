#!/usr/bin/env python3
"""Turn a skill-grader reply into the grading.json that skill-creator's benchmark and viewer read.

Usage:
  save_grading.py OUT < REPLY

The grader gives a verdict and evidence for each expectation. This works out `passed` and the totals.

Exit codes: 0 saved, 2 the reply could not be used, and nothing was written.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

VERDICTS = ("pass", "fail", "unverified")


def find_reply(text: str) -> dict:
    """The first JSON object in the text that has expectations. Graders sometimes add words around it."""
    decoder = json.JSONDecoder()
    start = text.find("{")
    while start != -1:
        try:
            found, _ = decoder.raw_decode(text, start)
        except json.JSONDecodeError:
            found = None
        if isinstance(found, dict) and "expectations" in found:
            return found
        start = text.find("{", start + 1)
    raise ValueError("no JSON object with expectations in the reply")


def grading(text: str) -> dict:
    """The reply with `passed` and a summary added. Raises ValueError if a verdict is missing or unusable."""
    reply = find_reply(text)
    entries = reply["expectations"]
    if not isinstance(entries, list) or not entries:
        raise ValueError("expectations must be a non-empty list")
    for number, entry in enumerate(entries, 1):
        if not isinstance(entry, dict) or not entry.get("text") or not entry.get("evidence"):
            raise ValueError(f"expectation {number} needs text and evidence")
        if entry.get("verdict") not in VERDICTS:
            raise ValueError(f"expectation {number} has verdict {entry.get('verdict')!r}, not one of {', '.join(VERDICTS)}")
    verdicts = [entry["verdict"] for entry in entries]
    passed = verdicts.count("pass")
    return {
        **reply,
        "expectations": [{**entry, "passed": entry["verdict"] == "pass"} for entry in entries],
        "summary": {"passed": passed, "failed": verdicts.count("fail"), "unverified": verdicts.count("unverified"),
                    "total": len(verdicts), "pass_rate": passed / len(verdicts)},
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("out", type=Path, help="where to write grading.json")
    args = parser.parse_args()
    try:
        result = grading(sys.stdin.read())
        args.out.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    except (ValueError, OSError) as exc:
        print(f"could not save the grading: {exc}", file=sys.stderr)
        return 2
    summary = result["summary"]
    print(f"{summary['passed']} of {summary['total']} passed, {summary['failed']} failed, {summary['unverified']} unverified")
    for problem in result.get("problems") or []:
        print(f"problem no expectation caught: {problem}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
