#!/usr/bin/env python3
"""Compare models that score the same labeled items.

Usage: compare.py RESULTS.csv [--keep-min 0.9]
Columns: item,label,model,score,cost_usd,latency_ms. label is 1 (keep) or 0; an empty score is
a rejected answer, which counts as not kept. Each model's cut is the highest score that keeps
--keep-min of the good items in one half of the set; the table is measured on the other half.
"""

import argparse
import csv
import hashlib
import math
import statistics
import sys
from dataclasses import dataclass
from pathlib import Path

COLUMNS = {"item", "label", "model", "score", "cost_usd", "latency_ms"}


class InputError(ValueError):
    pass


@dataclass(frozen=True)
class Row:
    item: str
    good: bool
    score: float | None
    cost_usd: float
    latency_ms: float


def number(text: str, where: str) -> float:
    try:
        value = float(text)
    except ValueError:
        raise InputError(f"{where}: {text!r} is not a number") from None
    if not math.isfinite(value):
        raise InputError(f"{where}: {text!r} is not finite")
    return value


def load(path: Path) -> dict[str, list[Row]]:
    models: dict[str, dict[str, Row]] = {}
    labels: dict[str, str] = {}
    with path.open(newline="") as f:
        reader = csv.DictReader(f)
        missing = COLUMNS - set(reader.fieldnames or [])
        if missing:
            raise InputError(f"missing columns: {', '.join(sorted(missing))}")
        for r in reader:
            where = f"line {reader.line_num}"
            if r["label"] not in ("0", "1"):
                raise InputError(f"{where}: label must be 0 or 1, got {r['label']!r}")
            if labels.setdefault(r["item"], r["label"]) != r["label"]:
                raise InputError(f"{where}: {r['item']} has two different labels")
            rows = models.setdefault(r["model"], {})
            if r["item"] in rows:
                raise InputError(f"{where}: {r['model']} has {r['item']} twice")
            score = number(r["score"], where) if r["score"] else None
            cost, latency = number(r["cost_usd"], where), number(r["latency_ms"], where)
            rows[r["item"]] = Row(r["item"], r["label"] == "1", score, cost, latency)
    if not models:
        raise InputError("no rows")
    for model, rows in models.items():
        if absent := labels.keys() - rows.keys():
            raise InputError(f"{model} has no row for {len(absent)} items, e.g. {min(absent)}")
    return {model: list(rows.values()) for model, rows in models.items()}


def split(rows: list[Row]) -> tuple[list[Row], list[Row]]:
    """The same two halves for every model, with good and bad items shared evenly."""
    ordered = sorted(rows, key=lambda r: hashlib.sha256(r.item.encode()).hexdigest())
    good, bad = [r for r in ordered if r.good], [r for r in ordered if not r.good]
    if len(good) < 2 or len(bad) < 2:
        raise InputError("need at least 2 good and 2 bad items")
    return good[::2] + bad[::2], good[1::2] + bad[1::2]


def kept(rows: list[Row], cut: float) -> int:
    return sum(r.score is not None and r.score >= cut for r in rows)


def choose_cut(rows: list[Row], keep_min: float) -> float | None:
    """The highest score that keeps enough good items, or None when none does."""
    good = [r for r in rows if r.good]
    cuts = sorted({r.score for r in rows if r.score is not None}, reverse=True)
    return next((c for c in cuts if kept(good, c) >= keep_min * len(good)), None)


def interval_95(hits: int, total: int) -> tuple[float, float]:
    """Wilson score interval."""
    z = 1.959964
    p, denominator = hits / total, 1 + z * z / total
    centre = (p + z * z / (2 * total)) / denominator
    half = z * math.sqrt(p * (1 - p) / total + z * z / (4 * total * total)) / denominator
    return max(0.0, centre - half), min(1.0, centre + half)


def rate(hits: int, total: int) -> str:
    low, high = interval_95(hits, total)
    return f"{hits}/{total} ({hits / total:.0%}, {low:.0%}-{high:.0%})"


def report(models: dict[str, list[Row]], keep_min: float) -> str:
    lines = [
        "| Model | Cut | Good kept | Bad dropped | Rejected | Cost per 100 | Median ms |",
        "|---|---|---|---|---|---|---|",
    ]
    for number_, (model, rows) in enumerate(sorted(models.items())):
        choosing, held_out = split(rows)
        good, bad = [r for r in held_out if r.good], [r for r in held_out if not r.good]
        if number_ == 0:
            everything = f"{rate(len(good), len(good))} | {rate(0, len(bad))}"
            lines.append(f"| Keep everything | none | {everything} | 0 | $0 | n/a |")
        rejected = sum(r.score is None for r in rows)
        spent = f"${100 * statistics.fmean(r.cost_usd for r in rows):.4f}"
        median = f"{statistics.median(r.latency_ms for r in rows):.0f}"
        cut = choose_cut(choosing, keep_min)
        if cut is None:
            quality = f"none keeps {keep_min:.0%} | n/a | n/a"
        else:
            dropped = len(bad) - kept(bad, cut)
            quality = f"{cut:g} | {rate(kept(good, cut), len(good))} | {rate(dropped, len(bad))}"
        lines.append(f"| {model} | {quality} | {rejected}/{len(rows)} | {spent} | {median} |")
    lines += [
        "",
        "Good kept and bad dropped are measured on the half of the items that did not choose "
        "the cut, with 95% intervals. Rejected, cost and time cover all items.",
    ]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("results", type=Path)
    parser.add_argument("--keep-min", type=float, default=0.9)
    args = parser.parse_args(argv)
    if not 0 < args.keep_min <= 1:
        parser.error("--keep-min must be above 0 and at most 1")
    try:
        print(report(load(args.results), args.keep_min))
    except InputError as e:
        print(f"{args.results}: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
