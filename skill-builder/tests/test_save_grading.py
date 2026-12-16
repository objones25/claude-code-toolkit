"""save_grading.py turns a skill-grader reply into the grading.json that skill-creator's tools read."""
from __future__ import annotations

import json
import subprocess
import sys

import pytest
from conftest import SCRIPTS


def entry(text, verdict, evidence="a.md: 'x'"):
    return {"text": text, "verdict": verdict, "evidence": evidence}


REPLY = {
    "expectations": [entry("a", "pass"), entry("b", "fail"), entry("c", "unverified"), entry("d", "pass")],
    "problems": ["the total is wrong"],
    "weak_expectations": [{"text": "a", "why": "w", "better": "b"}],
}


def save(reply: str, out):
    return subprocess.run([sys.executable, str(SCRIPTS / "save_grading.py"), str(out)], input=reply,
                          capture_output=True, text=True, timeout=60)


def test_works_out_passed_and_the_summary(tmp_path):
    out = tmp_path / "grading.json"
    result = save(json.dumps(REPLY), out)
    assert result.returncode == 0, result.stderr
    saved = json.loads(out.read_text(encoding="utf-8"))
    assert [e["passed"] for e in saved["expectations"]] == [True, False, False, True]
    assert saved["summary"] == {"passed": 2, "failed": 1, "unverified": 1, "total": 4, "pass_rate": 0.5}
    assert saved["problems"] == REPLY["problems"]
    assert saved["weak_expectations"] == REPLY["weak_expectations"]


@pytest.mark.parametrize("wrapped", ["Here it is:\n\n{}", "```json\n{}\n```", "The sum {{of rows}} is off.\n{}\nDone."])
def test_finds_the_json_inside_other_text(tmp_path, wrapped):
    out = tmp_path / "grading.json"
    assert save(wrapped.format(json.dumps(REPLY)), out).returncode == 0
    assert len(json.loads(out.read_text(encoding="utf-8"))["expectations"]) == 4


def test_prints_the_score_and_the_problems(tmp_path):
    printed = save(json.dumps(REPLY), tmp_path / "grading.json").stdout
    assert "2 of 4 passed, 1 failed, 1 unverified" in printed
    assert "the total is wrong" in printed


@pytest.mark.parametrize("reply", [
    "",
    "no json here",
    "{}",
    json.dumps({"expectations": []}),
    json.dumps({"expectations": ["a"]}),
    json.dumps({"expectations": [entry("a", "maybe")]}),
    json.dumps({"expectations": [entry("a", "pass", evidence="")]}),
    json.dumps({"expectations": [{"verdict": "pass", "evidence": "e"}]}),
])
def test_refuses_a_reply_it_cannot_use(tmp_path, reply):
    out = tmp_path / "grading.json"
    result = save(reply, out)
    assert result.returncode == 2
    assert result.stderr.strip()
    assert "Traceback" not in result.stderr
    assert not out.exists()
