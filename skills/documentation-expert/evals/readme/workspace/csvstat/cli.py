"""Command line: csvstat FILE [options]."""
from __future__ import annotations

import argparse
import json
import logging
import os
from pathlib import Path

from csvstat.stats import read_columns, summarize

CACHE_DIR = Path(os.environ.get("CSVSTAT_CACHE_DIR", Path.home() / ".cache" / "csvstat"))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="csvstat", description="Summary statistics per CSV column.")
    parser.add_argument("file", type=Path)
    parser.add_argument("-d", "--delimiter", default=",", help="field separator (default ,)")
    parser.add_argument("-c", "--columns", help="comma-separated columns to include (default all)")
    parser.add_argument("--format", choices=["table", "json"], default="table")
    parser.add_argument("--log-level", default="WARNING", choices=["DEBUG", "INFO", "WARNING", "ERROR"])
    args = parser.parse_args(argv)
    logging.basicConfig(level=args.log_level)
    columns = read_columns(args.file, args.delimiter)
    if args.columns:
        wanted = args.columns.split(",")
        unknown = [c for c in wanted if c not in columns]
        if unknown:
            parser.error(f"unknown columns: {', '.join(unknown)}")
        columns = {c: columns[c] for c in wanted}
    stats = {name: summarize(values) for name, values in columns.items()}
    if args.format == "json":
        print(json.dumps(stats, indent=2))
    else:
        for name, s in stats.items():
            print(name.ljust(16), " ".join(f"{k}={v}" for k, v in s.items()))
    logging.getLogger(__name__).debug("cache dir %s", CACHE_DIR)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
