"""Tests for plate.py. Run from this folder: uv run --isolated --no-project --with pytest python -m pytest"""
import json
import time
from datetime import datetime, timedelta

import pytest

import ledger
import plate
from test_ledger import reply, tool, typed, write

NOW = datetime(2026, 12, 23, 15, 0)  # a Wednesday afternoon, local time; its seven days began on Thursday the 17th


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


# Three whole earlier weeks, each starting with a Thursday reply so the ledger covers the week: Mondays of 1, 2 and 4 replies.
HISTORY = [datetime(2026, 12, 17, 9) - timedelta(weeks=w) for w in (1, 2, 3)] + \
    [monday(1)] + [monday(2)] * 2 + [monday(3)] * 4
THIS_WEEK = [datetime(2026, 12, 20, 12), monday(0), monday(0, 11), datetime(2026, 12, 23, 9)]


def test_the_week_is_the_seven_local_days_that_end_today(tmp_path):
    con, one = build(tmp_path, HISTORY + THIS_WEEK + [datetime(2026, 12, 23, 16)])  # the last is after `now`
    found = plate.week(con, now=NOW.timestamp())
    days = found["days"]
    assert [d["label"] for d in days] == ["Thu", "Fri", "Sat", "Sun", "Mon", "Tue", "Wed"]
    assert [d["date"] for d in days][::6] == ["2026-12-17", "2026-12-23"]
    assert [d["state"] for d in days] == ["past"] * 6 + ["today"]
    assert [round(d["usd"] / one) for d in days] == [0, 0, 0, 1, 2, 0, 1]
    assert found["total_usd"] == pytest.approx(4 * one)


def test_a_day_is_measured_against_the_heaviest_day_and_its_usual_weekday(tmp_path):
    con, one = build(tmp_path, HISTORY + THIS_WEEK)
    found = plate.week(con, now=NOW.timestamp())
    assert found["scale_usd"] == pytest.approx(4 * one)  # the Monday three weeks ago
    mon, thu = found["days"][4], found["days"][0]
    assert (mon["share"], mon["usual"]) == (pytest.approx(0.5), pytest.approx(0.5))  # usual Monday: median of 1, 2, 4
    assert thu["usual_usd"] == pytest.approx(one)
    assert found["weeks_of_history"] == 3
    # The same seven days one, two and three weeks earlier, up to 15:00: 2, 3 and 5 replies.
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
    found = {"sessions": [{"title": "</script><script>alert(1)</script>"}]}
    html = plate.render('<script type="application/json">/*PLATE*/</script>', found)
    assert html.count("</script>") == 1
    assert json.loads(html.removeprefix('<script type="application/json">').removesuffix("</script>")) == found
    with pytest.raises(ValueError):
        plate.render("no slot here", found)


WEEK = {
    "headline": "Tuesday evening: $1,075 so far this week.", "generated_at": datetime(2026, 12, 29, 18, 56).timestamp(),
    "days": [{"label": "Sun", "usd": 526.0, "usual_usd": 58.0, "share": 1.0, "usual": 0.11, "state": "past"},
             {"label": "Mon", "usd": 378.0, "usual_usd": None, "share": 0.72, "usual": None, "state": "past"},
             {"label": "Tue", "usd": 171.0, "usual_usd": 98.0, "share": 0.33, "usual": 0.19, "state": "today"},
             *({"label": d, "usd": 0.0, "usual_usd": 100.0, "share": 0.0, "usual": 0.2, "state": "ahead"} for d in ("Wed", "Thu", "Fri", "Sat"))],
    "holds": [{"label": "build", "main_usd": 265.0, "sub_usd": 259.0, "main": 11, "sub": 10}, {"label": "fix", "main_usd": 59.0, "sub_usd": 3.0, "main": 2, "sub": 0}],
    "sides": [{"key": "main", "usd": 611.0}, {"key": "subagent", "usd": 464.0}], "load": None, "note": "",
}


def column(text: str, x: int) -> str:
    return "".join(line[x] if len(line) > x else " " for line in text.split("\n")[2:10])


def test_the_card_is_a_ship_whose_sails_are_hoisted_to_each_days_share():
    text = plate.card(WEEK, color=False)
    lines = text.split("\n")
    assert lines[0] == WEEK["headline"]
    assert "\x1b" not in text
    assert max(len(line) for line in lines[1:]) <= 72 and len(lines) <= 16
    sun, mon, tue, wed = (plate.MAST_X[i] for i in range(4))
    assert [lines[1][x:x + 3] for x in (sun - 1, mon - 1, tue - 1)] == ["Sun", "Mon", "Tue"]
    # Six rows of sail: a full day fills them, 72% is four rows and a quarter, 33% is one row and seven eighths.
    assert column(text, sun + 2).strip() == "██████"
    assert column(text, mon + 2).strip() == "▂████"
    assert column(text, tue + 2).strip() == "▇█"
    assert column(text, wed + 2).strip() == ""
    assert column(text, tue + 1)[0] == "▶"  # today's pennant, at the masthead
    # The usual is a notch on the mast, also on the days still to come; Monday has no usual yet.
    assert [column(text, plate.MAST_X[i]).count("┥") for i in range(7)] == [1, 0, 1, 1, 1, 1, 1]
    assert "▪▪▪▪▪▪▪▪▪▪▪▫▫▫▫▫▫▫▫▫▫ ▪▪" in text
    amounts = next(line for line in lines if "$526" in line)
    assert abs(amounts.index("$526") + 2 - sun) <= 1 and "$378" in amounts and "$171" in amounts and amounts.count("$") == 3
    assert "build $524 · fix $62" in text
    assert "you $611 · subagents $464" in text
    assert "Tue 6:56 PM" in lines[-1]


