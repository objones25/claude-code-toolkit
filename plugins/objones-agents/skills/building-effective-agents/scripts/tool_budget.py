#!/usr/bin/env python3
"""Budget a tool result before it enters the model's context.

Wrap any tool that can return large text or record lists. The wrapper:
  1. caps the result at a token budget (rough estimate, see estimate_tokens); a single
     line longer than the whole budget is cut, and the hint says so,
  2. pages by line or record with an explicit offset,
  3. appends a visible, actionable hint so the agent knows it saw a slice and
     how to get the rest. Example format (numbers are illustrative):
     "[showing lines 1-200 of 1,483; call again with offset=200]".

Why the hint: a slice with no marker can be read as the whole result, and the model may
then report that later data does not exist. This is the skill's reasoning; no measurement
of hidden versus visible truncation was found.

Usage
  python tool_budget.py FILE [--offset N] [--max-tokens N]
  from tool_budget import budget_text, budget_records
"""
from __future__ import annotations

import argparse
import json
from dataclasses import dataclass
from typing import Any, Sequence

CHARS_PER_TOKEN = 4  # crude English average; use the provider's token counter when it matters


def estimate_tokens(text: str) -> int:
    return max(1, len(text) // CHARS_PER_TOKEN) if text else 0


@dataclass
class Budgeted:
    text: str
    truncated: bool
    next_offset: int | None
    total: int


def budget_text(text: str, offset: int = 0, max_tokens: int = 2_000, unit: str = "lines",
                tool_hint: str = "call again with offset={next}") -> Budgeted:
    """Return lines [offset, ...) that fit in max_tokens, plus a recovery hint."""
    lines = text.splitlines()
    total = len(lines)
    _check(offset, total, max_tokens)
    out, stop, cut = _take(lines, offset, max_tokens, unit, number_from=1)
    return _render(out, offset, stop, total, cut, unit, tool_hint)


def budget_records(records: Sequence[dict[str, Any]], fields: Sequence[str] | None = None,
                   offset: int = 0, limit: int = 20, max_tokens: int = 2_000) -> Budgeted:
    """Page a record list, keep only meaningful fields, cap by tokens.

    Pass `fields` to drop plumbing (UUIDs, mime types, internal URLs) the model
    can't use. Records are rendered one JSON object per line, which is easy to
    scan and cheap to parse back.
    """
    total = len(records)
    _check(offset, total, max_tokens)
    if limit < 1:
        raise ValueError(f"limit must be at least 1, got {limit}")
    page = records[offset: offset + limit]
    if fields:
        page = [{f: r.get(f) for f in fields if f in r} for r in page]
    # Keep one list entry per record. Splitting joined text would also split on the raw
    # U+2028 and U+2029 that ensure_ascii=False leaves in strings, and miscount records.
    rendered = [json.dumps(r, ensure_ascii=False, default=str) for r in page]
    out, stop, cut = _take(rendered, 0, max_tokens, "records", number_from=offset + 1)
    return _render(out, offset, offset + stop, total, cut, "records", "call again with offset={next}")


def _check(offset: int, total: int, max_tokens: int) -> None:
    if max_tokens < 1:
        raise ValueError(f"max_tokens must be at least 1, got {max_tokens}")
    if offset < 0 or (offset and offset >= total):
        raise ValueError(f"offset {offset} outside 0..{max(total - 1, 0)}")


def _take(lines: Sequence[str], start: int, max_tokens: int, unit: str, *,
          number_from: int) -> tuple[list[str], int, str]:
    """Lines from start that fit the budget, the index after the last one taken, and a cut note.

    number_from is the number shown to the model for lines[0], so a note names the right line.
    """
    out: list[str] = []
    used = 0
    i = start
    while i < len(lines):
        cost = estimate_tokens(lines[i]) + 1
        if out and used + cost > max_tokens:
            break
        keep = max_tokens * CHARS_PER_TOKEN
        if not out and len(lines[i]) > keep:
            # One line over the whole budget (minified JSON, a log blob): cut it, and say so.
            note = (f"{unit.rstrip('s')} {number_from + i} truncated to {keep:,} of {len(lines[i]):,} chars; "
                    "the rest is not retrievable by paging")
            return [lines[i][:keep]], i + 1, note
        out.append(lines[i])
        used += cost
        i += 1
    return out, i, ""


def _render(out: list[str], offset: int, stop: int, total: int, cut: str, unit: str,
            tool_hint: str) -> Budgeted:
    nxt = stop if stop < total else None
    truncated = offset > 0 or nxt is not None or bool(cut)
    body = "\n".join(out)
    if truncated:
        hint = f"[showing {unit} {offset + 1}-{stop} of {total:,}"
        hint += f"; {cut}" if cut else ""
        hint += f"; {tool_hint.format(next=nxt)}]" if nxt is not None else "; end reached]"
        body = f"{body}\n{hint}"
    return Budgeted(body, truncated, nxt, total)


def main(argv: Sequence[str] | None = None) -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("file")
    p.add_argument("--offset", type=int, default=0)
    p.add_argument("--max-tokens", type=int, default=2_000)
    a = p.parse_args(argv)
    b = budget_text(open(a.file, encoding="utf-8", errors="replace").read(), a.offset, a.max_tokens)
    print(b.text)


if __name__ == "__main__":
    main()
