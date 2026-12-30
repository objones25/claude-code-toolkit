#!/usr/bin/env python3
"""Search earlier Claude Code sessions, and recap the latest ones when a session starts.

Claude Code already keeps every session as a JSONL transcript. This indexes what the user
typed, what Claude replied and what subagents reported (never other tool output) into one
SQLite full-text table, reading only the bytes added since the last run. Notes exported
from another memory tool sit beside them as their own source. No model is called.

    recall.py index                      bring the index up to date, however long it takes
    recall.py search WORDS [--project P] [--days N] [--limit N]
    recall.py show SESSION [LINE] [--around N]
    recall.py recent [--project P] [--limit N]
    recall.py corrections [--project P] [--days N] [--limit N]
    recall.py import-claude-mem [--db PATH]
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
from collections.abc import Iterator
from datetime import datetime, timedelta, timezone
from pathlib import Path

SCHEMA_VERSION = 2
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
# What the user says when Claude got something wrong. The observability dashboard holds the same list.
CORRECTIONS = [(c["key"], re.compile(c["pattern"], re.MULTILINE | re.IGNORECASE))
               for c in json.loads(Path(__file__).with_name("corrections.json").read_text())]

SCHEMA = """
create table files (path text primary key, offset integer not null, lines integer not null);
create table sessions (id text primary key, project text not null, cwd text, branch text, title text,
                       started text, ended text, first_prompt text, last_reply text, prs text);
create virtual table msgs using fts5(text, session unindexed, line unindexed, role unindexed, ts unindexed,
                                     source unindexed, tag unindexed, tokenize = 'porter unicode61');
"""


class RecallError(Exception):
    """A request that cannot be answered: no such session, a query with no words, a missing database."""


def config_dir() -> Path:
    return Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude")


def connect(path: Path) -> sqlite3.Connection:
    path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(path, timeout=10, isolation_level=None)
    con.row_factory = sqlite3.Row
    if con.execute("pragma user_version").fetchone()[0] != SCHEMA_VERSION:
        # The index is only a copy of the transcripts and exported notes, so an old layout is dropped and rebuilt.
        for name in ("msgs", "sessions", "files"):
            con.execute(f"drop table if exists {name}")
        con.executescript(SCHEMA)
        con.execute(f"pragma user_version = {SCHEMA_VERSION}")
    return con


def typed_or_replied(row: dict) -> str:
    """The typed prompt or the reply in one transcript row, or '' when it has neither."""
    # A compaction summary is stored as a user row and repeats earlier messages, so it is left out.
    if row.get("isMeta") or row.get("isSidechain") or row.get("isCompactSummary"):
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


def subagent_report(row: dict) -> str:
    """A subagent's final report in a user row, or ''. Background agents hand back; foreground ones return."""
    origin = row.get("origin")
    if isinstance(origin, dict) and origin.get("handback"):
        return str(origin.get("handbackReportText") or "").strip()
    result = row.get("toolUseResult")
    if not isinstance(result, dict) or "agentId" not in result or result.get("isAsync"):
        return ""
    parts = []
    content = (row.get("message") or {}).get("content")
    for block in content if isinstance(content, list) else []:
        if isinstance(block, dict) and block.get("type") == "tool_result":
            inner = block.get("content")
            parts += [inner] if isinstance(inner, str) else [b.get("text", "") for b in inner or [] if isinstance(b, dict)]
    return "\n".join(parts).strip()


def correction(text: str) -> tuple[str, str] | None:
    """The first correction pattern a typed prompt fits, with the line that shows it."""
    for key, pattern in CORRECTIONS:
        if found := pattern.search(text):
            return key, found.group(0).strip()
    return None


def one_line(text: str, chars_max: int) -> str:
    text = " ".join(text.split())
    return text if len(text) <= chars_max else text[: chars_max - 1] + "…"


def complete_lines(path: Path, offset: int) -> Iterator[tuple[bytes, int]]:
    """Each whole line after `offset`, with the offset just past it. A line still being written is left."""
    with open(path, "rb") as f:
        f.seek(offset)
        for raw in f:
            if not raw.endswith(b"\n"):
                return
            offset += len(raw)
            yield raw, offset


