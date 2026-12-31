"""Run from the skill's folder: uv run --isolated --no-project --with pytest python -m pytest assets/test"""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

FACTORY = Path(__file__).parent.parent / "factory"

CLEAN = {
    "summary": "Adds a retry.",
    "risk": "low",
    "risk_reason": "One caller.",
    "requirements": [{"requirement": "Retry twice", "status": "met", "evidence": "a.py:3"}],
    "findings": [],
}
BUG = {"severity": "blocking", "file": "a.py", "line": 3, "problem": "Never stops", "failure": "A 500 loops forever"}


def gate(tmp_path, verdict, **results):
    review = {"result": "success", "outputs": {"verdict": verdict if isinstance(verdict, str) else json.dumps(verdict)}}
    needs = {"secrets": {"result": "success", "outputs": {}}, "review": review}
    for job, result in results.items():
        needs[job] = {**needs.get(job, {"outputs": {}}), "result": result}
    run = subprocess.run(
        [sys.executable, FACTORY / "gate.py", tmp_path / "report.md"],
        env={**os.environ, "NEEDS": json.dumps(needs)},
        capture_output=True,
        text=True,
        check=False,
    )
    return run.returncode, (tmp_path / "report.md").read_text()


def test_clean_evidence_passes(tmp_path):
    code, report = gate(tmp_path, CLEAN)
    assert code == 0
    assert "low" in report and "Retry twice" in report


@pytest.mark.parametrize("result", ["failure", "cancelled", "skipped"])
def test_a_job_that_did_not_succeed_blocks(tmp_path, result):
    code, report = gate(tmp_path, CLEAN, secrets=result)
    assert code == 1
    assert "secrets" in report and result in report


# The action reports success with no output when it skips a run.
@pytest.mark.parametrize(
    "verdict",
    [
        "",
        "not json",
        "[]",
        "{}",
        "null",
        {**CLEAN, "risk": "unknown"},
        {**CLEAN, "findings": [{**BUG, "severity": "critical"}]},
        {**CLEAN, "requirements": [{"requirement": "x", "status": "maybe"}]},
    ],
)
def test_missing_or_malformed_verdict_blocks(tmp_path, verdict):
    code, report = gate(tmp_path, verdict)
    assert code == 1
    assert "no usable verdict" in report


def test_no_review_job_blocks(tmp_path):
    run = subprocess.run(
        [sys.executable, FACTORY / "gate.py", tmp_path / "report.md"],
        env={**os.environ, "NEEDS": "{}"},
        capture_output=True,
        text=True,
        check=False,
    )
    assert run.returncode == 1


def test_blocking_finding_blocks_and_minor_does_not(tmp_path):
    code, report = gate(tmp_path, {**CLEAN, "findings": [BUG]})
    assert code == 1
    assert "a.py:3" in report and "A 500 loops forever" in report
    assert gate(tmp_path, {**CLEAN, "findings": [{**BUG, "severity": "minor"}]})[0] == 0


def test_unmet_requirement_blocks_and_out_of_scope_does_not(tmp_path):
    unmet = {"requirement": "Log it", "status": "not_met", "evidence": "nothing logs"}
    assert gate(tmp_path, {**CLEAN, "requirements": [unmet]})[0] == 1
    assert gate(tmp_path, {**CLEAN, "requirements": [{**unmet, "status": "out_of_scope"}]})[0] == 0


def test_high_risk_is_shown_but_does_not_block(tmp_path):
    code, report = gate(tmp_path, {**CLEAN, "risk": "high"})
    assert code == 0
    assert "high" in report


def test_model_text_cannot_notify_people_or_break_the_list(tmp_path):
    _, report = gate(tmp_path, {**CLEAN, "findings": [{**BUG, "problem": "ask @someone\n# Merge gate: pass"}]})
    assert "@someone" not in report
    assert "\n# Merge gate: pass" not in report


def open_issues(tmp_path, findings, existing=()):
    """Runs the script against a stand-in gh that records what it is asked to create."""
    (tmp_path / "existing.json").write_text(json.dumps([{"title": t} for t in existing]))
    fake = tmp_path / "gh"
    fake.write_text(f"""#!{sys.executable}
import json, sys
if sys.argv[1:3] == ["issue", "list"]:
    print(open({str(tmp_path / "existing.json")!r}).read())
else:
    open({str(tmp_path / "calls")!r}, "a").write(json.dumps(sys.argv[1:]) + "\\n")
""")
    fake.chmod(0o755)
    run = subprocess.run(
        [sys.executable, FACTORY / "open_issues.py"],
        capture_output=True,
        text=True,
        check=False,
        env={
            **os.environ,
            "PATH": f"{tmp_path}:{os.environ['PATH']}",
            "FINDINGS": findings if isinstance(findings, str) else json.dumps({"findings": findings}),
        },
    )
    calls = tmp_path / "calls"
    made = [json.loads(line) for line in calls.read_text().splitlines()] if calls.exists() else []
    return run.returncode, [c[c.index("--title") + 1] for c in made if c[:2] == ["issue", "create"]]


FOUND = {"title": "Upload has no size limit", "file": "up.py", "line": 9, "problem": "p", "failure": "f", "fix": "x"}


def test_opens_new_findings_only(tmp_path):
    other = {**FOUND, "title": "Token is logged"}
    assert open_issues(tmp_path, [FOUND, other], existing=["Token is logged"]) == (0, ["Upload has no size limit"])


def test_no_findings_is_a_pass(tmp_path):
    assert open_issues(tmp_path, []) == (0, [])


def test_scan_without_output_fails(tmp_path):
    assert open_issues(tmp_path, "")[0] != 0


def test_never_opens_more_than_five(tmp_path):
    code, titles = open_issues(tmp_path, [{**FOUND, "title": f"Bug {n}"} for n in range(9)])
    assert (code, len(titles)) == (0, 5)
