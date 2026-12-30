"""Sort usage by kind of work: build, fix, review, research, write, or unsorted.

A subagent is sorted by its job description. A turn of the main conversation (a typed prompt and
every reply up to the next one) takes the label a small model gave it (label.py, the only part that
calls one). Without a label it is sorted by what it did, because most prompts are "continue" or
"yes". What fits no rule stays "unsorted" and is shown as such.
"""
from __future__ import annotations

import re
import sqlite3
from collections import defaultdict
from typing import NamedTuple

__all__ = ["KINDS", "Spend", "of_agent", "of_turn", "spend"]

KINDS = ("build", "fix", "review", "research", "write", "unsorted")

# The earliest of these words in a text decides. "review" also covers testing and evaluating work.
_WORDS = re.compile(r"""\b(?:
    (?P<fix>fix\w*|repair\w*|debug\w*|patch\w*|resolve\w*)
  | (?P<review>re-?review\w*|review\w*|audit\w*|check\w*|verif\w*|fact-check\w*|blind|sceptic\w*|skeptic\w*|critique\w*
               |bug\ hunt|fresh-eyes|eval\w*|tests?|testing|acceptance|judg\w*|grad(?:e|ing)|validat\w*)
  | (?P<research>research\w*|survey\w*|investigat\w*|explor\w*|inventory|scout\w*|compar\w*|look\ up|find\ out)
  | (?P<write>write|writing|draft\w*|rewrite\w*|document\w*|docs|readme|summar\w*)
  | (?P<build>build\w*|implement\w*|create\w*|add|make|port|refactor\w*|polish\w*|integrat\w*|set\ up|wire)
)\b""", re.IGNORECASE | re.VERBOSE)
_DOC_SUFFIXES = (".md", ".txt", ".rst", "")
# A bare heredoc is not counted: most feed a throwaway script to an interpreter.
_SHELL_WRITES = re.compile(r"sed -i|\btee\b|\bcat\s*>|git apply|\bpatch -p")
_SHELL_CHECKS = re.compile(r"pytest|npm (?:run )?test|node --test|vitest|cargo test|go test|git diff|gh pr (?:view|diff|checks)")
_WEB = re.compile(r"^(?:WebSearch|WebFetch)$|firecrawl|Context7", re.IGNORECASE)


def _said(text: str) -> str | None:
    found = _WORDS.search(text)
    return found.lastgroup if found else None


def of_agent(description: str, agent_type: str) -> str:
    return _said(description) or _said(agent_type) or "unsorted"


def of_turn(text: str, tools: list[tuple[str, str]], agent_usd: dict[str, float]) -> str:
    """`tools` are (name, detail) as the ledger keeps them; `agent_usd` is the cost by kind of the agents it started."""
    said = _said(text)
    edits = [detail for name, detail in tools if name in ("Edit", "Write", "NotebookEdit")]
    shell = [detail for name, detail in tools if name == "Bash"]
    if any(d not in _DOC_SUFFIXES for d in edits) or any(_SHELL_WRITES.search(c) for c in shell):
        return "fix" if said == "fix" else "build"
    if edits:
        return "write"
    if agent_usd:
        return max(agent_usd, key=lambda kind: agent_usd[kind])
    if said:
        return said
    if any(_WEB.search(name) for name, _ in tools):
        return "research"
    if any(_SHELL_CHECKS.search(c) for c in shell):
        return "review"
    return "unsorted"


class Spend(NamedTuple):
    by_kind: dict[str, float]
    sub_by_kind: dict[str, float]  # the part of by_kind that subagents spent
    main_usd: float  # spent in typed turns of the main conversation
    labelled_usd: float  # the part of main_usd whose kind a model gave; the rest was sorted by rules


def spend(con: sqlite3.Connection, *, start: float, end: float) -> Spend:
    """Dollars by kind for replies from `start` up to `end`. Every reply lands in exactly one kind."""
    agent_kind = {r["id"]: of_agent(r["description"], r["type"]) for r in con.execute("select * from agents")}
    by_agent = dict(con.execute("select agent, coalesce(sum(usd), 0.0) from replies where agent != '' and ts >= ? and ts < ?"
                                " group by agent", (start, end)).fetchall())
    by_turn = dict(con.execute("select prompt, coalesce(sum(usd), 0.0) from replies where agent = '' and ts >= ? and ts < ?"
                               " group by prompt", (start, end)).fetchall())
    tools: dict[str, list[tuple[str, str]]] = defaultdict(list)
    started: dict[str, dict[str, float]] = defaultdict(lambda: defaultdict(float))
    # A turn can run past `end` or start before `start`: it is sorted by all it did, and only its cost is cut.
    for r in con.execute("select r.prompt, t.name, t.detail, a.id as agent from tools t join replies r on r.id = t.reply"
                         " left join agents a on a.tool_use = t.id where r.agent = '' and r.prompt in"
                         " (select prompt from replies where agent = '' and ts >= ? and ts < ?)", (start, end)):
        tools[r["prompt"]].append((r["name"], r["detail"]))
        if r["agent"]:
            started[r["prompt"]][agent_kind[r["agent"]]] += by_agent.get(r["agent"], 0.0) or 1e-9
    text = dict(con.execute("select id, text from prompts").fetchall())
    labels = dict(con.execute("select prompt, kind from labels").fetchall())
    total: dict[str, float] = defaultdict(float)
    main_usd = labelled_usd = 0.0
    for agent, usd in by_agent.items():
        total[agent_kind.get(agent, "unsorted")] += usd
    sub = dict(total)
    for prompt, usd in by_turn.items():
        # Replies with no typed prompt are scripted runs; nothing says what they were for.
        if not prompt:
            total["unsorted"] += usd
            continue
        main_usd += usd
        if prompt in labels:
            labelled_usd += usd
        total[labels.get(prompt) or of_turn(text[prompt], tools[prompt], dict(started[prompt]))] += usd
    return Spend(dict(total), sub, main_usd, labelled_usd)