def add(con: sqlite3.Connection, text: str, session: str, line: int, role: str, ts: str | None,
        source: str, tag: str = "") -> None:
    con.execute("insert into msgs (text, session, line, role, ts, source, tag) values (?, ?, ?, ?, ?, ?, ?)",
                (text[:TEXT_CHARS_MAX], session, line, role, ts, source, tag))


def index_transcript(con: sqlite3.Connection, path: Path, offset: int, line_no: int) -> tuple[int, int]:
    session, project = path.stem, path.parent.name
    s = con.execute("select * from sessions where id = ?", (session,)).fetchone()
    s = dict(s) if s else {"id": session, "project": project, "cwd": None, "branch": None, "title": None,
                           "started": None, "ended": None, "first_prompt": None, "last_reply": None, "prs": None}
    for raw, offset in complete_lines(path, offset):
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
            ts = row.get("timestamp")
            if kind == "user" and (report := subagent_report(row)):
                add(con, report, session, line_no, "subagent", ts, "transcript")
                continue
            text = typed_or_replied(row)
            if not text:
                continue
            s["cwd"] = s["cwd"] or row.get("cwd")
            s["branch"] = s["branch"] or row.get("gitBranch")
            s["started"] = s["started"] or ts
            s["ended"] = ts or s["ended"]
            tag = ""
            if kind == "user":
                s["first_prompt"] = s["first_prompt"] or one_line(text, PROMPT_CHARS_MAX)
                tag = (correction(text[:TEXT_CHARS_MAX]) or ("", ""))[0]
            else:
                s["last_reply"] = one_line(text, REPLY_CHARS_MAX)
            add(con, text, session, line_no, kind, ts, "transcript", tag)
    con.execute("insert or replace into sessions values (:id, :project, :cwd, :branch, :title, :started, :ended,"
                " :first_prompt, :last_reply, :prs)", s)
    return offset, line_no


def index_notes(con: sqlite3.Connection, path: Path, offset: int, line_no: int) -> tuple[int, int]:
    """Notes exported from another tool: one JSON object a line with id, kind, project, ts and text."""
    source = path.parent.name
    for raw, offset in complete_lines(path, offset):
        line_no += 1
        note = json.loads(raw)  # this file is written by export_claude_mem, so a bad line is a bug to see
        session = f"{source}:{note['kind']}:{note['project']}"
        con.execute("insert or ignore into sessions (id, project) values (?, ?)", (session, note["project"]))
        add(con, note["text"], session, note["id"], note["kind"], note["ts"], source)
    return offset, line_no


def index_file(con: sqlite3.Connection, path: Path, indexer) -> None:
    """Index the complete lines added to one file since the last call."""
    con.execute("begin immediate")  # two sessions starting together must not index the same bytes twice
    try:
        seen = con.execute("select offset, lines from files where path = ?", (str(path),)).fetchone()
        offset, line_no = (seen["offset"], seen["lines"]) if seen else (0, 0)
        if path.stat().st_size < offset:  # rewritten shorter: start this file again
            con.execute("delete from msgs where session = ?", (path.stem,))
            con.execute("delete from sessions where id = ?", (path.stem,))
            offset, line_no = 0, 0
        offset, line_no = indexer(con, path, offset, line_no)
        con.execute("insert or replace into files values (?, ?, ?)", (str(path), offset, line_no))
        con.execute("commit")
    except BaseException:
        con.execute("rollback")
        raise


