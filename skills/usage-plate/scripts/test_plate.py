"""Tests for plate.py. Run from this folder: uv run --isolated --no-project --with pytest python -m pytest"""
import time
from datetime import datetime, timedelta

import pytest

import ledger
import plate
from test_ledger import reply, tool, typed, write

NOW = datetime(2026, 12, 23, 15, 0)  # a Wednesday afternoon, local time; its week began on Sunday the 20th


def at(when: datetime) -> str:
    return datetime.fromtimestamp(when.timestamp(), tz=None).astimezone().isoformat()


@pytest.fixture(autouse=True)
def los_angeles(monkeypatch):
    monkeypatch.setenv("TZ", "America/Los_Angeles")
    time.tzset()


def build(tmp_path, replies_at: list[datetime], extra=()):
    root = tmp_path / "projects"
    write(root / "p" / "s1.jsonl", [row for n, when in enumerate(replies_at) for row in reply(f"m{n}", ts=at(when))] + list(extra))
    con = ledger.connect(tmp_path / "ledger.sqlite")
    ledger.update(con, root)
    return con, con.execute("select usd from replies limit 1").fetchone()[0]


def monday(weeks_ago: int, hour: int = 10) -> datetime:
    return datetime(2026, 12, 21, hour) - timedelta(weeks=weeks_ago)


# Three whole earlier weeks, each starting with a Sunday reply so the ledger covers the week: Mondays of 1, 2 and 4 replies.
HISTORY = [datetime(2026, 12, 20, 9) - timedelta(weeks=w) for w in (1, 2, 3)] + \
    [monday(1)] + [monday(2)] * 2 + [monday(3)] * 4
THIS_WEEK = [datetime(2026, 12, 20, 12), monday(0), monday(0, 11), datetime(2026, 12, 23, 9)]


def test_the_week_runs_sunday_to_saturday_in_local_time(tmp_path):
    con, one = build(tmp_path, HISTORY + THIS_WEEK + [datetime(2026, 12, 23, 16)])  # the last is after `now`
    found = plate.week(con, now=NOW.timestamp())
    days = found["days"]
    assert [d["label"] for d in days] == ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"]
    assert [d["date"] for d in days][::6] == ["2026-12-20", "2026-12-26"]
    assert [d["state"] for d in days] == ["past", "past", "past", "today", "ahead", "ahead", "ahead"]
    assert [round(d["usd"] / one) for d in days] == [1, 2, 0, 1, 0, 0, 0]
    assert found["total_usd"] == pytest.approx(4 * one)


def test_a_day_is_measured_against_the_heaviest_day_and_its_usual_weekday(tmp_path):
    con, one = build(tmp_path, HISTORY + THIS_WEEK)
    found = plate.week(con, now=NOW.timestamp())
    assert found["scale_usd"] == pytest.approx(4 * one)  # the Monday three weeks ago
    mon, sun = found["days"][1], found["days"][0]
    assert (mon["share"], mon["usual"]) == (pytest.approx(0.5), pytest.approx(0.5))  # usual Monday: median of 1, 2, 4
    assert sun["usual_usd"] == pytest.approx(one)
    assert found["weeks_of_history"] == 3
    # Earlier weeks up to Wednesday 15:00: 2, 3 and 5 replies.
    assert found["usual_by_now_usd"] == pytest.approx(3 * one)


def test_no_usual_is_claimed_from_under_three_earlier_weeks(tmp_path):
    con, _ = build(tmp_path, HISTORY[:2] + [monday(1)] + THIS_WEEK)
    found = plate.week(con, now=NOW.timestamp())
    assert found["weeks_of_history"] == 2
    assert found["usual_by_now_usd"] is None
    assert all(d["usual"] is None and d["usual_usd"] is None for d in found["days"])
    assert "no usual yet" in found["headline"]


def test_an_empty_ledger_gives_an_empty_week_not_an_error(tmp_path):
    con = ledger.connect(tmp_path / "ledger.sqlite")
    found = plate.week(con, now=NOW.timestamp())
    assert found["total_usd"] == 0
    assert [d["share"] for d in found["days"]] == [0.0] * 7
    assert found["holds"] == []


@pytest.mark.parametrize("cells, unit, counts", [
    ({("build", "main"): 60.0, ("build", "sub"): 30.0, ("fix", "main"): 10.0}, 5, {("build", "main"): 12, ("build", "sub"): 6, ("fix", "main"): 2}),
    # 4.9 + 4.9 + 0.2 = 10 at a unit of 1: ten crates, and the remainders decide who gets the tenth.
    ({("a", "main"): 4.9, ("b", "main"): 4.9, ("c", "main"): 0.2}, 1, {("a", "main"): 5, ("b", "main"): 5, ("c", "main"): 0}),
    ({("a", "main"): 0.3}, 1, {("a", "main"): 0}),
    ({}, 1, {}),
])
def test_crates_are_one_round_unit_each_and_add_up_to_the_total(cells, unit, counts):
    assert plate.crates(cells, crates_max=48) == (unit, counts)


def test_holds_split_the_week_by_kind_and_by_who_spent_it(tmp_path):
    rows = [typed("continue", "p1", ts=at(monday(0, 9))), *reply("b1", (tool("t1", "Edit", file_path="a.py"),), ts=at(monday(0, 9))),
            typed("yes", "p2", ts=at(monday(0, 12))), *reply("r1", (tool("t9", "Agent", description="Review it"),), ts=at(monday(0, 12)))]
    root = tmp_path / "projects"
    write(root / "p" / "s1" / "subagents" / "agent-a1.jsonl", reply("r2", ts=at(monday(0, 13))) + reply("r3", ts=at(monday(0, 13))))
    (root / "p" / "s1" / "subagents" / "agent-a1.meta.json").write_text('{"agentType": "x", "description": "Review it", "toolUseId": "t9"}')
    con, one = build(tmp_path, [], rows)
    found = plate.week(con, now=NOW.timestamp())
    assert [(h["label"], round(h["main_usd"] / one), round(h["sub_usd"] / one)) for h in found["holds"]] == [("review", 1, 2), ("build", 1, 0)]
    assert sum(h["main"] + h["sub"] for h in found["holds"]) == round(found["total_usd"] / found["crate_usd"])
    assert found["main_usd"] == pytest.approx(2 * one)
    assert found["labelled_usd"] == 0
    assert [(a["description"], round(a["usd"] / one)) for a in found["agents"]] == [("Review it", 2)]
    assert "review" in found["headline"]


def test_the_week_is_written_into_the_page_and_cannot_close_its_script():
    import json
    found = {"sessions": [{"title": "</script><script>alert(1)</script>"}]}
    html = plate.render('<script type="application/json">/*PLATE*/</script>', found)
    assert html.count("</script>") == 1
    assert json.loads(html.removeprefix('<script type="application/json">').removesuffix("</script>")) == found
    with pytest.raises(ValueError):
        plate.render("no slot here", found)
