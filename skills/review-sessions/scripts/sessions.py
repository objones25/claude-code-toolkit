#!/usr/bin/env python3
"""Lay out past Claude Code sessions for a review, and check what the review says about them.

    sessions.py outline TRANSCRIPT...            copies, earlier reviews, time, cost, messages, slowest calls
    sessions.py show TRANSCRIPT FROM-TO [--chars N]   the rows around a line, tool calls and results included
    sessions.py check FINDINGS.json              every quote and duration against its transcript

Transcripts are only read. FINDINGS.json is a list of {"transcript", "lines": [from, to], "quote", "seconds"}:
the quote stands on one of the lines, and the seconds run from the first line to the last.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from collections.abc import Iterator
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

SKILLS = Path(__file__).resolve().parents[2]
sys.path += [str(SKILLS / "recall" / "scripts"), str(SKILLS / "usage-plate" / "scripts")]
import ledger  # noqa: E402
from recall import complete_lines, one_line  # noqa: E402

RUNNING_S = 600  # a session with a row this recent may still be going
MESSAGE_CHARS_MAX = 300
SLOWEST_CALLS = 12
ERRORS_MAX = 15
ASKS_USER = {"AskUserQuestion", "ExitPlanMode"}
UUID = re.compile(rb'"uuid":\s*"([^"\\]+)"')


@dataclass
class Message:
    line: int
    at: float
    text: str


@dataclass
class Call:
    line: int
    end_line: int
    name: str
    what: str
    seconds: float
    error: str


@dataclass
class Session:
    lines: int = 0
    ended: float = 0.0
    # Who the time went to. A gap counts once, however many calls were open in it.
    seconds: dict[str, float] = field(default_factory=lambda: dict.fromkeys(("claude", "tool", "background", "user"), 0.0))
    turns: list[tuple[Message, dict[str, float]]] = field(default_factory=list)
    messages: list[Message] = field(default_factory=list)
    calls: list[Call] = field(default_factory=list)
    replies: set[str] = field(default_factory=set)
    unfinished: list[int] = field(default_factory=list)
    damaged: list[int] = field(default_factory=list)


@dataclass
class Copy:
    session: str
    shared: int
    of: int
    last_line: int
    ids: frozenset[str] = field(repr=False)


@dataclass
class Review:
    path: Path
    prompt_line: int
    report_line: int | None
    went_on: bool


def rows(path: Path, damaged: list[int] | None = None) -> Iterator[tuple[int, dict]]:
    for n, (raw, _) in enumerate(complete_lines(path, 0), 1):
        try:
            row = json.loads(raw)
        except ValueError:
            if damaged is not None:
                damaged.append(n)
            continue
        if isinstance(row, dict):
            yield n, row


def unix(row: dict) -> float:
    return datetime.fromisoformat(row["timestamp"]).timestamp()


def blocks(row: dict) -> list[dict]:
    content = (row.get("message") or {}).get("content")
    if isinstance(content, str):
        return [{"type": "text", "text": content}]
    return [b for b in content or [] if isinstance(b, dict)]


def text_of(content: str | list | None) -> str:
    if isinstance(content, list):
        return "\n".join(b.get("text", "") for b in content if isinstance(b, dict))
    return content or ""


def typed(row: dict) -> str | None:
    """What the user typed in this row, at the prompt or while Claude was working."""
    queued = row.get("attachment") or {}
    if (queued.get("origin") or {}).get("kind") == "human":
        return text_of(queued.get("prompt"))
    if row.get("type") == "user" and (row.get("origin") or {}).get("kind") == "human" and not row.get("isMeta"):
        return text_of((row.get("message") or {}).get("content"))
    return None


def answered(row: dict) -> str | None:
    """The user's answer to a question, or their reason for rejecting a call."""
    result = row.get("toolUseResult")
    if isinstance(result, dict) and result.get("answers"):
        return json.dumps(result["answers"], ensure_ascii=False)
    return result if isinstance(result, str) and "user said:" in result else None