def update(con: sqlite3.Connection, root: Path, budget_s: float | None = None, only: str | None = None,
           imported: Path | None = None) -> int:
    """Index new text, newest files first. Returns how many changed files the budget left out."""
    deadline = None if budget_s is None else time.monotonic() + budget_s
    done = {r["path"]: r["offset"] for r in con.execute("select path, offset from files")}
    found = []
    for folder in ([root / only] if only else sorted(root.iterdir()) if root.is_dir() else []):
        if folder.is_dir() and not EXCLUDED_FOLDER.search(folder.name):
            # Top level only: subagent transcripts sit one folder deeper, and their reports are in the main one.
            found += [(p, index_transcript) for p in folder.glob("*.jsonl")]
    if imported and imported.is_dir() and not only:
        found += [(p, index_notes) for p in imported.glob("*/*.jsonl")]
    pending = []
    for path, indexer in found:
        stat = path.stat()
        if stat.st_size != done.get(str(path)):
            pending.append((stat.st_mtime, str(path), path, indexer))
    pending.sort(reverse=True, key=lambda p: p[:2])
    for i, (_, _, path, indexer) in enumerate(pending):
        if deadline is not None and time.monotonic() >= deadline:
            return len(pending) - i
        index_file(con, path, indexer)
    return 0


