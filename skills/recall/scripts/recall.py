#!/usr/bin/env python3
"""Search earlier Claude Code sessions, and recap the latest ones when a session starts.

Claude Code already keeps every session as a JSONL transcript. This indexes what the user
typed and what Claude replied (never tool output) into one SQLite full-text table, reading
only the bytes added since the last run. No model is called.

    recall.py index                      bring the index up to date, however long it takes
    recall.py search WORDS [--project P] [--days N] [--limit N]
    recall.py show SESSION [LINE] [--around N]
    recall.py recent [--project P] [--limit N]
    recall.py recap                      SessionStart hook: reads the event on stdin
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sqlite3
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

SCHEMA_VERSION = 1
TEXT_CHARS_MAX = 4000  # per indexed message; longer replies are cut, which keeps the index small
PROMPT_CHARS_MAX = 300
REPLY_CHARS_MAX = 600
RECAP_CHARS_MAX = 1500
RECAP_SESSIONS_MAX = 5
HOOK_BUDGET_S = 5
QUERY_BUDGET_S = 20
# Folders that hold another tool's machine-written sessions, thousands of them, with nothing the user typed.
EXCLUDED_FOLDER = re.compile(r"claude-mem-observer")
# Cheap test before parsing: most lines are bookkeeping that holds none of these.
WANTED = (b'"user"', b'"assistant"', b"ai-title", b"pr-link")

SCHEMA = """
create table files (path text primary key, offset integer not null, lines integer not null);
create table sessions (id text primary key, project text not null, cwd text, branch text, title text,
                       started text, ended text, first_prompt text, last_reply text, prs text);
