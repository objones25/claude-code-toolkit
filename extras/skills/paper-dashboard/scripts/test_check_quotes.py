import json

import pytest
from check_quotes import check, main

PAGES = [
    "We train in simu-\nlation only. The ﬁrst  policy\nworks “well”.",
    "Row A 0.19 0.47\nResults differ.",
]


def page(sources, body):
    return f'<script type="application/json" id="sources">{json.dumps(sources)}</script>{body}'


def problems(sources, body='<button data-s="a">p. 1</button>'):
    return check(page(sources, body), PAGES)


@pytest.mark.parametrize("quote", [
    "We train in simulation only.",
    'The first policy works "well".',
    "We train in simulation only",
    'policy works "well"',
])
def test_accepts_quotes_that_differ_only_in_pdf_typesetting(quote):
    assert problems({"a": {"page": 1, "quote": quote}}) == []


def test_reports_a_dropped_word():
    assert problems({"a": {"page": 1, "quote": "We train simulation only."}}) == [
        "a: not in the paper: We train simulation only."
    ]


def test_does_not_match_inside_a_word():
    assert problems({"a": {"page": 1, "quote": "train in simulation on"}}) != []


def test_names_the_page_a_quote_is_really_on():
    assert problems({"a": {"page": 1, "quote": "Results differ."}}) == ["a: on page 2, not page 1"]


def test_reports_a_changed_number():
    assert problems({"a": {"page": 2, "quote": "Row A 0.19 0.41"}}) != []


@pytest.mark.parametrize("cut", ["0.19 0", "19 0.47"])
def test_does_not_match_part_of_a_number(cut):
    assert problems({"a": {"page": 2, "quote": cut}}) != []


def test_reports_an_empty_quote():
    assert problems({"a": {"page": 1, "quote": " "}}) == ["a: empty quote"]


def test_reports_missing_and_unused_sources():
    good = {"page": 1, "quote": "We train in"}
    assert problems({"b": good}, "<i data-s='a'></i>") == [
        "a: cited on the page, but not in sources",
        "b: in sources, but never cited",
    ]


def test_a_page_without_sources_is_an_error():
    with pytest.raises(ValueError, match="sources"):
        check("<p>hi</p>", PAGES)


def test_exit_code_counts_as_failure(tmp_path, monkeypatch, capsys):
    html = tmp_path / "index.html"
    html.write_text(page({"a": {"page": 1, "quote": "nope"}}, '<b data-s="a"></b>'))
    monkeypatch.setattr("check_quotes.pdf_pages", lambda path: PAGES)
    assert main(["paper.pdf", str(html)]) == 1
    assert "not in the paper" in capsys.readouterr().out