def since(days: int) -> str:
    return (datetime.now(timezone.utc) - timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%S")


def search(con: sqlite3.Connection, query: str, project: str | None = None, days: int | None = None,
           limit: int = 10) -> list[dict]:
    words = [w for w in query.split() if re.search(r"\w", w)]
    if not words:
        raise RecallError("the query has no words to search for")
    # Each word is quoted so that punctuation in it is text, not query syntax. Any word may match:
    # ranking puts the messages with the most and the rarest of them first.
    match = " OR ".join('"' + w.replace('"', '""') + '"' for w in words)
    sql = ("select m.session, cast(m.line as integer) as line, m.role, m.ts, m.source, s.project, s.title,"
           " snippet(msgs, 0, '[', ']', ' … ', 30) as excerpt"
           " from msgs m join sessions s on s.id = m.session where msgs match ?")
    args: list = [match]
    if project:
        sql += " and instr(s.project, ?) > 0"
        args.append(project)
    if days is not None:
        sql += " and m.ts >= ?"
        args.append(since(days))
    sql += " order by bm25(msgs), m.ts desc limit ?"
    return [dict(r) for r in con.execute(sql, [*args, limit])]


def corrections(con: sqlite3.Connection, project: str | None = None, days: int | None = None,
                limit: int = 20) -> list[dict]:
    """Typed prompts that corrected Claude, newest first, each with the line that shows it."""
    sql = ("select m.session, cast(m.line as integer) as line, m.ts, m.tag, m.text, m.source, s.project"
           " from msgs m join sessions s on s.id = m.session where m.tag != ''")
    args: list = []
    if project:
        sql += " and instr(s.project, ?) > 0"
        args.append(project)
    if days is not None:
        sql += " and m.ts >= ?"
        args.append(since(days))
    out = []
    for r in con.execute(sql + " order by m.ts desc limit ?", [*args, limit]):
        found = correction(r["text"])
        out.append({**dict(r), "said": found[1] if found else one_line(r["text"], 200)})
    return out


def show(con: sqlite3.Connection, prefix: str, line: int, around: int) -> list[dict]:
    """The message at or before `line` in one session, with `around` messages on each side."""
    ids = [r["id"] for r in con.execute("select id from sessions where substr(id, 1, ?) = ?", (len(prefix), prefix))]
    if not ids:
        raise RecallError(f"no session starts with {prefix!r}")
    if len(ids) > 1 and prefix not in ids:
        raise RecallError(f"{len(ids)} sessions start with {prefix!r}: give more of the id")
    session = prefix if prefix in ids else ids[0]
    cols = "cast(line as integer) as line, role, ts, text"
    before = con.execute(f"select {cols} from msgs where session = ? and cast(line as integer) <= ?"
                         " order by cast(line as integer) desc limit ?", (session, line, around + 1)).fetchall()
    after = con.execute(f"select {cols} from msgs where session = ? and cast(line as integer) > ?"
                        " order by cast(line as integer) limit ?", (session, line, around)).fetchall()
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


def export_claude_mem(db: Path, out: Path) -> dict[str, int]:
    """Copy claude-mem's notes and session summaries into plain JSONL that the index reads. Adds only new rows.

    The database is opened read-only. The JSONL is the lasting copy: the database can be deleted afterwards.
    """
    if not db.is_file():
        raise RecallError(f"no claude-mem database at {db}")
    src = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    src.row_factory = sqlite3.Row
    folder = out / "claude-mem"
    folder.mkdir(parents=True, exist_ok=True)

    def note_text(r: sqlite3.Row) -> str:
        try:
            facts = json.loads(r["facts"] or "[]")
        except ValueError:
            facts = [r["facts"]]
        facts = facts if isinstance(facts, list) else [facts]
        return "\n".join(str(p) for p in [r["title"], r["subtitle"], *facts, r["narrative"]] if p)

    def summary_text(r: sqlite3.Row) -> str:
        labels = [("Asked", "request"), ("Looked into", "investigated"), ("Learned", "learned"),
                  ("Done", "completed"), ("Next", "next_steps"), ("Notes", "notes")]
        return "\n".join(f"{label}: {r[col]}" for label, col in labels if r[col])

    written = {}
    for kind, table, text_of in [("note", "observations", note_text), ("summary", "session_summaries", summary_text)]:
        path = folder / f"{table}.jsonl"
        last = 0
        for raw, _ in complete_lines(path, 0) if path.exists() else []:
            last = json.loads(raw)["id"]
        count = 0
        with open(path, "a") as f:
            for r in src.execute(f"select * from {table} where id > ? order by id", (last,)):
                f.write(json.dumps({"id": r["id"], "kind": kind, "project": r["project"] or "unknown",
                                    "ts": r["created_at"], "text": text_of(r)}) + "\n")
                count += 1
        written[kind] = count
    src.close()
    return written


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


def where(hit: dict) -> str:
    """A hit's address as `show` takes it: a short id for a transcript, the whole one for imported notes."""
    session = hit["session"][:8] if hit["source"] == "transcript" else hit["session"]
    return f"{session} {hit['line']}"


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description="Search earlier Claude Code sessions.")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("index")
    sub.add_parser("recap")
    for name in ("search", "corrections"):
        p = sub.add_parser(name)
        if name == "search":
            p.add_argument("words", nargs="+")
        p.add_argument("--project", help="part of the project folder's name")
        p.add_argument("--days", type=int, help="only the last N days")
        p.add_argument("--limit", type=int, default=10 if name == "search" else 20)
    p = sub.add_parser("show")
    p.add_argument("session", help="a session id or its start, as search prints it")
    p.add_argument("line", type=int, nargs="?", default=1)
    p.add_argument("--around", type=int, default=3, help="messages on each side")
    p = sub.add_parser("recent")
    p.add_argument("--project", help="exact project folder name; default: the one for the current directory")
    p.add_argument("--limit", type=int, default=RECAP_SESSIONS_MAX)
    p = sub.add_parser("import-claude-mem")
    p.add_argument("--db", type=Path, default=Path.home() / ".claude-mem" / "claude-mem.db")
    args = parser.parse_args(argv)
    if args.cmd == "recap":
        return hook()

    home = config_dir() / "recall"
    con = connect(home / "index.sqlite")
    try:
        if args.cmd == "import-claude-mem":
            written = export_claude_mem(args.db, home / "imported")
            print(f"exported {written['note']} notes and {written['summary']} summaries to {home / 'imported' / 'claude-mem'}")
        left = update(con, config_dir() / "projects", imported=home / "imported",
                      budget_s=None if args.cmd in ("index", "import-claude-mem") else QUERY_BUDGET_S)
        if left:
            print(f"{left} changed files are not indexed yet; run `recall.py index` to finish.", file=sys.stderr)
        if args.cmd in ("index", "import-claude-mem"):
            for source, n in con.execute("select source, count(*) from msgs group by source"):
                print(f"{n} messages indexed from {source}")
        elif args.cmd == "search":
            for h in search(con, " ".join(args.words), args.project, args.days, args.limit):
                mark = "" if h["source"] == "transcript" else f" [{h['source']}]"
                print(f"{(h['ts'] or '')[:10]} {h['project']} {where(h)} {h['role']}{mark}: {one_line(h['excerpt'], 300)}")
        elif args.cmd == "corrections":
            for c in corrections(con, args.project, args.days, args.limit):
                print(f"{(c['ts'] or '')[:10]} {c['project']} {where(c)} {c['tag']}: {one_line(c['said'], 300)}")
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
