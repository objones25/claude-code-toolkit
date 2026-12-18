"""The PostToolUse hook reports linter findings for an edited paper file, and stays quiet otherwise."""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

HOOK = Path(__file__).resolve().parents[1] / "paper_lint_on_edit.py"
PAPER = "\\documentclass{article}\n\\begin{document}\n\\begin{abstract}\nShort.\n\\end{abstract}\n{body}\n\\end{document}\n"


def run(file_path: Path | str, env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    event = {"hook_event_name": "PostToolUse", "tool_name": "Edit", "tool_input": {"file_path": str(file_path)}}
    return subprocess.run([sys.executable, str(HOOK)], input=json.dumps(event), capture_output=True, text=True,
                          check=False, env={**os.environ, **(env or {})}, timeout=30)


def context(result: subprocess.CompletedProcess[str]) -> str:
    assert result.returncode == 0, result.stderr
    if not result.stdout.strip():
        return ""
    return json.loads(result.stdout)["hookSpecificOutput"]["additionalContext"]


def test_reports_findings_for_an_edited_paper(tmp_path):
    paper = tmp_path / "main.tex"
    paper.write_text(PAPER.replace("{body}", "It isn't done."), encoding="utf-8")
    text = context(run(paper))
    assert "L.7" in text and "main.tex:6" in text


def test_clean_paper_produces_no_output(tmp_path):
    paper = tmp_path / "main.tex"
    paper.write_text(PAPER.replace("{body}", ""), encoding="utf-8")
    assert context(run(paper)) == ""


def test_tex_that_is_not_a_paper_is_ignored(tmp_path):
    worksheet = tmp_path / "worksheet.tex"
    worksheet.write_text("\\documentclass{article}\n\\begin{document}\nIt isn't a paper.\n\\end{document}\n", encoding="utf-8")
    assert context(run(worksheet)) == ""


def test_section_file_of_a_paper_is_checked(tmp_path):
    (tmp_path / "main.tex").write_text(PAPER.replace("{body}", "\\input{sections/intro}"), encoding="utf-8")
    (tmp_path / "sections").mkdir()
    intro = tmp_path / "sections" / "intro.tex"
    intro.write_text("We don't stop.\n", encoding="utf-8")
    assert "L.7" in context(run(intro))


def test_bib_files_are_checked(tmp_path):
    bib = tmp_path / "refs.bib"
    bib.write_text("@article{a, title={T}, author={X}, year={2020}}\n@article{a, title={U}, author={Y}, year={2021}}\n",
                   encoding="utf-8")
    assert "C.11" in context(run(bib))


def test_other_files_are_ignored(tmp_path):
    script = tmp_path / "train.py"
    script.write_text("print('x')\n", encoding="utf-8")
    assert context(run(script)) == ""


def test_switched_off_by_environment(tmp_path):
    paper = tmp_path / "main.tex"
    paper.write_text(PAPER.replace("{body}", "It isn't done."), encoding="utf-8")
    assert context(run(paper, {"PAPER_LINT_HOOK": "off"})) == ""


def test_lab_profile_from_environment(tmp_path):
    bib = tmp_path / "refs.bib"
    bib.write_text("@article{a, title={T}, author={X}, booktitle={CVPR}, year={2020}}\n", encoding="utf-8")
    assert "C.4" not in context(run(bib))
    assert "C.4" in context(run(bib, {"PAPER_LINT_PROFILE": "lab"}))


def test_unreadable_bib_is_reported_not_hidden(tmp_path):
    bib = tmp_path / "refs.bib"
    bib.write_text("@article{a, title={never {closed, year=2020}\n", encoding="utf-8")
    assert "could not check" in context(run(bib))


def test_long_output_is_truncated(tmp_path):
    paper = tmp_path / "main.tex"
    paper.write_text(PAPER.replace("{body}", "\n\n".join("It isn't. We don't." for _ in range(300))), encoding="utf-8")
    text = context(run(paper))
    assert len(text) < 4000
    assert "more" in text


def test_unknown_profile_is_reported(tmp_path):
    bib = tmp_path / "refs.bib"
    bib.write_text("@article{a, title={T}, author={X}, year={2020}}\n", encoding="utf-8")
    assert "PAPER_LINT_PROFILE" in context(run(bib, {"PAPER_LINT_PROFILE": "strict"}))


def test_profile_name_is_case_insensitive(tmp_path):
    bib = tmp_path / "refs.bib"
    bib.write_text("@article{a, title={T}, author={X}, booktitle={CVPR}, year={2020}}\n", encoding="utf-8")
    assert "C.4" in context(run(bib, {"PAPER_LINT_PROFILE": "Lab"}))
