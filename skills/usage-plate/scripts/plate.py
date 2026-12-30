#!/usr/bin/env python3
"""This week's usage as the numbers the plate draws: seven days, cargo by kind of work, and who spent it.

The week runs Sunday to Saturday in local time, like the seven masts it is drawn on. A day is compared
with the same weekday in earlier whole weeks, and never with fewer than USUAL_WEEKS_MIN of them.

    plate.py week              print this week as JSON
    plate.py page [--open]     write the page for this week and print its path
"""
from __future__ import annotations

import json
import math
import shutil
import sqlite3
import subprocess
import sys
import time
from datetime import date, datetime, timedelta
from datetime import time as clock
from pathlib import Path
from statistics import median

import kinds
import ledger

__all__ = ["crates", "render", "week", "write_page"]

WEEKS_BACK = 8
USUAL_WEEKS_MIN = 3
CRATES_MAX = 48
LIST_MAX = 5
_UNITS = (1, 2, 5, 10, 20, 25, 50, 100, 200, 250, 500, 1000)
_SLOT = "/*PLATE*/"
_PARTS_OF_DAY = ((5, "night"), (12, "morning"), (17, "afternoon"), (22, "evening"), (24, "night"))


def _midnight(day: date) -> float:
    return datetime.combine(day, clock.min).timestamp()


def _sum(con: sqlite3.Connection, start: float, end: float) -> float:
    return con.execute("select coalesce(sum(usd), 0.0) from replies where ts >= ? and ts < ?", (start, end)).fetchone()[0]


def crates(cells: dict[tuple[str, str], float], *, crates_max: int) -> tuple[int, dict[tuple[str, str], int]]:
    """Dollars as identical crates: the smallest round unit that needs at most `crates_max`, and a count per cell.

    Counts add up to the total in units, so a cell under half a crate can come out as none.
    """
    total = sum(cells.values())
    unit = next((u for u in _UNITS if total / u <= crates_max), None)
    if unit is None:
        raise ValueError(f"${total:,.0f} is more than {crates_max} crates of ${_UNITS[-1]}")
    counts = {cell: math.floor(usd / unit) for cell, usd in cells.items()}
    spare = round(total / unit) - sum(counts.values())
    # Largest remainder: the crates left over go to the cells that were cut the most.
    for cell in sorted(cells, key=lambda c: cells[c] / unit - counts[c], reverse=True)[:max(spare, 0)]:
        counts[cell] += 1
    return unit, counts


def _top(con: sqlite3.Connection, key: str, start: float, end: float) -> list[dict]:
    found = sorted(ledger.spend(con, by=key, start=start, end=end), key=lambda r: r["usd"], reverse=True)
    rows = [{"key": r["key"], "usd": r["usd"]} for r in found[:LIST_MAX]]
    if rest := sum(r["usd"] for r in found[LIST_MAX:]):
        rows.append({"key": f"{len(found) - LIST_MAX} others", "usd": rest})
    return rows


def _headline(now: datetime, total: float, usual_by_now: float | None, holds: list[dict]) -> str:
    part = next(name for hour, name in _PARTS_OF_DAY if now.hour < hour)
    said = f"{now:%A} {part}: ${total:,.0f} so far this week"
    if usual_by_now:
        said += f", {total / usual_by_now:.1f} times your usual by now (${usual_by_now:,.0f})"
    elif usual_by_now is None:
        said += ", no usual yet to compare with"
    if holds and total:
        said += f". Most went on {holds[0]['label']} ({(holds[0]['main_usd'] + holds[0]['sub_usd']) / total:.0%})"
    return said + "."


