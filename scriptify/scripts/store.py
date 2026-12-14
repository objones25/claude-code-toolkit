"""Files under the scripts folder: registry.json, the generated INDEX.md and each script's runs.log."""
from __future__ import annotations

import contextlib
import fcntl
import json
import os
import re
import tempfile
from collections import Counter
from collections.abc import Iterator, Sequence
from dataclasses import asdict, dataclass
from datetime import datetime
from enum import StrEnum
from pathlib import Path

from contract import ExitCode

SLUG_RE = re.compile(r"[a-z0-9]+(-[a-z0-9]+)*")
DEFAULT_TIMEOUT_S = 600
RESIDUE_WINDOW_RUNS = 3
REJECTED_INPUT = "rejected_input"  # a patch candidate that is not a kind of residue
FINISHED_EXITS = (ExitCode.OK, ExitCode.PARTIAL)
INDEX_HEADER = (
    "# Script registry\n\nGenerated from registry.json and the run logs. Edits here are overwritten.\n\n"
    "| slug | task | triggers | status | side effects | last run | last residue | drifts in a row |\n"
    "|---|---|---|---|---|---|---|---|\n"
)


class RegistryError(Exception):
    """The registry, a run log or a slug cannot be used."""


class Status(StrEnum):
    CANDIDATE = "candidate"
    ACTIVE = "active"
    STALE = "stale"
    RETIRED = "retired"


class EventKind(StrEnum):
    START = "start"
    RUN = "run"
    DRY_RUN = "dry_run"
    SAVED = "saved"


@dataclass(frozen=True)
class Entry:
    slug: str
    task: str
    triggers: tuple[str, ...]
    status: Status
    side_effects: tuple[str, ...] = ()
    timeout_s: int = DEFAULT_TIMEOUT_S
    inputs: tuple[str, ...] = ()


@dataclass(frozen=True)
class Event:
    ts: float
    kind: EventKind
    input_hash: str = ""
    script_hash: str = ""
    exit_code: int | None = None
    done_count: int = 0
    residue_count: int = 0
    residue_kinds: tuple[str, ...] = ()


@dataclass(frozen=True)
class Stats:
    last_run: float | None
    last_residue_count: int | None
    consecutive_drift: int
    mean_residue_share: float | None
    repeated_kinds: tuple[str, ...]


def home() -> Path:
    override = os.environ.get("SCRIPTIFY_HOME")
    return Path(override) if override else Path.home() / ".claude" / "scripts"


def check_slug(slug: str) -> str:
    if not SLUG_RE.fullmatch(slug):
        raise RegistryError(f"invalid slug {slug!r}: use lowercase letters, digits and single hyphens, like weekly-grades")
    return slug


def _parse_entry(slug: str, fields: dict) -> Entry:
    texts = (fields["task"], *fields["triggers"], *fields["side_effects"], *fields["inputs"])
    if not all(isinstance(text, str) for text in texts) or not isinstance(fields["timeout_s"], int):
        raise TypeError("a field has the wrong type")
    return Entry(slug=check_slug(slug), task=fields["task"], triggers=tuple(fields["triggers"]),
                 status=Status(fields["status"]), side_effects=tuple(fields["side_effects"]),
                 timeout_s=fields["timeout_s"], inputs=tuple(fields["inputs"]))


def load(home: Path) -> dict[str, Entry]:
    path = home / "registry.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return {slug: _parse_entry(slug, fields) for slug, fields in data.items()}
    except FileNotFoundError:
        return {}
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        raise RegistryError(f"cannot read {path}: {error!r}") from error


def _write_atomically(path: Path, text: str) -> None:
    descriptor, temporary = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.")
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            handle.write(text)
        os.replace(temporary, path)
    except BaseException:
        os.unlink(temporary)
        raise


@contextlib.contextmanager
def edit(home: Path) -> Iterator[dict[str, Entry]]:
    """Change the registry under an exclusive lock. Nothing is written if the body raises."""
    home.mkdir(parents=True, exist_ok=True)
    with (home / ".registry.lock").open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        entries = load(home)
        yield entries
        data = {slug: {key: value for key, value in asdict(entries[slug]).items() if key != "slug"}
                for slug in sorted(entries)}
        _write_atomically(home / "registry.json", json.dumps(data, indent=2) + "\n")
        write_index(home)


