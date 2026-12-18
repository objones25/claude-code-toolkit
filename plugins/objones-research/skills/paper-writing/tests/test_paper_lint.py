"""Each check in paper_lint.py flags a bad snippet and passes a clean one."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import paper_lint

TEMPLATE = ROOT / "assets" / "templates"


def rules(text: str, **kwargs) -> set[str]:
    return {f.rule for f in paper_lint.lint_tex(text, **kwargs)}


def bib_rules(text: str, **kwargs) -> set[str]:
    return {f.rule for f in paper_lint.lint_bib(text, **kwargs)}


def doc(body: str) -> str:
    return "\\documentclass{article}\n\\begin{document}\n" + body + "\n\\end{document}\n"


# One bad snippet per rule. The clean twin below each must not raise that rule.
BAD_AND_CLEAN = [
    ("L.7", "Our method isn't slow.", "Our method is not slow."),
    ("L.7", "It's fast.", "The model's speed is high."),
    ("L.2", "We delve into scaling.", "We study scaling."),
    ("L.5", "We propose a novel loss.", "We propose a new loss."),
    ("L.10", "It is widely believed that depth helps.",
     "It is widely believed that depth helps~\\citep{he2016}."),
    ("T.2", "Small models, ie. under 1B parameters, fail.", "Small models, i.e., under 1B parameters, fail."),
    ("T.2", "Many tasks, eg classification, work.", "Many tasks, e.g., classification, work."),
    ("N.1", "Accuracy is 81.23\\% on ImageNet.", "Accuracy is 81.2\\% on ImageNet."),
    ("C.6", "as shown in prior work\\citep{he2016}.", "as shown in prior work~\\citep{he2016}."),
    ("C.1", "\\citep{he2016} show that depth helps.", "\\citet{he2016} show that depth helps."),
    ("S.4", "\\section{Method}\nText here.\n\\subsection{Setup}\nText.\n\\subsubsection{Details}\nMore.",
     "\\section{Method}\nText here.\n\\subsection{Setup}\nText.\n\\subsection{Details}\nMore."),
    ("S.4", "\\section{A Very Long Section Title Here}\nText.", "\\section{Method}\nText."),
]


@pytest.mark.parametrize(("rule", "bad", "clean"), BAD_AND_CLEAN)
def test_rule_flags_bad_and_passes_clean(rule, bad, clean):
    assert rule in rules(doc(bad))
    assert rule not in rules(doc(clean))


def test_contraction_check_ignores_comments_and_possessives():
    assert "L.7" not in rules(doc("% don't flag this comment\nThe network's depth is 50."))


def test_banned_words_ignore_command_arguments():
    assert "L.5" not in rules(doc("See Figure~\\ref{fig:novel}."))


def test_a_couple_of_dashes_is_fine_but_many_are_not():
    two = "A---B. C---D."
    many = "A---B. C---D. E---F. G \u2014 H."
    assert "L.9" not in rules(doc(two))
    assert "L.9" in rules(doc(many))


def test_numeric_ranges_are_not_dashes():
    assert "L.9" not in rules(doc("Pages 1--5, 6--9, 10--12 and 13--20 hold results."))


def test_long_paragraph_is_flagged_and_normal_one_is_not():
    long_par = " ".join(["word"] * 120)
    normal = " ".join(["word"] * 65)
    assert "S.2" in rules(doc(long_par), words_per_line=10)
    assert "S.2" not in rules(doc(normal), words_per_line=10)


def test_short_paragraph_is_flagged():
    short = " ".join(["word"] * 65) + "\n\nTiny one.\n\n" + " ".join(["word"] * 65)
    assert "S.2" in rules(doc(short), words_per_line=10)


def test_paragraph_length_skips_floats_and_citations():
    long_cites = "Short text " + " ".join(f"\\citep{{k{i}}}" for i in range(200)) + " " + " ".join(["w"] * 60)
    assert "S.2" not in rules(doc(long_cites), words_per_line=10)
    table = "\\begin{table}\n" + " ".join(["cell"] * 300) + "\n\\end{table}"
    assert "S.2" not in rules(doc(" ".join(["word"] * 60) + "\n\n" + table), words_per_line=10)


def test_abstract_length():
    long_abstract = "\\begin{abstract}\n" + " ".join(["word"] * 300) + "\n\\end{abstract}"
    ok_abstract = "\\begin{abstract}\n" + " ".join(["word"] * 180) + "\n\\end{abstract}"
    assert "S.3" in rules(doc(long_abstract))
    assert "S.3" not in rules(doc(ok_abstract))


def test_section_with_a_single_subsection():
    one = "\\section{Method}\nText.\n\\subsection{Setup}\nText.\n\\section{Results}\nText."
    two = "\\section{Method}\nText.\n\\subsection{Setup}\nText.\n\\subsection{Loss}\nText.\n\\section{Results}\nText."
    assert "S.11" in rules(doc(one))
    assert "S.11" not in rules(doc(two))


def test_related_work_right_after_intro_is_flagged():
    early = "\\section{Introduction}\nA.\n\\section{Related Work}\nB.\n\\section{Method}\nC.\n\\section{Conclusion}\nD."
    late = "\\section{Introduction}\nA.\n\\section{Method}\nC.\n\\section{Related Work}\nB.\n\\section{Conclusion}\nD."
    assert "S.1" in rules(doc(early))
    assert "S.1" not in rules(doc(late))


def test_related_work_uses_paragraphs_not_subsections():
    sub = "\\section{Related Work}\n\\subsection{Vision}\nA.\n\\subsection{Language}\nB."
    par = "\\section{Related Work}\n\\paragraph{Vision.} A.\n\\paragraph{Language.} B."
    assert "C.2" in rules(doc(sub))
    assert "C.2" not in rules(doc(par))


def test_undefined_abbreviation():
    assert "T.1" in rules(doc("We train an MLP on the data."))
    assert "T.1" not in rules(doc("We train a multilayer perceptron (MLP). The MLP is small."))
    assert "T.1" not in rules(doc("We compare to CLIP~\\citep{radford2021}."))


def test_mixed_number_formats():
    assert "N.2" in rules(doc("We get $82.8$ and 81.2 points."))
    assert "N.2" not in rules(doc("We get 82.8 and 81.2 points."))


def test_eg_italic_must_be_consistent():
    assert "T.3" in rules(doc("Tasks, \\textit{e.g.}, A. Others, e.g., B."))
    assert "T.3" not in rules(doc("Tasks, e.g., A. Others, e.g., B."))


def test_section_holding_only_a_float():
    only_table = "\\section{Extra Results}\n\\begin{table}\nx\n\\end{table}\n\\section{More}\n" + " ".join(["w"] * 30)
    assert "SUB.4" in rules(doc(only_table))


def test_submit_stage_flags_leftover_comments_and_todos():
    text = doc("% old idea\nText \\todo{fix}. TODO check.")
    assert {"SUB.8", "A.6"} <= rules(text, stage="submit")
    assert not {"SUB.8", "A.6"} & rules(text, stage="draft")


def test_input_of_section_files_is_flagged():
    assert "P.3" in rules(doc("\\input{sections/intro}"))
    assert "P.3" not in rules(doc("\\begin{table}\\input{tables/main}\\end{table}"))


def test_lab_profile_rules_only_run_with_lab_profile():
    text = doc("\\appendix\n\\section{Supplementary Material}\nText.")
    assert "A.8" in rules(text, profile="lab")
    assert "A.8" not in rules(text, profile="core")


def test_lab_reference_count():
    few = doc(" ".join(f"\\citep{{k{i}}}." for i in range(10)))
    many = doc(" ".join(f"Word~\\citep{{k{i}}}." for i in range(61)))
    assert "C.10" in rules(few, profile="lab")
    assert "C.10" not in rules(many, profile="lab")


def test_citation_order_uses_bib_years():
    bib = paper_lint.parse_bib("@article{a, title={A}, author={X}, year={2024}}\n@article{b, title={B}, author={Y}, year={2019}}")
    assert "C.1" in rules(doc("Prior work~\\citep{a,b}."), bib=bib)
    assert "C.1" not in rules(doc("Prior work~\\citep{b,a}."), bib=bib)


def test_findings_report_line_numbers():
    [finding] = [f for f in paper_lint.lint_tex(doc("Fine.\nIt isn't."), path="x.tex") if f.rule == "L.7"]
    assert finding.line == 4
    assert finding.path == "x.tex"


# ---- bib ----

BIB_DUP = """@inproceedings{he2016, title={Deep Residual Learning}, author={He, Kaiming}, booktitle={CVPR}, year={2016}}
@inproceedings{he2016, title={Deep Residual Learning}, author={He, Kaiming}, booktitle={CVPR}, year={2016}}
@article{he2016b, title={Deep residual learning.}, author={He, Kaiming}, journal={arXiv preprint arXiv:1512.03385}, year={2015}}
"""


def test_duplicate_keys_and_titles():
    found = [f for f in paper_lint.lint_bib(BIB_DUP) if f.rule == "C.11"]
    assert len(found) == 2


def test_missing_required_fields():
    assert "C.13" in bib_rules("@article{x, title={Something}, year={2020}}")
    assert "C.13" not in bib_rules("@article{x, title={Something}, author={A, B}, year={2020}, journal={arXiv}}")


def test_lab_bib_format():
    bad = "@article{x, title={T}, author={A}, booktitle={CVPR}, year={2020}, pages={1--9}}"
    good = "@inproceedings{x, title={T}, author={A}, booktitle={CVPR}, year={2020}}"
    assert "C.4" in bib_rules(bad, profile="lab")
    assert "C.4" not in bib_rules(good, profile="lab")
    assert "C.4" not in bib_rules(bad, profile="core")


def test_long_conference_name_is_flagged_in_lab_profile():
    long_name = "@inproceedings{x, title={T}, author={A}, booktitle={Proceedings of the IEEE Conference on Computer Vision and Pattern Recognition}, year={2020}}"
    assert "C.4" in bib_rules(long_name, profile="lab")


def test_bib_parser_handles_nested_braces_and_quotes():
    [entry] = paper_lint.parse_bib('@inproceedings{k, title={{BERT}: Pre-training {of} Deep}, author="Devlin, J.", year=2019}')
    assert entry.key == "k"
    assert entry.fields["title"] == "{BERT}: Pre-training {of} Deep"
    assert entry.fields["author"] == "Devlin, J."
    assert entry.fields["year"] == "2019"


# ---- shipped files and CLI ----


def test_template_paper_is_clean_under_the_lab_profile():
    # C.10 (60+ references) cannot hold for a template with a short, verified bibliography.
    findings = paper_lint.lint_paths([TEMPLATE / "main.tex"], profile="lab", stage="submit", ignore=["C.10"])
    assert findings == [], [f.render() for f in findings]


def test_cli_exit_codes(tmp_path):
    bad = tmp_path / "main.tex"
    bad.write_text(doc("It isn't fine."), encoding="utf-8")
    script = ROOT / "scripts" / "paper_lint.py"
    run = lambda *a: subprocess.run([sys.executable, str(script), *a], capture_output=True, text=True, check=False)
    assert run(str(TEMPLATE / "main.tex")).returncode == 0
    flagged = run(str(bad), "--json")
    assert flagged.returncode == 1
    assert any(item["rule"] == "L.7" for item in json.loads(flagged.stdout))
    assert run(str(tmp_path / "missing.tex")).returncode == 2


def test_directory_mode_flags_extra_root_tex_files(tmp_path):
    (tmp_path / "main.tex").write_text(doc("Fine."), encoding="utf-8")
    (tmp_path / "paper_v2.tex").write_text(doc("Old."), encoding="utf-8")
    assert "P.5" in {f.rule for f in paper_lint.lint_paths([tmp_path])}


def test_input_files_are_checked_with_their_own_line_numbers(tmp_path):
    (tmp_path / "sections").mkdir()
    (tmp_path / "sections" / "intro.tex").write_text("Fine text.\nIt isn't fine.\n", encoding="utf-8")
    (tmp_path / "main.tex").write_text(doc("\\input{sections/intro}\nWe use an MLP."), encoding="utf-8")
    found = {(Path(f.path).name, f.line, f.rule) for f in paper_lint.lint_paths([tmp_path / "main.tex"])}
    assert ("intro.tex", 2, "L.7") in found
    assert ("main.tex", 4, "T.1") in found


def test_inputs_outside_the_project_are_not_followed(tmp_path):
    outside = tmp_path / "outside.tex"
    outside.write_text("It isn't mine.\n", encoding="utf-8")
    project = tmp_path / "paper"
    project.mkdir()
    (project / "main.tex").write_text(doc("\\input{../outside}"), encoding="utf-8")
    assert "L.7" not in {f.rule for f in paper_lint.lint_paths([project / "main.tex"])}


# ---- false positives found by running the linter on published arXiv sources ----

def test_title_and_author_block_is_not_prose():
    text = doc("\\title{A Study}\n\n\\author{Ann Lee \\thanks{Now at MIT. Code: \\href{x}{y}}}\n\n\\maketitle\n\n"
               + " ".join(["word"] * 60))
    found = rules(text, words_per_line=10)
    assert "T.1" not in found
    assert "S.2" not in found


def test_run_in_paragraph_heading_on_its_own_line_joins_the_next_paragraph():
    text = doc("\\paragraph{High accuracy is observed.}\n\n" + " ".join(["word"] * 60))
    assert "S.2" not in rules(text, words_per_line=10)


def test_section_title_is_not_counted_in_the_paragraph_below():
    text = doc("\\subsection{On the Datasets We Use}\n" + " ".join(["word"] * 88))
    assert "S.2" not in rules(text, words_per_line=10)


def test_lead_in_to_a_list_is_not_a_short_paragraph():
    text = doc(" ".join(["word"] * 60) + "\n\nWe observe the following:\n\\begin{itemize}\n\\item A.\n\\end{itemize}")
    assert "S.2" not in rules(text, words_per_line=10)


def test_citet_starting_a_source_line_mid_sentence_is_fine():
    assert "C.1" not in rules(doc("Transformers were proposed by\n\\citet{vaswani2017} for translation."))
    assert "C.1" not in rules(doc("Transformers were proposed\n\\citep{vaswani2017} for translation."))


def test_praise_about_others_is_not_flagged_but_about_us_is():
    assert "L.5" not in rules(doc("Normalization is widely regarded as crucial for training."))
    assert "L.5" in rules(doc("We propose a novel loss."))
    assert "L.5" in rules(doc("Our method gives excellent results."))


def test_abbreviation_defined_inside_parentheses_with_other_words():
    assert "T.1" not in rules(doc("We use layer normalization (Layer Norm, or LN). LN is common."))


def test_abbreviation_with_citation_later_in_the_sentence():
    assert "T.1" not in rules(doc("For example, the MNIST dataset~\\citep{lecun1998} has digits."))


def test_integers_in_math_are_not_results():
    assert "N.2" not in rules(doc("We use rank $r = 8$ and $64$, which gives 81.2 points."))


def test_background_section_is_not_related_work():
    text = "\\section{Introduction}\nA.\n\\section{Background}\nB.\n\\section{Method}\nC.\n\\section{Conclusion}\nD."
    assert "S.1" not in rules(doc(text))


def test_definecolor_arguments_are_not_text():
    assert "T.1" not in rules(doc("\\definecolor{c}{HTML}{412F8A}\nText."))


def test_hyphenated_and_alphanumeric_names_are_not_abbreviations():
    assert "T.1" not in rules(doc("We use Mask R-CNN on an H100 with ADE20K and GPT-4."))


def test_citation_after_a_superscript_marker_is_fine():
    assert "C.6" not in rules(doc("Results from $^a$\\citep{li2020} and $^b$\\citep{chen2019}."))


# ---- rules added after the corpus run ----

def test_paragraph_title_capitalization_must_be_consistent():
    mixed = "\\paragraph{Data Collection Process.} A.\n\n\\paragraph{Model training details.} B.\n\n\\paragraph{Main Results.} C."
    same = "\\paragraph{Data collection.} A.\n\n\\paragraph{Model training.} B.\n\n\\paragraph{Main results.} C."
    assert "C.9" in rules(doc(mixed))
    assert "C.9" not in rules(doc(same))


def test_lead_in_styles_must_not_mix():
    mixed = "\\paragraph{Data.} A.\n\n\\noindent\\textbf{Model.} B."
    assert "AP.5" in rules(doc(mixed))
    assert "AP.5" not in rules(doc("\\paragraph{Data.} A.\n\n\\paragraph{Model.} B."))


def test_capital_after_colon():
    assert "L.6" in rules(doc("We find two effects: The first is depth."))
    assert "L.6" not in rules(doc("We find two effects: the first is depth."))
    assert "L.6" not in rules(doc("We compare to ImageNet: ResNet is used."))


def test_participle_tail():
    assert "L.3" in rules(doc("Accuracy rises to 81.2, highlighting the value of depth."))
    assert "L.3" not in rules(doc("Accuracy rises to 81.2. This shows the value of depth."))


def test_capital_after_a_colon_and_a_display_equation_is_fine():
    assert "L.6" not in rules(doc("The loss is:\n\\begin{equation}\nL = x\n\\end{equation}\nWe minimize it."))


def test_bold_enumeration_markers_are_not_lead_in_headings():
    assert "AP.5" not in rules(doc("\\paragraph{Data.} A.\n\n\\textbf{(i)} First point."))


def test_lab_citation_colour():
    red = "\\usepackage[colorlinks, citecolor=red]{hyperref}\n\\begin{document}\nText.\n\\end{document}\n"
    blue = red.replace("citecolor=red", "citecolor=citecolor")
    assert "C.5" in rules(red, profile="lab")
    assert "C.5" not in rules(blue, profile="lab")


def test_positioned_text_blocks_and_acknowledgments_are_not_paragraphs():
    body = (" ".join(["word"] * 60) + "\n\n\\begin{textblock*}{5cm}(1cm,1cm)\nCode: here\n\\end{textblock*}\n\n"
            + "\\paragraph{Acknowledgments.} We thank A and B.\n\n" + " ".join(["word"] * 60))
    assert "S.2" not in rules(doc(body), words_per_line=10)


def test_acknowledgments_section_is_not_checked_for_paragraph_length():
    body = " ".join(["word"] * 60) + "\n\n\\section*{Acknowledgments}\nWe thank A."
    assert "S.2" not in rules(doc(body), words_per_line=10)


# ---- found by the independent review ----

def test_spaced_double_hyphen_counts_as_a_dash():
    assert "L.9" in rules(doc("A -- B. C -- D. E -- F."))


def test_reference_ranges_are_not_dashes():
    assert "L.9" not in rules(doc("Tables~\\ref{a}--\\ref{b}, \\ref{c}--\\ref{d} and \\ref{e}--\\ref{f}."))


def test_curly_apostrophe_contractions():
    assert "L.7" in rules(doc("We don\u2019t stop."))


def test_code_is_not_checked_for_contractions():
    assert "L.7" not in rules(doc("Run \\verb|don't| or \\texttt{isn't}."))


def test_novel_views_and_critical_batch_size_are_terms_not_praise():
    assert "L.5" not in rules(doc("We evaluate on novel views and find a critical batch size."))
    assert "L.5" in rules(doc("We propose a novel method."))


def test_heading_with_deeply_nested_braces_is_checked():
    assert "S.4" in rules(doc("\\section{A {very {deeply {nested}}} Title Of Many Words}\nText."))


def test_file_included_twice_is_reported_once(tmp_path):
    (tmp_path / "sec").mkdir()
    (tmp_path / "sec" / "two.tex").write_text("Fine.\nIt isn't.\n", encoding="utf-8")
    (tmp_path / "main.tex").write_text(doc("\\input{sec/two}\n\\input{sec/two}"), encoding="utf-8")
    found = [f for f in paper_lint.lint_paths([tmp_path / "main.tex"]) if f.rule == "L.7"]
    assert len(found) == 1
    assert found[0].path == str(tmp_path / "sec" / "two.tex")


def test_text_after_an_acknowledgments_paragraph_is_still_checked():
    body = "\\paragraph{Acknowledgments.} We thank A.\n\n" + " ".join(["word"] * 200)
    assert "S.2" in rules(doc(body), words_per_line=10)
