"""SessionStart hook: list the registered scripts, so Claude knows they exist before a task starts.

SessionStart adds plain stdout to Claude's context. This only reads the registry. If the registry is broken it
says so on stdout and exits 0, because stderr from this event does not reach Claude.
"""
from __future__ import annotations

import io
import sys
from collections.abc import Callable
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import store
from store import Entry, RegistryError, Status

ACTIVE_MAX = 30
CANDIDATES_MAX = 10
LINE_LENGTH_MAX = 200
INPUTS_LENGTH_MAX = 100
ERROR_LENGTH_MAX = 250


def _last_used(home: Path, entry: Entry) -> float:
    try:
        return (home / entry.slug / "runs.log").stat().st_mtime
    except OSError:  # never run, or the folder is odd; the order is a convenience and must not stop the list
        return 0.0


def _shorten(text: str, length: int) -> str:
    return text if len(text) <= length else text[:length - 3].rstrip() + "..."


def _line(entry: Entry) -> str:
    task = " ".join(entry.task.split())  # registry text must not be able to start a new line in the context
    effects = " ".join("; ".join(entry.side_effects).split())
    suffix = f" [{_shorten(effects, LINE_LENGTH_MAX // 3)}]" if effects else ""
    inputs = f" ({_shorten(', '.join(entry.inputs), INPUTS_LENGTH_MAX)})" if entry.inputs else ""
    head = f"- {entry.slug}{inputs}: {task}"
    return _shorten(_shorten(head, LINE_LENGTH_MAX - len(suffix)) + suffix, LINE_LENGTH_MAX)


def _section(title: str, entries: list[Entry], limit: int) -> list[str]:
    if not entries:
        return []
    hidden = len(entries) - limit
    more = [f'{hidden} more; search with: registry.py find "<task>"'] if hidden > 0 else []
    return [title, *map(_line, entries[:limit]), *more]


def render(home: Path) -> str:
    by_use: Callable[[Entry], tuple[float, str]] = lambda entry: (-_last_used(home, entry), entry.slug)
    entries = sorted(store.load(home).values(), key=by_use)
    active = [entry for entry in entries if entry.status is Status.ACTIVE]
    candidates = [entry for entry in entries if entry.status is Status.CANDIDATE]
    lines = [
        *_section("Scripts for repeat tasks (run with the scriptify skill):", active, ACTIVE_MAX),
        *_section("Done once by hand, no script yet:" if active else "Done once by hand, no script yet (scriptify skill):",
                  candidates, CANDIDATES_MAX),
    ]
    return "\n".join(lines) or ("No scripts for repeat tasks are registered yet. "
                                "The scriptify skill registers tasks that will recur.")


def main() -> int:
    if isinstance(sys.stdout, io.TextIOWrapper):
        sys.stdout.reconfigure(errors="replace")  # a task may hold characters the locale cannot print
    try:
        print(render(store.home()))
    except RegistryError as error:
        print(f"The scriptify registry cannot be read, so no scripts are listed. Tell the user: {_shorten(' '.join(str(error).split()), ERROR_LENGTH_MAX)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
