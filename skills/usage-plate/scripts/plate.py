#!/usr/bin/env python3
"""The last seven days' usage as the numbers the plate draws: seven days, cargo by kind of work, and who spent it.

The seven local days end today, one for each mast they are drawn on. A day is compared
with the same weekday in earlier whole weeks, and never with fewer than USUAL_WEEKS_MIN of them.

    plate.py week              print this week as JSON
    plate.py page [--open]     write the page for this week and print its path
    plate.py refresh [--open-daily]   what the session hooks run: update the ledger, label new turns,
                               and store the week and the page
"""
from __future__ import annotations

import fcntl
import json
import math
import os
import shutil
import sqlite3
import subprocess
import sys
import time
from collections.abc import Callable
from datetime import date, datetime, timedelta
from datetime import time as clock
from pathlib import Path
from statistics import median
from textwrap import shorten

import kinds
import label as labeller
import ledger

__all__ = ["MAST_X", "SAIL_ROWS", "brief", "card", "crates", "load", "refresh", "render", "week", "write_page"]

WEEKS_BACK = 8
USUAL_WEEKS_MIN = 3
CRATES_MAX = 48
LIST_MAX = 5
SAIL_ROWS = 6
_SAIL_W = 5
_CARD_W = 70
MAST_X = tuple(6 + 9 * i for i in range(7))
LABEL_TURNS_MAX = 30  # per refresh; a busy day catches up over a few sessions
_WEEK_S = 7 * 86400
_FORECAST_PACE_MIN = 1 / 7  # under a day into the limit's week, one busy evening would decide the forecast
_TITLE_W = 50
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
    said = f"{now:%A} {part}: ${total:,.0f} in the last 7 days"
    if usual_by_now:
        said += f", {total / usual_by_now:.1f} times your usual for these days (${usual_by_now:,.0f})"
    elif usual_by_now is None:
        said += ", no usual yet to compare with"
    if holds and total:
        said += f". Most went on {holds[0]['label']} ({(holds[0]['main_usd'] + holds[0]['sub_usd']) / total:.0%})"
    return said + "."


def load(limits: dict | None, *, now: float) -> dict | None:
    """How full the plan's weekly limit was at its last reading, or None when no reading covers the present window."""
    window = (limits or {}).get("seven_day")
    if not window or window["resets_at"] <= now:
        return None
    used = window["used_percentage"] / 100
    # `pace` is how much of the seven-day window had gone by when the share was read.
    return {"used": min(used, 1.0), "over": used > 1, "pace": min(max(1 - (window["resets_at"] - limits["read_at"]) / _WEEK_S, 0.0), 1.0),
            "read_at": limits["read_at"], "resets_at": window["resets_at"]}


def week(con: sqlite3.Connection, *, now: float, limits: dict | None = None) -> dict:
    """Everything the plate shows for the seven local days that end with the day of `now` (Unix seconds)."""
    today = datetime.fromtimestamp(now).date()
    # Seven days back from today, so no mast is ever bare; a calendar week leaves most of them empty early on.
    opening = today - timedelta(days=6)
    start = _midnight(opening)
    first = con.execute("select min(ts) from replies").fetchone()[0]
    # Only the same seven days of earlier weeks that the ledger covers from their first day are a fair "usual".
    earlier = [s for k in range(1, WEEKS_BACK + 1)
               if first is not None and _midnight(s := opening - timedelta(weeks=k)) >= _midnight(datetime.fromtimestamp(first).date())]
    known = len(earlier) >= USUAL_WEEKS_MIN
    history_start = _midnight(min(earlier, default=opening))
    by_day = {r["key"]: r["usd"] for r in ledger.spend(con, by="day", start=history_start, end=now)}
    scale = max(by_day.values(), default=0.0)
    days = []
    for n in range(7):
        day = opening + timedelta(days=n)
        usd = by_day.get(day.isoformat(), 0.0)
        usual = median(by_day.get((s + timedelta(days=n)).isoformat(), 0.0) for s in earlier) if known else None
        days.append({"label": f"{day:%a}", "date": day.isoformat(), "usd": usd, "usual_usd": usual,
                     "share": usd / scale if scale else 0.0, "usual": None if usual is None else usual / scale if scale else 0.0,
                     "state": "today" if day == today else "past"})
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
        "generated_at": now, "counted_to": con.execute("select max(ts) from replies where ts < ?", (now,)).fetchone()[0],
        "week_start": opening.isoformat(), "prices_as_of": ledger.PRICES_AS_OF,
        "headline": _headline(datetime.fromtimestamp(now), total, usual_by_now, holds),
        "days": days, "scale_usd": scale, "total_usd": total, "usual_by_now_usd": usual_by_now, "weeks_of_history": len(earlier),
        "holds": holds, "crate_usd": crate_usd, "main_usd": spent.main_usd, "labelled_usd": spent.labelled_usd,
        "sides": ledger.spend(con, by="side", start=start, end=now),
        "projects": _top(con, "project", start, now), "models": _top(con, "model", start, now),
        "agents": agents, "sessions": sessions,
        "load": load(limits, now=now), "note": "",
        "unpriced": con.execute("select count(*) from replies where usd is null and ts >= ? and ts < ?", (start, now)).fetchone()[0],
    }