def test_colour_marks_only_the_usual_and_today():
    text = plate.card(WEEK, color=True)
    assert text.count("\x1b[31m┥\x1b[39m") == 6
    assert "\x1b[1mTue\x1b[22m" in text
    assert plate.card(WEEK, color=False) == text.replace("\x1b[31m", "").replace("\x1b[39m", "").replace("\x1b[1m", "").replace("\x1b[22m", "")


def test_the_card_says_how_full_the_weekly_limit_is_when_it_is_known():
    load = {"used": 0.41, "pace": 0.33, "read_at": datetime(2026, 12, 29, 16, 10).timestamp(), "resets_at": datetime(2027, 1, 1, 9).timestamp()}
    text = plate.card({**WEEK, "load": load, "note": "labelling failed: claude did not run"}, color=False)
    assert "Weekly limit 41% used with 33% of its week gone (read Tue 4:10 PM, resets Fri 9:00 AM)" in text
    assert "labelling failed: claude did not run" in text


@pytest.mark.parametrize("limits, load", [
    (None, None),
    ({"read_at": 1000.0}, None),
    # Read a day into a seven-day window that is 62% used.
    ({"read_at": 1000.0, "seven_day": {"used_percentage": 62, "resets_at": 1000 + 6 * 86400}}, {"used": 0.62, "pace": pytest.approx(1 / 7)}),
    ({"read_at": 1000.0, "seven_day": {"used_percentage": 130, "resets_at": 1000 + 86400}}, {"used": 1.0, "over": True}),
    # The window has reset since the reading: the old share says nothing about the new week.
    ({"read_at": 1000.0, "seven_day": {"used_percentage": 62, "resets_at": 1500}}, None),
])
def test_the_load_is_the_last_reading_of_the_weekly_limit(limits, load):
    found = plate.load(limits, now=2000.0)
    assert found == load if load is None else {k: found[k] for k in load} == load


def test_refresh_writes_the_card_the_week_and_the_page_and_skips_when_another_is_running(tmp_path, monkeypatch):
    monkeypatch.setenv("NO_COLOR", "1")
    home, root = tmp_path / "usage-plate", tmp_path / "projects"
    write(root / "p" / "s1.jsonl", reply("m1", ts=at(monday(0))))
    labelled = []
    assert plate.refresh(home, root, now=NOW.timestamp(), label=lambda con: labelled.append(1)) is True
    assert (home / "card.txt").read_text().startswith("Wednesday afternoon: $0 in the last 7 days")
    assert json.loads((home / "week.json").read_text())["days"][4]["usd"] > 0
    assert "/*PLATE*/" not in (home / "page" / "index.html").read_text()
    assert labelled == [1]
    import fcntl
    with open(home / "refresh.lock", "w") as held:
        fcntl.flock(held, fcntl.LOCK_EX)
        (home / "card.txt").write_text("old")
        assert plate.refresh(home, root, now=NOW.timestamp(), label=lambda con: None) is False
        assert (home / "card.txt").read_text() == "old"


def test_a_labelling_failure_is_shown_on_the_card_and_does_not_stop_the_refresh(tmp_path, monkeypatch):
    import label
    monkeypatch.setenv("NO_COLOR", "1")

    def fail(con):
        raise label.LabelError("claude did not run: FileNotFoundError")
    plate.refresh(tmp_path / "usage-plate", tmp_path / "projects", now=NOW.timestamp(), label=fail)
    assert "Kinds not labelled: claude did not run: FileNotFoundError" in (tmp_path / "usage-plate" / "card.txt").read_text()


def test_the_page_opens_by_itself_once_a_day(tmp_path, monkeypatch):
    opened = []
    monkeypatch.setattr(plate.subprocess, "run", lambda args, **kw: opened.append(args))
    home = tmp_path / "usage-plate"
    for _ in range(2):
        plate.refresh(home, tmp_path / "projects", now=NOW.timestamp(), label=lambda con: None, open_daily=True)
    plate.refresh(home, tmp_path / "projects", now=NOW.timestamp() + 86400, label=lambda con: None, open_daily=True)
    plate.refresh(home, tmp_path / "projects", now=NOW.timestamp() + 2 * 86400, label=lambda con: None)
    assert len(opened) == 2 and opened[0][0] == "open"