def read(path: Path, skip: frozenset[str] = frozenset()) -> Session:
    """One session's messages, calls and time, leaving out the rows whose uuid is in `skip`."""
    s = Session()
    open_calls: dict[str, tuple[int, float, dict]] = {}
    last: float | None = None
    turn_over = False
    for n, row in rows(path, s.damaged):
        s.lines = n
        if not row.get("timestamp") or row.get("uuid") in skip:
            continue
        at, kind = unix(row), row.get("type")
        said = typed(row)
        if said is not None:
            s.messages.append(Message(n, at, said))
        elif reply := answered(row):
            s.messages.append(Message(n, at, reply))
        # A turn_duration row marks a time, but its durationMs is not used: some count earlier turns again.
        if kind not in ("user", "assistant") and row.get("subtype") != "turn_duration":
            continue
        if row.get("isMeta") and not row.get("origin") and all(b.get("type") == "text" for b in blocks(row)):
            continue  # a hidden note, written with the row after it, which says whose the wait was
        # Rows stored again after a compaction keep their old time, which must not turn the clock back.
        gap, last = max(0.0, at - last) if last is not None else 0.0, max(at, last or at)
        origin = (row.get("origin") or {}).get("kind")
        if said is not None:
            # What the user types while Claude works is an attachment, so at a typed row Claude had stopped, even when
            # an interrupt, an error or a compaction left no end record. A call still open here was killed.
            who = "user"
            s.unfinished += [line for line, _, _ in open_calls.values()]
            open_calls.clear()
        elif open_calls:
            who = "user" if any(b["name"] in ASKS_USER for _, _, b in open_calls.values()) else "tool"
        elif kind == "user" and (origin not in (None, "human") or turn_over):  # a report, or a scheduled wake-up
            who = "background"
        else:
            who = "claude"
        turn_over = kind == "system"
        s.seconds[who] += gap
        if s.turns:
            s.turns[-1][1][who] += gap
        if kind == "system":
            continue
        if kind == "assistant" and row["message"].get("id"):
            s.replies.add(row["message"]["id"])
        if said is not None:
            s.turns.append((s.messages[-1], dict.fromkeys(s.seconds, 0.0)))
        for b in blocks(row):
            if b.get("type") == "tool_use":
                open_calls[b["id"]] = (n, at, b)
            elif b.get("type") == "tool_result" and b.get("tool_use_id") in open_calls:
                line, began, call = open_calls.pop(b["tool_use_id"])
                given = call.get("input") or {}
                what = given.get("description") or given.get("command") or json.dumps(given, ensure_ascii=False)
                s.calls.append(Call(line, n, call["name"], str(what), at - began,
                                    text_of(b.get("content")) if b.get("is_error") else ""))
    s.ended = last or 0.0
    s.unfinished += [line for line, _, _ in open_calls.values()]
    return s


def _ids(path: Path) -> set[str]:
    return {u.decode() for raw, _ in complete_lines(path, 0) for u in UUID.findall(raw)}


def _began(path: Path, shared: set[str]) -> tuple[str, str]:
    """When a transcript began, and when it first said something of its own ('' if it never did)."""
    stamped = [(r["timestamp"], r.get("uuid")) for _, r in rows(path) if r.get("timestamp")]
    return stamped[0][0], next((t for t, u in stamped if u and u not in shared), "")


def copies(path: Path) -> list[Copy]:
    """Earlier transcripts of the project whose rows this one repeats. A resumed session starts with such a copy, and
    its rows carry the new session's id, so only the uuids and the times show it."""
    mine, found = {r["uuid"]: n for n, r in rows(path) if r.get("uuid")}, []
    for other in sorted(path.parent.glob("*.jsonl")):
        if other != path and (both := mine.keys() & _ids(other)) and _began(other, both) < _began(path, both):
            found.append(Copy(other.stem, len(both), len(mine), max(mine[u] for u in both), frozenset(both)))
    return found


def copied_ids(copied: list[Copy]) -> frozenset[str]:
    return frozenset().union(*(c.ids for c in copied))