def _when(ts: float) -> str:
    return f"{datetime.fromtimestamp(ts):%a %-I:%M %p}"


def _limit_line(full: dict) -> str:
    """The plan's weekly limit and where it is heading, judged at the moment it was last read."""
    used, pace, read_at, resets_at = full["used"], full["pace"], full["read_at"], full["resets_at"]
    if used >= 1:
        verdict = "Nothing left"
    elif pace < _FORECAST_PACE_MIN:
        verdict = "Ahead of pace" if used > pace else "Within pace"
    elif used > pace:
        opened = resets_at - _WEEK_S
        verdict = f"At that rate it runs out around {datetime.fromtimestamp(opened + (read_at - opened) / used):%a %-I %p}"
    else:
        verdict = f"At that rate the week ends at {used / pace:.0%}"
    return (f"Weekly limit: {used:.0%} used, {pace:.0%} of the week gone (read {_when(read_at)})."
            f" {verdict}; resets {datetime.fromtimestamp(resets_at):%a %b %-d, %-I:%M %p}.")


def _opening(found: dict) -> list[str]:
    """The lines both cards start with: the limit if it is known, then the dollars, without a full stop."""
    said = f"Last 7 days: ${found['total_usd']:,.0f} at list prices"
    if usual := found["usual_by_now_usd"]:
        said += f", {found['total_usd'] / usual:.1f} times your usual"
    elif usual is None:
        said += ", no usual yet to compare with"
    return [*([_limit_line(found["load"])] if found["load"] else []), said]


def _folder(project: str) -> str:
    return Path(project).name or "no folder"


def brief(found: dict) -> str:
    """The card for every session after the day's first: the same opening, today, and the top project."""
    *limit, said = _opening(found)
    today = next(d["usd"] for d in found["days"] if d["state"] == "today")
    last = "full ship: /objones:usage-plate"
    if found["projects"] and found["total_usd"]:
        top = found["projects"][0]
        last = f"Top project: {_folder(top['key'])} ({top['usd'] / found['total_usd']:.0%}) · {last}"
    return "\n".join([*limit, f"{said} · today ${today:,.0f}", last, *([found["note"]] if found["note"] else [])])


