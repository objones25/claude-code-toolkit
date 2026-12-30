#!/usr/bin/env python3
"""Tally Claude Code usage from its transcripts into one small SQLite ledger.

Transcripts grow by gigabytes a week, so each line is read once: the ledger keeps a byte
offset per file and reads only what was added. Every reply is one row, keyed by its message
id, because Claude Code writes a reply as several lines that each repeat the whole usage.
Dollars are list prices as of PRICES_AS_OF, an estimate and not a bill.

    ledger.py update                         read what was added since the last run
    ledger.py spend --by day [--days 7]      day, model, side, project, session or agent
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
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

__all__ = ["PRICES_AS_OF", "connect", "ledger_path", "project_of", "spend", "update"]

SCHEMA_VERSION = 1  # raise it when the tables, the prices or what is read from a line change: the ledger is rebuilt
PROMPT_CHARS_MAX = 300
COMMAND_CHARS_MAX = 120

SCHEMA = """
create table files (path text primary key, offset integer not null, prompt text not null);
create table replies (id text primary key, ts real not null, session text not null, agent text not null,
                      prompt text not null, cwd text not null, project text not null, model text not null,
                      speed text not null, skill text not null, input integer not null, output integer not null,
                      thinking integer, cache_read integer not null, write_5m integer not null,
                      write_1h integer not null, usd real);
create index replies_ts on replies (ts);
create table tools (id text primary key, reply text not null, name text not null, detail text not null);
create table prompts (id text primary key, session text not null, ts real not null, text text not null);
create table agents (id text primary key, type text not null, description text not null, model text not null,
                     tool_use text not null);
create table sessions (id text primary key, title text not null);
"""
_TABLES = ("files", "replies", "tools", "prompts", "agents", "sessions")
# Not in _TABLES: a model was paid for these, so a rebuild keeps them.
_LABELS = "create table if not exists labels (prompt text primary key, kind text not null, model text not null, labelled_on text not null)"

# Cheap test before parsing. Inside a JSON string a quote is escaped, so these bytes only match real keys.
_WANTED = (b'"type":"assistant"', b'"kind":"human"', b'"promptSource":"typed"', b'"type":"ai-title"')
_WORKTREE = re.compile(r"^(.+?)/\.claude/worktrees/[^/]+")
_TEMP = ("/private/tmp/", "/tmp/", "/private/var/folders/", "/var/folders/")
_FILE_TOOLS = ("Edit", "Write", "Read", "NotebookEdit")


@dataclass(frozen=True)
class _Price:
    """US dollars per million tokens."""

    input: float
    output: float
    write_5m: float
    write_1h: float
    cache_read: float
    long_prompt_tokens: int | None = None  # a prompt over this many tokens is charged long_prompt_times for the whole request
    long_prompt_times: float = 1.0


# https://platform.claude.com/docs/en/about-claude/pricing, and equal to what Claude Code logs per session.
PRICES_AS_OF = "2026-12-29"
_PRICES = {
    "claude-fable-5-2": _Price(8, 40, 10, 16, 0.2),
    "claude-opus-5-6": _Price(4, 20, 5, 8, 0.2),
    "claude-opus-5-5": _Price(4, 20, 5, 8, 0.2),
    "claude-opus-4-8": _Price(5, 25, 6.25, 10, 0.5),
    "claude-sonnet-5-6": _Price(2, 10, 2.5, 4, 0.1),
    "claude-sonnet-5-5": _Price(2, 10, 2.5, 4, 0.1),
    "claude-haiku-5-5": _Price(0.1, 0.5, 0.125, 0.2, 0.01, long_prompt_tokens=100_000, long_prompt_times=5),
}

_GROUPS = {
    "day": "date(ts, 'unixepoch', 'localtime')",
    "model": "model",
    "side": "case when agent = '' then 'main' else 'subagent' end",
    "project": "project",
    "session": "session",
    "agent": "agent",
}


def ledger_path() -> Path:
    return Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude") / "usage-plate" / "ledger.sqlite"


def connect(path: Path) -> sqlite3.Connection:
    path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(path, timeout=10, isolation_level=None)
    con.row_factory = sqlite3.Row
    if con.execute("pragma user_version").fetchone()[0] != SCHEMA_VERSION:
        # The ledger is only a copy of the transcripts, so an old layout is dropped and read again.
        for name in _TABLES:
            con.execute(f"drop table if exists {name}")
        con.executescript(SCHEMA)
        con.execute(f"pragma user_version = {SCHEMA_VERSION}")
    con.execute(_LABELS)
    return con


def project_of(cwd: str) -> str:
    """The folder a reply's work belongs to: a worktree counts as its repo, any temp folder as 'scratch'."""
    if cwd.startswith(_TEMP):
        return "scratch"
    inside = _WORKTREE.match(cwd)
    return inside.group(1) if inside else cwd