def append_event(home: Path, slug: str, event: Event) -> None:
    folder = home / check_slug(slug)
    folder.mkdir(parents=True, exist_ok=True)
    line = (json.dumps(asdict(event)) + "\n").encode()
    descriptor = os.open(folder / "runs.log", os.O_RDWR | os.O_CREAT, 0o600)
    with os.fdopen(descriptor, "r+b") as log:
        fcntl.flock(log, fcntl.LOCK_EX)
        complete = log.read().rfind(b"\n") + 1
        log.seek(complete)
        log.truncate()  # drop a line that a crash cut short, or it would corrupt this one
        log.write(line)


def read_events(home: Path, slug: str) -> list[Event]:
    path = home / check_slug(slug) / "runs.log"
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return []
    except (OSError, ValueError) as error:
        raise RegistryError(f"cannot read {path}: {error!r}") from error
    complete_lines = text.split("\n")[:-1]  # text after the last newline is a write still in progress
    events = []
    for number, line in enumerate(complete_lines, start=1):
        try:
            fields = json.loads(line)
            events.append(Event(**{**fields, "kind": EventKind(fields["kind"]),
                                   "residue_kinds": tuple(fields["residue_kinds"])}))
        except (ValueError, KeyError, TypeError) as error:
            raise RegistryError(f"{path} line {number} is unreadable: {error!r}") from error
    return events


def _distinct_occasions(events: Sequence[Event]) -> list[Event]:
    """Finished real runs, plus the first dry run of each input that had no such run with residue.

    Questions answered at the dry run never reach a real run, so counting only real runs would hide them.
    """
    real = [event for event in events if event.kind is EventKind.RUN and event.exit_code in FINISHED_EXITS]
    seen = {event.input_hash for event in real if event.residue_kinds}
    occasions = list(real)
    for event in events:
        if event.kind is EventKind.DRY_RUN and event.residue_kinds and event.input_hash not in seen:
            seen.add(event.input_hash)
            occasions.append(event)
    return occasions


def compute_stats(events: Sequence[Event]) -> Stats:
    runs = [event for event in events if event.kind is EventKind.RUN]
    last_saved = max((i for i, event in enumerate(events) if event.kind is EventKind.SAVED), default=-1)
    current = events[last_saved + 1:]

    drifts = 0
    for event in current:
        if event.exit_code == ExitCode.DRIFT and event.kind in (EventKind.RUN, EventKind.DRY_RUN):
            drifts += 1
        elif event.kind is EventKind.RUN:
            drifts = 0

    finished = [event for event in current if event.kind is EventKind.RUN and event.exit_code in FINISHED_EXITS]
    share = None
    if len(finished) >= RESIDUE_WINDOW_RUNS:
        shares = [event.residue_count / max(event.done_count + event.residue_count, 1)
                  for event in finished[-RESIDUE_WINDOW_RUNS:]]
        share = sum(shares) / len(shares)

    occasions = Counter(kind for event in _distinct_occasions(current) for kind in set(event.residue_kinds))
    occasions[REJECTED_INPUT] = len({event.input_hash for event in current if event.exit_code == ExitCode.BAD_INPUT})
    return Stats(
        last_run=runs[-1].ts if runs else None,
        last_residue_count=runs[-1].residue_count if runs else None,
        consecutive_drift=drifts,
        mean_residue_share=share,
        repeated_kinds=tuple(sorted(kind for kind, count in occasions.items() if count >= 2)),
    )


def _index_row(home: Path, entry: Entry) -> str:
    try:
        stats = compute_stats(read_events(home, entry.slug))
        last_run = datetime.fromtimestamp(stats.last_run).date().isoformat() if stats.last_run is not None else "never"
        residue = "none" if stats.last_residue_count is None else str(stats.last_residue_count)
        history = [last_run, residue, str(stats.consecutive_drift)]
    except RegistryError:
        history = ["log unreadable"] * 3  # one bad log must not block edits to every other entry
    cells = [entry.slug, entry.task, "; ".join(entry.triggers), entry.status.value,
             "; ".join(entry.side_effects) or "none", *history]
    return "| " + " | ".join(" ".join(cell.replace("|", "\\|").split()) for cell in cells) + " |\n"


def write_index(home: Path) -> None:
    entries = load(home)
    rows = (_index_row(home, entries[slug]) for slug in sorted(entries))
    _write_atomically(home / "INDEX.md", INDEX_HEADER + "".join(rows))