create virtual table msgs using fts5(text, session unindexed, line unindexed, role unindexed, ts unindexed);
"""


class RecallError(Exception):
    """A request that cannot be answered: no such session, or a query with no words."""


def config_dir() -> Path:
    return Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude")


def connect(path: Path) -> sqlite3.Connection:
    path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(path, timeout=10, isolation_level=None)
    con.row_factory = sqlite3.Row
    has_tables = con.execute("select count(*) from sqlite_master").fetchone()[0] > 0
    if con.execute("pragma user_version").fetchone()[0] != SCHEMA_VERSION:
        if has_tables:
            # The index is only a copy of the transcripts, so an old layout is dropped and rebuilt.
            for name in ("msgs", "sessions", "files"):
                con.execute(f"drop table if exists {name}")
        con.executescript(SCHEMA)
        con.execute(f"pragma user_version = {SCHEMA_VERSION}")
    return con


def message_text(row: dict) -> str:
    """The typed prompt or the reply in one transcript row, or '' when it has neither."""
    if row.get("isMeta") or row.get("isSidechain"):
        return ""
    content = (row.get("message") or {}).get("content")
    if isinstance(content, list):
        content = "\n".join(b.get("text", "") for b in content if isinstance(b, dict) and b.get("type") == "text")
    if not isinstance(content, str):
        return ""
    text = content.strip()
    # A user row that opens with a tag is command output or a system note, not something typed.
    if row.get("type") == "user" and text.startswith("<"):
        return ""
    return text


def one_line(text: str, chars_max: int) -> str:
    text = " ".join(text.split())
    return text if len(text) <= chars_max else text[: chars_max - 1] + "…"


def index_file(con: sqlite3.Connection, path: Path) -> None:
    """Index the complete lines added to one transcript since the last call."""
    session, project = path.stem, path.parent.name
    con.execute("begin immediate")  # two sessions starting together must not index the same bytes twice
    try:
        seen = con.execute("select offset, lines from files where path = ?", (str(path),)).fetchone()
        offset, line_no = (seen["offset"], seen["lines"]) if seen else (0, 0)
        if path.stat().st_size < offset:  # rewritten shorter: start this session again
            con.execute("delete from msgs where session = ?", (session,))
            con.execute("delete from sessions where id = ?", (session,))
            offset, line_no = 0, 0
        s = con.execute("select * from sessions where id = ?", (session,)).fetchone()
        s = dict(s) if s else {"id": session, "project": project, "cwd": None, "branch": None, "title": None,
                               "started": None, "ended": None, "first_prompt": None, "last_reply": None, "prs": None}
        with open(path, "rb") as f:
            f.seek(offset)
            for raw in f:
                if not raw.endswith(b"\n"):
                    break  # still being written; the next update reads it whole
                offset += len(raw)
                line_no += 1
                if not any(w in raw for w in WANTED):
                    continue
                try:
                    row = json.loads(raw)
                except ValueError:
                    continue  # a damaged line loses that line only
                if not isinstance(row, dict):
                    continue
                kind = row.get("type")
                if kind == "ai-title" and row.get("aiTitle"):
                    s["title"] = row["aiTitle"]
                elif kind == "pr-link" and row.get("prUrl"):
                    urls = s["prs"].split("\n") if s["prs"] else []
                    if row["prUrl"] not in urls:
                        s["prs"] = "\n".join([*urls, row["prUrl"]])
                elif kind in ("user", "assistant"):
                    text = message_text(row)
                    if not text:
                        continue
                    ts = row.get("timestamp")
                    s["cwd"] = s["cwd"] or row.get("cwd")
                    s["branch"] = s["branch"] or row.get("gitBranch")
                    s["started"] = s["started"] or ts
                    s["ended"] = ts or s["ended"]
                    if kind == "user":
                        s["first_prompt"] = s["first_prompt"] or one_line(text, PROMPT_CHARS_MAX)
                    else:
                        s["last_reply"] = one_line(text, REPLY_CHARS_MAX)
                    con.execute("insert into msgs (text, session, line, role, ts) values (?, ?, ?, ?, ?)",
                                (text[:TEXT_CHARS_MAX], session, line_no, kind, ts))
        con.execute("insert or replace into sessions values (:id, :project, :cwd, :branch, :title, :started, :ended,"
                    " :first_prompt, :last_reply, :prs)", s)
        con.execute("insert or replace into files values (?, ?, ?)", (str(path), offset, line_no))
        con.execute("commit")
    except BaseException:
        con.execute("rollback")
        raise


def update(con: sqlite3.Connection, root: Path, budget_s: float | None = None, only: str | None = None) -> int:
    """Index new transcript text, newest files first. Returns how many changed files the budget left out."""
    deadline = None if budget_s is None else time.monotonic() + budget_s
    done = {r["path"]: r["offset"] for r in con.execute("select path, offset from files")}
    pending = []
    for folder in ([root / only] if only else sorted(root.iterdir()) if root.is_dir() else []):
        if not folder.is_dir() or EXCLUDED_FOLDER.search(folder.name):
            continue
        for path in folder.glob("*.jsonl"):  # top level only: subagent transcripts sit one folder deeper
            stat = path.stat()
            if stat.st_size != done.get(str(path)):
                pending.append((stat.st_mtime, path))
    pending.sort(reverse=True)
    for i, (_, path) in enumerate(pending):
        if deadline is not None and time.monotonic() >= deadline:
            return len(pending) - i
        index_file(con, path)
    return 0


def search(con: sqlite3.Connection, query: str, project: str | None = None, days: int | None = None,
           limit: int = 10) -> list[dict]:
    words = [w for w in query.split() if re.search(r"\w", w)]
    if not words:
        raise RecallError("the query has no words to search for")
    # Each word is quoted so that punctuation in it is text, not full-text query syntax.
    match = " ".join('"' + w.replace('"', '""') + '"' for w in words)
    sql = ("select m.session, cast(m.line as integer) as line, m.role, m.ts, s.project, s.title,"
           " snippet(msgs, 0, '[', ']', ' … ', 30) as excerpt"
           " from msgs m join sessions s on s.id = m.session where msgs match ?")
    args: list = [match]
    if project:
        sql += " and instr(s.project, ?) > 0"
        args.append(project)
    if days is not None:
        sql += " and m.ts >= ?"
        args.append((datetime.now(timezone.utc) - timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%S"))
    sql += " order by bm25(msgs), m.ts desc limit ?"
    return [dict(r) for r in con.execute(sql, [*args, limit])]


def show(con: sqlite3.Connection, prefix: str, line: int, around: int) -> list[dict]:
    """The message at or before `line` in one session, with `around` messages on each side."""
    ids = [r["id"] for r in con.execute("select id from sessions where substr(id, 1, ?) = ?", (len(prefix), prefix))]
    if not ids:
        raise RecallError(f"no session starts with {prefix!r}")
    if len(ids) > 1:
        raise RecallError(f"{len(ids)} sessions start with {prefix!r}: give more of the id")
    cols = "cast(line as integer) as line, role, ts, text"
    before = con.execute(f"select {cols} from msgs where session = ? and cast(line as integer) <= ?"
                         " order by cast(line as integer) desc limit ?", (ids[0], line, around + 1)).fetchall()
    after = con.execute(f"select {cols} from msgs where session = ? and cast(line as integer) > ?"
                        " order by cast(line as integer) limit ?", (ids[0], line, around)).fetchall()
    return [dict(r) for r in [*reversed(before), *after]]


def recent(con: sqlite3.Connection, project: str, limit: int = RECAP_SESSIONS_MAX,
           exclude: str | None = None) -> list[dict]:
    # Claude Code titles the sessions a person runs; scripted runs have none and would crowd these out.
    rows = con.execute("select * from sessions where project = ? and title is not null and id != ?"
                       " order by ended desc limit ?", (project, exclude or "", limit))
    return [dict(r) for r in rows]


def recap(con: sqlite3.Connection, project: str, current: str | None) -> str:
    rows = recent(con, project, exclude=current)
    if not rows:
        return ""
    out = "Earlier sessions in this folder, newest first. The recall skill searches them and reads further."
    for r in rows:
        line = f"\n- {(r['started'] or '')[:10]} [{r['id'][:8]}] {r['title']}."
        if r["last_reply"]:
            line += f" Ended: {one_line(r['last_reply'], 200)}"
        if r["prs"]:
            line += " " + " ".join(r["prs"].split("\n"))
        if len(out) + len(line) > RECAP_CHARS_MAX:
            break
        out += line
    return out


def hook() -> int:
    try:
        event = json.load(sys.stdin)
    except ValueError:
        return 0
    transcript = event.get("transcript_path")
    if not transcript:
        return 0
    folder = Path(transcript).parent
    con = connect(config_dir() / "recall" / "index.sqlite")
    update(con, folder.parent, budget_s=HOOK_BUDGET_S, only=folder.name)
    text = recap(con, folder.name, event.get("session_id"))
    if text:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": text}}))
    return 0


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description="Search earlier Claude Code sessions.")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("index")
    sub.add_parser("recap")
    p = sub.add_parser("search")
    p.add_argument("words", nargs="+")
    p.add_argument("--project", help="part of the project folder's name")
    p.add_argument("--days", type=int, help="only the last N days")
    p.add_argument("--limit", type=int, default=10)
    p = sub.add_parser("show")
    p.add_argument("session", help="the start of a session id, as search prints it")
    p.add_argument("line", type=int, nargs="?", default=1)
    p.add_argument("--around", type=int, default=3, help="messages on each side")
    p = sub.add_parser("recent")
    p.add_argument("--project", help="exact project folder name; default: the one for the current directory")
    p.add_argument("--limit", type=int, default=RECAP_SESSIONS_MAX)
    args = parser.parse_args(argv)
    if args.cmd == "recap":
        return hook()

    root = config_dir() / "projects"
    con = connect(config_dir() / "recall" / "index.sqlite")
    left = update(con, root, budget_s=None if args.cmd == "index" else QUERY_BUDGET_S)
    if left:
        print(f"{left} changed transcripts are not indexed yet; run `recall.py index` to finish.", file=sys.stderr)
    try:
        if args.cmd == "index":
            print(f"{con.execute('select count(*) from sessions').fetchone()[0]} sessions indexed")
        elif args.cmd == "search":
            for h in search(con, " ".join(args.words), args.project, args.days, args.limit):
                print(f"{(h['ts'] or '')[:10]} {h['project']} {h['session'][:8]}:{h['line']} {h['role']}: "
                      f"{one_line(h['excerpt'], 300)}")
        elif args.cmd == "show":
            for m in show(con, args.session, args.line, args.around):
                print(f"--- line {m['line']} {m['role']} {m['ts'] or ''}\n{m['text']}")
        elif args.cmd == "recent":
            project = args.project or re.sub(r"[^A-Za-z0-9]", "-", os.getcwd())
            for r in recent(con, project, args.limit):
                print(f"{(r['started'] or '')[:10]} {r['id'][:8]} {r['title']}")
    except RecallError as e:
        print(f"recall: {e}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
