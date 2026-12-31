"""Merge gate: exits 1 unless every job passed and the review left a clean verdict.

Reads the workflow's `needs` context as JSON from NEEDS and writes the reasons to the file named in argv[1].
"""

import json
import os
import sys
from pathlib import Path

RISKS = {"low", "medium", "high"}
SEVERITIES = {"blocking", "minor"}
STATUSES = {"met", "not_met", "out_of_scope"}


def plain(text):
    """Model text on one line, with mentions broken so that a comment notifies nobody."""
    return " ".join(str(text).split()).replace("@", "@\u200b")


def read_verdict(raw):
    """The review's verdict. Raises ValueError, KeyError or TypeError unless it has every field the gate reads."""
    verdict = json.loads(raw)
    known = (
        verdict["risk"] in RISKS
        and all(f["severity"] in SEVERITIES for f in verdict["findings"])
        and all(r["status"] in STATUSES for r in verdict["requirements"])
    )
    if not known:
        raise ValueError("unknown risk, severity or status")
    lines = [
        f"**Risk: {verdict['risk']}.** {plain(verdict['risk_reason'])}",
        "",
        plain(verdict["summary"]),
        "",
        *(
            f"- Requirement {r['status'].replace('_', ' ')}: {plain(r['requirement'])} ({plain(r['evidence'])})"
            for r in verdict["requirements"]
        ),
        *(
            f"- {f['severity'].capitalize()}: `{plain(f['file'])}:{f['line']}` {plain(f['problem'])}. {plain(f['failure'])}"
            for f in verdict["findings"]
        ),
    ]
    return verdict, lines


def judge(needs):
    """The reasons to block, and the evidence to show."""
    reasons = [f"Job `{name}` ended as {job['result']}" for name, job in needs.items() if job["result"] != "success"]
    try:
        verdict, evidence = read_verdict(needs["review"]["outputs"]["verdict"])
    except (ValueError, KeyError, TypeError) as error:
        # The Claude action can skip a run and still report success, so an absent verdict has to block.
        return [*reasons, f"The review left no usable verdict ({type(error).__name__})"], []
    blocking = sum(f["severity"] == "blocking" for f in verdict["findings"])
    unmet = sum(r["status"] == "not_met" for r in verdict["requirements"])
    if blocking:
        reasons.append(f"{blocking} blocking finding(s)")
    if unmet:
        reasons.append(f"{unmet} requirement(s) not met")
    return reasons, evidence


def main():
    reasons, evidence = judge(json.loads(os.environ["NEEDS"]))
    report = [f"## Merge gate: {'blocked' if reasons else 'pass'}", "", *(f"- {r}" for r in reasons), "", *evidence]
    Path(sys.argv[1]).write_text("\n".join(report) + "\n", encoding="utf-8")
    sys.exit(1 if reasons else 0)


if __name__ == "__main__":
    main()
