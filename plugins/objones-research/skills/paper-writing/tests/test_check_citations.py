"""check_citations.py judges .bib entries against lookup results. No test touches the network."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import check_citations as cc
from paper_lint import parse_bib

CONVNEXT = cc.Candidate(title="A ConvNet for the 2020s", authors=["Zhuang Liu", "Hanzi Mao"], year=2022,
                        venue="CVPR", source="fake", preprint=False)


def entry(fields: str, kind: str = "inproceedings", key: str = "k"):
    [parsed] = parse_bib(f"@{kind}{{{key}, {fields}}}")
    return parsed


GOOD = entry("title={A {ConvNet} for the 2020s}, author={Liu, Zhuang and Mao, Hanzi}, booktitle={CVPR}, year={2022}")


def test_matching_title_author_and_year_is_verified():
    assert cc.judge(GOOD, [CONVNEXT]).status == "verified"


def test_wrong_first_author_is_a_mismatch():
    wrong = entry("title={A ConvNet for the 2020s}, author={He, Kaiming}, booktitle={CVPR}, year={2022}")
    verdict = cc.judge(wrong, [CONVNEXT])
    assert verdict.status == "mismatch"
    assert "first author" in verdict.message


def test_year_off_by_more_than_one_is_a_mismatch():
    wrong = entry("title={A ConvNet for the 2020s}, author={Liu, Zhuang}, booktitle={CVPR}, year={2019}")
    assert cc.judge(wrong, [CONVNEXT]).status == "mismatch"


def test_year_off_by_one_is_accepted():
    near = entry("title={A ConvNet for the 2020s}, author={Liu, Zhuang}, booktitle={CVPR}, year={2021}")
    assert cc.judge(near, [CONVNEXT]).status == "verified"


def test_similar_but_different_title_is_not_a_match():
    other = cc.Candidate(title="A ConvNet for the 2030s and beyond", authors=["Zhuang Liu"], year=2022,
                         venue="", source="fake", preprint=True)
    assert cc.judge(GOOD, [other]).status == "not_found"


def test_arxiv_entry_with_a_published_version_says_so():
    arxiv = entry("title={A ConvNet for the 2020s}, author={Liu, Zhuang}, journal={arXiv preprint arXiv:2201.03545}, "
                  "year={2022}", kind="article")
    verdict = cc.judge(arxiv, [CONVNEXT])
    assert verdict.status == "verified"
    assert "published" in verdict.message and "CVPR" in verdict.message


def test_surname_handles_both_name_orders():
    assert cc.surname("Liu, Zhuang") == "liu"
    assert cc.surname("Zhuang Liu") == "liu"
    assert cc.surname("{van der Maaten}, Laurens") == "van der maaten"


def test_check_entry_falls_through_sources_and_reports_unchecked_when_one_failed():
    def down(_entry):
        raise cc.SourceUnavailable("s2: HTTP 429")

    def empty(_entry):
        return []

    assert cc.check_entry(GOOD, [down, empty]).status == "unchecked"
    assert cc.check_entry(GOOD, [empty, empty]).status == "not_found"
    assert cc.check_entry(GOOD, [down, lambda _e: [CONVNEXT]]).status == "verified"


def test_check_entry_stops_at_the_first_verified_source():
    calls = []

    def first(_entry):
        calls.append("first")
        return [CONVNEXT]

    def second(_entry):
        calls.append("second")
        return []

    cc.check_entry(GOOD, [first, second])
    assert calls == ["first"]


def test_parse_arxiv_feed():
    feed = """<feed xmlns="http://www.w3.org/2005/Atom" xmlns:arxiv="http://arxiv.org/schemas/atom">
      <entry><id>http://arxiv.org/abs/2201.03545v2</id><title>A ConvNet for the
      2020s</title><published>2022-01-10T18:59:10Z</published>
      <author><name>Zhuang Liu</name></author><author><name>Hanzi Mao</name></author>
      <arxiv:journal_ref>CVPR 2022</arxiv:journal_ref></entry></feed>"""
    [cand] = cc.parse_arxiv_feed(feed)
    assert cand.title == "A ConvNet for the 2020s"
    assert cand.authors == ["Zhuang Liu", "Hanzi Mao"]
    assert cand.year == 2022
    assert cand.venue == "CVPR 2022"


def test_parse_semantic_scholar_match():
    payload = {"data": [{"title": "Attention is All you Need", "year": 2017,
                         "authors": [{"name": "Ashish Vaswani"}],
                         "publicationVenue": {"name": "Neural Information Processing Systems", "type": "conference"},
                         "venue": "Neural Information Processing Systems"}]}
    [cand] = cc.parse_s2(payload)
    assert (cand.title, cand.year, cand.preprint) == ("Attention is All you Need", 2017, False)


def test_parse_crossref():
    payload = {"message": {"items": [{"title": ["Deep Residual Learning for Image Recognition"], "type": "proceedings-article",
                                       "author": [{"given": "Kaiming", "family": "He"}], "issued": {"date-parts": [[2016, 6]]},
                                       "container-title": ["CVPR"]}]}}
    [cand] = cc.parse_crossref(payload)
    assert cand.authors == ["Kaiming He"]
    assert (cand.year, cand.venue, cand.preprint) == (2016, "CVPR", False)


def test_cli_only_checks_cited_keys_and_sets_exit_code(tmp_path, monkeypatch):
    bib = tmp_path / "refs.bib"
    bib.write_text("@inproceedings{good, title={A ConvNet for the 2020s}, author={Liu, Zhuang}, booktitle={CVPR}, year={2022}}\n"
                   "@inproceedings{fake, title={Quantum Zebra Nets}, author={Nobody, A}, booktitle={CVPR}, year={2023}}\n"
                   "@inproceedings{unused, title={Unused}, author={X, Y}, booktitle={CVPR}, year={2020}}\n", encoding="utf-8")
    tex = tmp_path / "main.tex"
    tex.write_text("\\begin{document}\\citet{good} and~\\citep{fake}.\\end{document}", encoding="utf-8")
    seen = []

    def fake_source(e):
        seen.append(e.key)
        return [CONVNEXT] if e.key == "good" else []

    monkeypatch.setattr(cc, "default_sources", lambda names: [fake_source])
    assert cc.main([str(bib), "--tex", str(tex), "--json"]) == 1
    assert sorted(seen) == ["fake", "good"]


def test_cli_exit_2_when_nothing_could_be_checked(tmp_path, monkeypatch):
    bib = tmp_path / "refs.bib"
    bib.write_text("@article{a, title={T}, author={X, Y}, year={2020}}", encoding="utf-8")

    def down(_e):
        raise cc.SourceUnavailable("offline")

    monkeypatch.setattr(cc, "default_sources", lambda names: [down])
    assert cc.main([str(bib)]) == 2


def test_max_entries_bounds_the_run(tmp_path, monkeypatch, capsys):
    bib = tmp_path / "refs.bib"
    bib.write_text("\n".join(f"@article{{k{i}, title={{A ConvNet for the 2020s}}, author={{Liu, Zhuang}}, year={{2022}}}}"
                             for i in range(5)), encoding="utf-8")
    monkeypatch.setattr(cc, "default_sources", lambda names: [lambda e: [CONVNEXT]])
    assert cc.main([str(bib), "--max-entries", "2", "--json"]) == 2  # 3 entries left unchecked
    assert len(json.loads(capsys.readouterr().out)) == 2


@pytest.mark.parametrize("url", ["http://api.crossref.org/works", "https://evil.example/works", "file:///etc/passwd"])
def test_fetch_refuses_unexpected_urls(url):
    with pytest.raises(ValueError):
        cc.fetch(url)


def test_queries_keep_apostrophes_out_of_phrase_search():
    title = "A Decade's Battle on {Dataset} Bias: Are We There Yet?"
    assert cc.plain_title(title) == "A Decade's Battle on Dataset Bias: Are We There Yet?"
    query = cc.arxiv_title_query(title)
    assert "decade" not in query.lower()
    assert "ti:battle" in query and "ti:dataset" in query and " AND " in query


def test_arxiv_query_leaves_out_stopwords():
    query = cc.arxiv_title_query("A Decade's Battle on Dataset Bias: Are We There Yet?")
    assert query == "ti:battle AND ti:dataset AND ti:bias"


def test_any_unchecked_entry_means_exit_2(tmp_path, monkeypatch):
    bib = tmp_path / "refs.bib"
    bib.write_text("@article{good, title={A ConvNet for the 2020s}, author={Liu, Zhuang}, year={2022}}\n"
                   "@article{other, title={Something Else Entirely}, author={X, Y}, year={2020}}\n", encoding="utf-8")

    def flaky(e):
        if e.key == "other":
            raise cc.SourceUnavailable("s2: HTTP 429")
        return [CONVNEXT]

    monkeypatch.setattr(cc, "default_sources", lambda names: [flaky])
    assert cc.main([str(bib)]) == 2


def test_unchecked_message_names_sources_that_answered():
    def down(_entry):
        raise cc.SourceUnavailable("Semantic Scholar: HTTP 429")

    def empty(_entry):
        return []

    verdict = cc.check_entry(GOOD, [down, cc.LookupSource("arXiv", empty)])
    assert "429" in verdict.message and "no match in arXiv" in verdict.message


# ---- found by the independent review ----

@pytest.mark.parametrize(("bib", "found"), [
    ("van Gool, Luc", "Luc Van Gool"),
    ("de Vries, Harm", "Harm de Vries"),
    ('M{\\"u}ller, Hans', "Hans Müller"),
    ("Smith, John, Jr.", "John Smith Jr."),
])
def test_same_surname_across_spellings(bib, found):
    assert cc.same_surname(bib, found)


def test_same_surname_still_tells_people_apart():
    assert not cc.same_surname("Liu, Zhuang", "Kaiming He")


def test_year_passes_when_any_matching_version_has_it():
    bib = entry("title={A ConvNet for the 2020s}, author={Liu, Zhuang}, booktitle={CVPR}, year={2018}")
    old = cc.Candidate("A ConvNet for the 2020s", ["Zhuang Liu"], 2015, "", "arXiv", preprint=True)
    venue = cc.Candidate("A ConvNet for the 2020s", ["Zhuang Liu"], 2018, "CVPR", "S2", preprint=False)
    assert cc.judge(bib, [old, venue]).status == "verified"


def test_title_without_its_subtitle_still_matches():
    short = entry("title={An Image is Worth 16x16 Words}, author={Dosovitskiy, Alexey}, booktitle={ICLR}, year={2021}")
    full = cc.Candidate("An Image is Worth 16x16 Words: Transformers for Image Recognition at Scale",
                        ["Alexey Dosovitskiy"], 2020, "ICLR", "S2", preprint=False)
    assert cc.judge(short, [full]).status == "verified"


def test_arxiv_id_is_not_read_out_of_a_doi():
    doi = entry("title={T}, author={A, B}, year={2019}, doi={10.1145/3292500.3330701}", kind="article")
    assert cc.arxiv_id(doi) is None
    assert cc.arxiv_id(entry("title={T}, author={A}, journal={arXiv preprint arXiv:2201.03545}, year={2022}",
                             kind="article")) == "2201.03545"
    assert cc.arxiv_id(entry("title={T}, author={A}, eprint={2201.03545}, year={2022}", kind="misc")) == "2201.03545"


def test_truncation_by_max_entries_is_not_a_pass(tmp_path, monkeypatch):
    bib = tmp_path / "refs.bib"
    bib.write_text("\n".join(f"@article{{k{i}, title={{A ConvNet for the 2020s}}, author={{Liu, Zhuang}}, year={{2022}}}}"
                             for i in range(3)), encoding="utf-8")
    monkeypatch.setattr(cc, "default_sources", lambda names: [lambda e: [CONVNEXT]])
    assert cc.main([str(bib), "--max-entries", "2"]) == 2