def card(found: dict, *, color: bool) -> str:
    """The week as a small ship: a sail per day hoisted to its share, a notch at the usual, crates in the hull.

    It reads without colour: the notch is its own character and today flies a pennant.
    """
    red, bold = (("\x1b[31m", "\x1b[39m"), ("\x1b[1m", "\x1b[22m")) if color else (("", ""), ("", ""))
    # One list of cells per row, so a coloured cell still takes one column.
    names, top, boom, amounts = ([" "] * _CARD_W for _ in range(4))
    sails = [[" "] * _CARD_W for _ in range(SAIL_ROWS)]

    def put(row: list[str], x: int, text: str) -> None:
        row[x:x + len(text)] = text

    for d, x in zip(found["days"], MAST_X, strict=True):
        put(names, x - 1, d["label"])
        if d["state"] == "today":
            names[x - 1], names[x + 1] = bold[0] + names[x - 1], names[x + 1] + bold[1]
            top[x + 1] = "▶"
        for row in (top, boom, *sails):
            row[x] = "│"
        eighths = int(min(d["share"], 1.0) * SAIL_ROWS * 8) if d["state"] != "ahead" else 0
        for level in range(SAIL_ROWS):
            cloth = "█" if eighths >= (level + 1) * 8 else " ▁▂▃▄▅▆▇"[max(eighths - level * 8, 0)]
            put(sails[level], x + 1, cloth * _SAIL_W)
        if d["usual"] is not None:
            sails[min(int(d["usual"] * SAIL_ROWS), SAIL_ROWS - 1)][x] = f"{red[0]}┥{red[1]}"
        if d["state"] != "ahead":
            put(amounts, x - 2, f"${d['usd']:,.0f}")
    deck = list(" ◥" + "━" * (_CARD_W - 4) + "◤ ")
    for x in MAST_X:
        deck[x] = "┷"
    crates = " ".join("▪" * h["main"] + "▫" * h["sub"] for h in found["holds"])
    hold = f"  ◥ {crates.ljust(_CARD_W - 8)} ◤"
    rows = [names, top, *reversed(sails), boom, deck]
    *limit, said = _opening(found)
    lines = [*limit, said + ".", *("".join(r).rstrip() for r in rows), hold, "".join(amounts).rstrip()]
    sides = {s["key"]: s["usd"] for s in found["sides"]}
    lines.append(f"┥ your usual · ▪ you ${sides.get('main', 0):,.0f} · ▫ subagents ${sides.get('subagent', 0):,.0f}"
                 f" · each crate ${found['crate_usd']}")
    if found["holds"]:
        lines.append(" · ".join(f"{h['label']} ${h['main_usd'] + h['sub_usd']:,.0f}" for h in found["holds"]))
    if found["projects"]:
        lines.append(" · ".join(f"{_folder(p['key'])} ${p['usd']:,.0f}" for p in found["projects"][:3]))
    if found["sessions"]:
        top = found["sessions"][0]
        title = shorten(top["title"], _TITLE_W, placeholder="…") or f"untitled {top['session'][:8]}"
        lines.append(f"Biggest session: {title}, ${top['usd']:,.0f}")
    if found["note"]:
        lines.append(found["note"])
    if found["counted_to"]:
        lines.append(f"Counted to {_when(found['counted_to'])} · the ship: /objones:usage-plate")
    return "\n".join(lines)


def _store(path: Path, text: str) -> None:
    """Replace a file in one step, so a session starting meanwhile reads the old one or the new one, never half."""
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(text)
    os.replace(temporary, path)


def _label(con: sqlite3.Connection) -> None:
    labeller.run(con, work=ledger.ledger_path().parent / "labeller", turns_max=LABEL_TURNS_MAX, now=time.time())


def refresh(home: Path, root: Path, *, now: float, label: Callable[[sqlite3.Connection], object] = _label, open_daily: bool = False) -> bool:
    """Bring the ledger, the stored week and the page up to date. Returns False when another refresh is already running."""
    home.mkdir(parents=True, exist_ok=True)
    with open(home / "refresh.lock", "w") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return False
        con = ledger.connect(home / "ledger.sqlite")
        ledger.update(con, root)
        note = ""
        try:
            label(con)
        except labeller.LabelError as error:
            # The week is still right without new labels; the card says they are missing instead of hiding it.
            note = f"Kinds not labelled: {error}"
        limits = json.loads((home / "limits.json").read_text()) if (home / "limits.json").exists() else None
        found = {**week(con, now=now, limits=limits), "note": note}
        con.close()
        _store(home / "week.json", json.dumps(found))
        index = write_page(found, home)
        today = datetime.fromtimestamp(now).date().isoformat()
        opened = home / "opened"
        if open_daily and (not opened.exists() or opened.read_text() != today):
            _store(opened, today)
            subprocess.run(["open", str(index)], check=True, timeout=10)
    return True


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
    if argv not in (["week"], ["page"], ["page", "--open"], ["refresh"], ["refresh", "--open-daily"]):
        print(__doc__, file=sys.stderr)
        return 2
    path = ledger.ledger_path()
    if argv[0] == "refresh":
        refresh(path.parent, path.parent.parent / "projects", now=time.time(), open_daily=argv[-1] == "--open-daily")
        return 0
    limits = json.loads(path.with_name("limits.json").read_text()) if path.with_name("limits.json").exists() else None
    found = week(ledger.connect(path), now=time.time(), limits=limits)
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