def _usd(model: str, speed: str, input: int, output: int, cache_read: int, write_5m: int, write_1h: int) -> float | None:
    """List price of one reply, or None when the model or speed has no price here. Callers report those."""
    name = max((n for n in _PRICES if model.startswith(n)), key=len, default=None)
    if name is None or speed != "standard":
        return None
    p = _PRICES[name]
    usd = (input * p.input + output * p.output + cache_read * p.cache_read + write_5m * p.write_5m + write_1h * p.write_1h) / 1e6
    long = p.long_prompt_tokens is not None and input + cache_read + write_5m + write_1h > p.long_prompt_tokens
    return usd * p.long_prompt_times if long else usd


def _unix(timestamp: str) -> float:
    return datetime.fromisoformat(timestamp).timestamp()


def _detail(name: str, given: dict) -> str:
    """The little of a tool call that says what kind of work it was."""
    if name == "Bash":
        return str(given.get("command", ""))[:COMMAND_CHARS_MAX]
    if name in _FILE_TOOLS:
        return Path(str(given.get("file_path") or given.get("notebook_path") or "")).suffix
    if name == "Skill":
        return str(given.get("skill", ""))
    if name == "Agent":
        return str(given.get("subagent_type") or "general-purpose")
    return ""


def _typed_text(row: dict) -> str | None:
    """What the user typed in a user row, or None for tool results, hook text and agent reports."""
    origin = row.get("origin")
    human = (isinstance(origin, dict) and origin.get("kind") == "human") or row.get("promptSource") == "typed"
    if not human or row.get("isMeta") or row.get("isSidechain"):
        return None
    content = (row.get("message") or {}).get("content")
    if isinstance(content, list):
        content = "\n".join(b.get("text", "") for b in content if isinstance(b, dict) and b.get("type") == "text")
    return content if isinstance(content, str) else None


def _complete_lines(path: Path, offset: int) -> Iterator[tuple[bytes, int]]:
    """Each whole line after `offset`, with the offset just past it. A line still being written is left."""
    with open(path, "rb") as f:
        f.seek(offset)
        for raw in f:
            if not raw.endswith(b"\n"):
                return
            offset += len(raw)
            yield raw, offset


def _add_reply(con: sqlite3.Connection, row: dict, agent: str, prompt: str) -> int:
    message = row["message"]
    if message.get("model") == "<synthetic>":  # an error Claude Code wrote itself: no request was charged
        return 0
    # A missing key here means the transcript format changed, and every number after it would be wrong.
    usage = message["usage"]
    written = usage["cache_creation"]
    counts = (usage["input_tokens"], usage["output_tokens"], usage["cache_read_input_tokens"],
              written["ephemeral_5m_input_tokens"], written["ephemeral_1h_input_tokens"])
    speed = usage.get("speed") or "standard"
    cwd = row.get("cwd") or ""
    added = con.execute(
        "insert or ignore into replies values (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (message["id"], _unix(row["timestamp"]), row["sessionId"], agent, prompt, cwd, project_of(cwd), message["model"],
         speed, row.get("attributionSkill") or "", counts[0], counts[1],
         (usage.get("output_tokens_details") or {}).get("thinking_tokens"), counts[2], counts[3], counts[4],
         _usd(message["model"], speed, *counts))).rowcount
    # Each line of a reply holds only its own block, so the tools come from all of them.
    for block in message.get("content") or []:
        if block.get("type") == "tool_use":
            con.execute("insert or ignore into tools values (?, ?, ?, ?)",
                        (block["id"], message["id"], block["name"], _detail(block["name"], block.get("input") or {})))
    return added