def reviews(path: Path, root: Path) -> list[Review]:
    """Other sessions in which the user typed this transcript's path, with the last reply of that turn: usually a review."""
    name, began, ended = f"{path.stem}.jsonl", None, 0.0
    for _, row in rows(path):
        if row.get("timestamp"):
            began, ended = began or unix(row), max(ended, unix(row))
    found = []
    for other in sorted(root.glob("*/*.jsonl")):
        if other == path or other.stem == os.environ.get("CLAUDE_CODE_SESSION_ID") or other.stat().st_mtime < (began or 0.0) or name.encode() not in other.read_bytes():
            continue
        prompt = report = None
        report_at = 0.0
        for n, row in rows(other):
            said = typed(row)
            if said is not None and row.get("type") == "user":
                if prompt:
                    break
                prompt = n if name in said else None
            elif prompt and row.get("type") == "assistant" and any(b.get("type") == "text" for b in blocks(row)):
                report, report_at = n, unix(row)
        if prompt:
            found.append(Review(other, prompt, report, bool(report) and ended > report_at))
    return found


def _agents(path: Path) -> set[str]:
    return {f.stem.removeprefix("agent-") for f in (path.with_suffix("") / "subagents").glob("agent-*.jsonl")}


def costs(path: Path, replies: set[str], copied: list[Copy]) -> list[str]:
    """What this transcript's own replies and subagents cost. The ledger files a reply that stands in two transcripts
    under one of them, so its session column can't tell a resumed copy from the original."""
    agents = _agents(path).difference(*(_agents(path.with_name(f"{c.session}.jsonl")) for c in copied))
    own = {"replies": json.dumps(sorted(replies)), "agents": json.dumps(sorted(agents))}
    con = ledger.connect(ledger.ledger_path())
    ledger.update(con, ledger.ledger_path().parent.parent / "projects")
    lines = []
    for r in con.execute("select agent = '' as main, model, count(distinct agent) as agents, sum(usd) as usd, sum(usd is null) as unpriced,"
                         " max(input + cache_read + write_5m + write_1h) as context"
                         " from replies where (agent = '' and id in (select value from json_each(:replies)))"
                         " or agent in (select value from json_each(:agents))"
                         " group by main, model order by main desc, usd desc", own):
        who = "main conversation" if r["main"] else f"{r['agents']} subagents"
        lines.append(f"  ${r['usd'] or 0:.2f} {who} on {r['model']}, largest context {r['context'] // 1000}k tokens"
                     + (f", {r['unpriced']} replies without a known price" if r["unpriced"] else ""))
    for r in con.execute("select a.type, a.description, sum(r.usd) as usd, (max(r.ts) - min(r.ts)) / 60 as minutes, r.agent from replies r"
                         " join agents a on a.id = r.agent where r.agent in (select value from json_each(:agents)) group by r.agent order by usd desc limit 8", own):
        lines.append(f"    ${r['usd'] or 0:.2f} {r['minutes']:.1f} min {r['type']}: {one_line(r['description'], 80)} (agent-{r['agent']}.jsonl)")
    return lines


def times(seconds: dict[str, float]) -> str:
    return ", ".join(f"{k} {v / 60:.1f}" for k, v in seconds.items() if v >= 3) or "under 3 s"


def outline(path: Path, root: Path) -> None:
    copied = copies(path)
    s = read(path, copied_ids(copied))
    print(f"\n# {path.stem}  ({s.lines} lines, read {datetime.now().strftime('%H:%M')})")
    for c in copied:
        print(f"! copy of {c.session[:8]}: {c.shared} of {c.of} records are shared, up to line {c.last_line}. They are left out below.")
    if datetime.now(timezone.utc).timestamp() - s.ended < RUNNING_S:
        print("! may be still running: its last row is under 10 minutes old, so a verdict now covers only part of it.")
    for r in reviews(path, root):
        print(f"! named in a prompt in {r.path} line {r.prompt_line}, answered at {r.report_line}"
              + (". This session went on after that." if r.went_on else ""))
    if s.damaged:
        print(f"! {len(s.damaged)} lines can't be parsed: {s.damaged[:10]}")
    print("Minutes: " + times(s.seconds))
    print("Cost at API prices:", *costs(path, s.replies, copied), sep="\n")
    print("Messages (line, minutes until the next one):")
    spent = {m.line: t for m, t in s.turns}
    for m in s.messages:
        print(f"  {m.line} {one_line(m.text, MESSAGE_CHARS_MAX)}\n      " + (times(spent[m.line]) if m.line in spent else "sent or answered while Claude worked"))
    print("Slowest calls (they can overlap):")
    for c in sorted(s.calls, key=lambda c: -c.seconds)[:SLOWEST_CALLS]:
        print(f"  {c.line}-{c.end_line} {c.seconds:.0f}s {c.name} {one_line(c.what, 140)}")
    failed = [c for c in s.calls if c.error]
    print(f"Failed or blocked calls: {len(failed)}")
    for c in failed[:ERRORS_MAX]:
        print(f"  {c.line}-{c.end_line} {c.seconds:.0f}s {one_line(c.error, 140)}")
    if s.unfinished:
        print(f"Calls that never returned: lines {s.unfinished}")


