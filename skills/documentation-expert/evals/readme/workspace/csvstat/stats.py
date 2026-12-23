"""Summary statistics per column."""
from __future__ import annotations

import csv
import statistics
from pathlib import Path


def read_columns(path: Path, delimiter: str = ",") -> dict[str, list[str]]:
    with open(path, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f, delimiter=delimiter))
    return {name: [row[name] for row in rows] for name in (rows[0].keys() if rows else [])}


def summarize(values: list[str]) -> dict[str, float | int | str]:
    numbers = []
    for v in values:
        try:
            numbers.append(float(v))
        except ValueError:
            return {"type": "text", "count": len(values), "distinct": len(set(values))}
    return {"type": "number", "count": len(numbers), "mean": statistics.fmean(numbers),
            "min": min(numbers), "max": max(numbers)}