def _read(con: sqlite3.Connection, path: Path, start: int, prompt: str) -> tuple[int, str, int, int]:
    """Add one file's new lines. Returns the new offset, the prompt now open, replies added and damaged lines."""
    agent = path.stem.removeprefix("agent-") if path.parent.name == "subagents" else ""
    offset, replies, damaged = start, 0, 0
    if agent:
        try:
            meta = json.loads(path.with_name(path.stem + ".meta.json").read_text())
            con.execute("insert or replace into agents values (?, ?, ?, ?, ?)",
                        (agent, meta.get("agentType") or "", meta.get("description") or "", meta.get("model") or "",
                         meta.get("toolUseId") or ""))
        except FileNotFoundError:
            pass  # a few agents have no meta file; their replies still count, without a job name
        except ValueError:
            damaged += 1  # still being written; the next run that finds this transcript longer reads it again
    for raw, offset in _complete_lines(path, start):
        if not any(w in raw for w in _WANTED):
            continue
        try:
            row = json.loads(raw)
        except ValueError:
            damaged += 1
            continue
        kind = row.get("type") if isinstance(row, dict) else None
        if kind == "assistant":
            replies += _add_reply(con, row, agent, prompt)
        elif kind == "user" and not agent and (text := _typed_text(row)) is not None:
            prompt = row.get("promptId") or row["uuid"]
            con.execute("insert or ignore into prompts values (?, ?, ?, ?)",
                        (prompt, row["sessionId"], _unix(row["timestamp"]), text.strip()[:PROMPT_CHARS_MAX]))
        elif kind == "ai-title" and row.get("aiTitle"):
            con.execute("insert or replace into sessions values (?, ?)", (row["sessionId"], row["aiTitle"]))
    return offset, prompt, replies, damaged


def update(con: sqlite3.Connection, root: Path) -> dict[str, int]:
    """Read every transcript line added under `root` since the last run. Returns what was read."""
    done = {r["path"]: r["offset"] for r in con.execute("select path, offset from files")}
    stats = {"files": 0, "replies": 0, "damaged": 0}
    for path in sorted(root.rglob("*.jsonl")) if root.is_dir() else []:
        size = path.stat().st_size
        if size == done.get(str(path)):
            continue
        con.execute("begin immediate")  # two updates running together must not read the same bytes twice
        try:
            seen = con.execute("select offset, prompt from files where path = ?", (str(path),)).fetchone()
            # A file rewritten shorter is read from the top; rows are keyed by id, so nothing counts twice.
            offset, prompt = (seen["offset"], seen["prompt"]) if seen and seen["offset"] <= size else (0, "")
            offset, prompt, replies, damaged = _read(con, path, offset, prompt)
            con.execute("insert or replace into files values (?, ?, ?)", (str(path), offset, prompt))
            con.execute("commit")
        except BaseException:
            con.execute("rollback")
            raise
        stats["files"] += 1
        stats["replies"] += replies
        stats["damaged"] += damaged
    return stats


def spend(con: sqlite3.Connection, *, by: str, start: float, end: float) -> list[dict]:
    """Replies from `start` up to `end` (Unix seconds), grouped. `unpriced` replies are missing from `usd`."""
    found = con.execute(
        f"select {_GROUPS[by]} as key, count(*) as replies, sum(usd is null) as unpriced, coalesce(sum(usd), 0.0) as usd,"
        " sum(input) as input, sum(output) as output, sum(thinking) as thinking, sum(cache_read) as cache_read,"
        " sum(write_5m) as write_5m, sum(write_1h) as write_1h"
        " from replies where ts >= ? and ts < ? group by key order by key", (start, end))
    return [dict(r) for r in found]


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description="Tally Claude Code usage from its transcripts.")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("update")
    p = sub.add_parser("spend")
    p.add_argument("--by", choices=sorted(_GROUPS), default="day")
    p.add_argument("--days", type=float, default=7)
    args = parser.parse_args(argv)
    path = ledger_path()
    con = connect(path)
    if args.command == "update":
        print(json.dumps(update(con, path.parent.parent / "projects")))
    else:
        now = time.time()
        print(json.dumps(spend(con, by=args.by, start=now - args.days * 86400, end=now), indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