def show(path: Path, first: int, last: int, chars: int) -> None:
    for n, row in rows(path):
        if n > last:
            return
        if n < first or row.get("type") not in ("user", "assistant", "attachment"):
            continue
        at = (row.get("timestamp") or "")[11:19]
        if row["type"] == "attachment":
            print(n, at, "attachment", json.dumps(row.get("attachment"), ensure_ascii=False)[:chars])
        for b in blocks(row):
            if b.get("type") == "text":
                print(n, at, row["type"], b["text"][:chars])
            elif b.get("type") == "tool_use":
                print(n, at, "call", b["name"], json.dumps(b.get("input"), ensure_ascii=False)[:chars])
            elif b.get("type") == "tool_result":
                print(n, at, "error" if b.get("is_error") else "result", text_of(b.get("content"))[:chars])


def strings(value: object) -> Iterator[str]:
    if isinstance(value, str):
        yield value
    elif isinstance(value, (list, dict)):
        for v in value.values() if isinstance(value, dict) else value:
            yield from strings(v)


def wrong(finding: dict) -> str | None:
    """Why a finding doesn't match its transcript, or None when it does."""
    first, last = finding["lines"]
    cited = {n: r for n, r in rows(Path(finding["transcript"])) if first <= n <= last}
    if first not in cited or last not in cited:
        return f"the transcript has no line {first} or no line {last}"
    if not finding["quote"] or not any(
            finding["quote"] in t for r in cited.values() for t in (*strings(r), json.dumps(r, ensure_ascii=False))):  # `show` prints JSON
        return "the quote is not on these lines"
    if not (cited[first].get("timestamp") and cited[last].get("timestamp")):
        return "the first or last line has no time: cite the message or call beside it"
    measured = unix(cited[last]) - unix(cited[first])
    if abs(measured - finding["seconds"]) > max(2, 0.02 * measured):
        return f"it says {finding['seconds']} seconds, and the lines are {measured:.0f} apart"
    return None


def check(path: Path) -> int:
    findings = json.loads(path.read_text())
    bad = 0
    for f in findings:
        why = wrong(f)
        bad += why is not None
        print(f"{'WRONG' if why else 'ok   '} {Path(f['transcript']).stem[:8]} {f['lines'][0]}-{f['lines'][1]} {why or one_line(f['quote'], 80)}")
    print(f"{len(findings)} findings, {bad} wrong")
    return 1 if bad else 0


def span(text: str) -> tuple[int, int]:
    first, _, last = text.partition("-")
    return int(first), int(last or first)


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("outline")
    p.add_argument("transcripts", nargs="+", type=Path)
    p = sub.add_parser("show")
    p.add_argument("transcript", type=Path)
    p.add_argument("lines", type=span)
    p.add_argument("--chars", type=int, default=700)
    p = sub.add_parser("check")
    p.add_argument("findings", type=Path)
    args = parser.parse_args(argv)
    if args.command == "check":
        return check(args.findings)
    if args.command == "show":
        show(args.transcript, *args.lines, args.chars)
        return 0
    for path in args.transcripts:
        outline(path.resolve(strict=True), ledger.ledger_path().parent.parent / "projects")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
