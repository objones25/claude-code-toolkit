"""Run from this folder: uv run --isolated --no-project --with pytest python -m pytest"""

from pathlib import Path

import pytest
from compare import InputError, Row, choose_cut, interval_95, load, main, split

HEADER = "item,label,model,score,cost_usd,latency_ms\n"


def rows(*pairs: tuple[bool, float | None]) -> list[Row]:
    return [Row(f"i{n}", good, score, 0.001, 100) for n, (good, score) in enumerate(pairs)]


def write(tmp_path: Path, body: str) -> Path:
    path = tmp_path / "r.csv"
    path.write_text(HEADER + body)
    return path


def test_cut_is_the_highest_that_keeps_enough_good_items():
    data = rows((True, 9), (True, 7), (True, 5), (False, 6), (False, 1))

    assert choose_cut(data, 1.0) == 5
    assert choose_cut(data, 0.6) == 7


def test_no_cut_when_rejected_answers_lose_too_many_good_items():
    assert choose_cut(rows((True, 9), (True, None), (False, 1)), 0.9) is None


def test_interval_matches_a_published_row():
    # 54 of 70 was reported as 66-85%.
    low, high = interval_95(54, 70)
    assert (round(low, 2), round(high, 2)) == (0.66, 0.85)


def test_halves_share_no_item_and_both_hold_good_and_bad():
    data = rows(*[(n % 3 == 0, n) for n in range(30)])
    first, second = split(data)

    assert not {r.item for r in first} & {r.item for r in second}
    assert len(first) + len(second) == 30
    assert all({r.good for r in half} == {True, False} for half in (first, second))


def test_report_ranks_a_perfect_model_above_a_useless_one(tmp_path: Path, capsys):
    body = "".join(
        f"i{n},{n % 2},good-model,{n % 2},0.001,100\ni{n},{n % 2},flat-model,5,0.002,50\n"
        for n in range(40)
    )

    assert main([str(write(tmp_path, body))]) == 0

    lines = {line.split(" | ")[0]: line for line in capsys.readouterr().out.splitlines()}
    assert "10/10 (100%, 72%-100%) | 10/10 (100%, 72%-100%)" in lines["| good-model"]
    assert "10/10 (100%, 72%-100%) | 0/10 (0%, 0%-28%)" in lines["| flat-model"]
    assert "$0.1000" in lines["| good-model"]


@pytest.mark.parametrize(
    ("body", "message"),
    [
        ("a,1,m,5,0,1\nb,0,m,5,0,1\na,1,n,5,0,1\n", "n has no row for 1 items"),
        ("a,1,m,5,0,1\na,1,m,5,0,1\n", "twice"),
        ("a,1,m,5,0,1\na,0,n,5,0,1\n", "two different labels"),
        ("a,yes,m,5,0,1\n", "label must be 0 or 1"),
        ("a,1,m,nan,0,1\n", "not finite"),
        ("", "no rows"),
    ],
)
def test_bad_input_is_refused(tmp_path: Path, body: str, message: str):
    with pytest.raises(InputError, match=message):
        load(write(tmp_path, body))