def week(con: sqlite3.Connection, *, now: float) -> dict:
    """Everything the plate shows for the week that contains `now` (Unix seconds)."""
    today = datetime.fromtimestamp(now).date()
    sunday = today - timedelta(days=(today.weekday() + 1) % 7)
    start = _midnight(sunday)
    first = con.execute("select min(ts) from replies").fetchone()[0]
    # Only whole weeks the ledger covers from their first day are a fair "usual".
    earlier = [s for k in range(1, WEEKS_BACK + 1)
               if first is not None and _midnight(s := sunday - timedelta(weeks=k)) >= _midnight(datetime.fromtimestamp(first).date())]
    known = len(earlier) >= USUAL_WEEKS_MIN
    history_start = _midnight(min(earlier, default=sunday))
    by_day = {r["key"]: r["usd"] for r in ledger.spend(con, by="day", start=history_start, end=now)}
    scale = max(by_day.values(), default=0.0)
    days = []
    for n in range(7):
        day = sunday + timedelta(days=n)
        usd = by_day.get(day.isoformat(), 0.0) if day <= today else 0.0
        usual = median(by_day.get((s + timedelta(days=n)).isoformat(), 0.0) for s in earlier) if known else None
        days.append({"label": f"{day:%a}", "date": day.isoformat(), "usd": usd, "usual_usd": usual,
                     "share": usd / scale if scale else 0.0, "usual": None if usual is None else usual / scale if scale else 0.0,
                     "state": "past" if day < today else "today" if day == today else "ahead"})
    total = _sum(con, start, now)
    usual_by_now = median(_sum(con, _midnight(s), _midnight(s) + now - start) for s in earlier) if known else None

    spent = kinds.spend(con, start=start, end=now)
    cells = {(kind, side): usd for kind, both in spent.by_kind.items()
             for side, usd in (("main", both - spent.sub_by_kind.get(kind, 0.0)), ("sub", spent.sub_by_kind.get(kind, 0.0)))}
    crate_usd, counts = crates(cells, crates_max=CRATES_MAX)
    holds = sorted(({"label": kind, "main_usd": cells[kind, "main"], "sub_usd": cells[kind, "sub"],
                     "main": counts[kind, "main"], "sub": counts[kind, "sub"]} for kind in spent.by_kind),
                   key=lambda h: h["main_usd"] + h["sub_usd"], reverse=True)
    agents = [dict(r) for r in con.execute(
        "select coalesce(a.description, '') as description, coalesce(a.type, '') as type, sum(r.usd) as usd from replies r"
        " left join agents a on a.id = r.agent where r.agent != '' and r.ts >= ? and r.ts < ? group by r.agent"
        " order by usd desc limit ?", (start, now, LIST_MAX))]
    sessions = [dict(r) for r in con.execute(
        "select coalesce(s.title, '') as title, r.session, sum(r.usd) as usd from replies r left join sessions s on s.id = r.session"
        " where r.ts >= ? and r.ts < ? group by r.session order by usd desc limit ?", (start, now, LIST_MAX))]
    return {
        "generated_at": now, "week_start": sunday.isoformat(), "prices_as_of": ledger.PRICES_AS_OF,
        "headline": _headline(datetime.fromtimestamp(now), total, usual_by_now, holds),
        "days": days, "scale_usd": scale, "total_usd": total, "usual_by_now_usd": usual_by_now, "weeks_of_history": len(earlier),
        "holds": holds, "crate_usd": crate_usd, "main_usd": spent.main_usd, "labelled_usd": spent.labelled_usd,
        "sides": ledger.spend(con, by="side", start=start, end=now),
        "projects": _top(con, "project", start, now), "models": _top(con, "model", start, now),
        "agents": agents, "sessions": sessions,
        "unpriced": con.execute("select count(*) from replies where usd is null and ts >= ? and ts < ?", (start, now)).fetchone()[0],
    }


def render(template: str, found: dict) -> str:
    """The page with the week inside it. Titles and prompts are other people's text, so `</` cannot close the script."""
    if template.count(_SLOT) != 1:
        raise ValueError(f"the page template must hold {_SLOT} exactly once")
    return template.replace(_SLOT, json.dumps(found).replace("</", "<\\/"))


def write_page(found: dict, out: Path) -> Path:
    """Copy the page and the ship into `out` and fill in the week. Returns the page to open."""
    assets = Path(__file__).resolve().parent.parent / "assets"
    for part in ("page", "ship"):
        shutil.copytree(assets / part, out / part, dirs_exist_ok=True)
    index = out / "page" / "index.html"
    index.write_text(render((assets / "page" / "index.html").read_text(), found))
    return index


def main(argv: list[str]) -> int:
    if argv not in (["week"], ["page"], ["page", "--open"]):
        print(__doc__, file=sys.stderr)
        return 2
    path = ledger.ledger_path()
    found = week(ledger.connect(path), now=time.time())
    if argv == ["week"]:
        print(json.dumps(found, indent=1))
        return 0
    index = write_page(found, path.parent)
    print(index)
    if argv[-1] == "--open":
        subprocess.run(["open", str(index)], check=True, timeout=10)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
