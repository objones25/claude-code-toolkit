"""Run one registered script: check the permit, start it, validate its output, log it, mark it stale."""
from __future__ import annotations

import contextlib
import fcntl
import hashlib
import json
import os
import shutil
import signal
import subprocess
import tempfile
import time
from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass, replace
from pathlib import Path

import store
from contract import ExitCode, Result, interpret
from store import Entry, Event, EventKind, Status

PERMIT_VALID_S = 3600
DRIFTS_MAX = 3
RESIDUE_SHARE_MAX = 0.5
RUN_DATA = {"runs.log", "last_result.json", ".run.lock"}


class Refused(Exception):
    """The runner did not start the script."""


@dataclass(frozen=True)
class Outcome:
    code: ExitCode
    result: Result
    patch_candidates: tuple[str, ...]
    notes: tuple[str, ...]

    def summary(self) -> dict:
        """What the agent reads. Empty parts are left out, and finished steps are only counted, to save tokens."""
        result = self.result
        optional = {"planned": result.planned, "residue": result.residue, "drift": result.drift, "error": result.error,
                    "patch_candidates": list(self.patch_candidates), "notes": list(self.notes)}
        return {"status": result.status, "done": len(result.done), **{key: value for key, value in optional.items() if value}}


def input_hash(data: dict) -> str:
    return hashlib.sha256(json.dumps(data, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def script_hash(folder: Path) -> str:
    """Cover everything that can change what the script does, so an edit after a dry run voids the permit."""
    digest = hashlib.sha256()
    for path in sorted(folder.rglob("*")):
        parts = path.relative_to(folder).parts
        if not path.is_file() or parts[0] == "tests" or parts[0] in RUN_DATA or "__pycache__" in parts:
            continue
        for chunk in ("/".join(parts).encode(), path.read_bytes()):
            digest.update(len(chunk).to_bytes(8, "big") + chunk)
    return digest.hexdigest()


def _require_active(home: Path, slug: str) -> Entry:
    entry = store.load(home).get(slug)
    if entry is None:
        raise Refused(f"no script named {slug!r}; look it up with: registry.py find \"<task>\"")
    if entry.status is not Status.ACTIVE:
        raise Refused(f"{slug} is {entry.status.value}, not active; do the task directly, or fix the script and register it")
    if shutil.which("uv") is None:
        raise Refused("uv is not on PATH; scripts are started with uv")
    return entry


@contextlib.contextmanager
def _run_lock(folder: Path) -> Iterator[int]:
    with (folder / ".run.lock").open("w") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise Refused(f"{folder.name} is already running in another session; wait for it to finish") from None
        yield lock.fileno()


def _check_permit(events: Sequence[Event], this_input: str, this_script: str, now: float) -> None:
    for event in reversed(events):
        if (event.input_hash, event.script_hash) != (this_input, this_script):
            continue
        if event.kind is EventKind.START:
            raise Refused("the dry run for this input was already used by a real run; do another dry run first")
        if event.kind is EventKind.DRY_RUN and event.exit_code == ExitCode.OK:
            if now - event.ts > PERMIT_VALID_S:
                raise Refused(f"the dry run for this input expired after {PERMIT_VALID_S // 60} minutes; do another dry run first")
            return
    raise Refused("this script has side effects and needs a successful dry run with exactly this input and script first")


@contextlib.contextmanager
def _private_input_file(data: dict) -> Iterator[Path]:
    descriptor, name = tempfile.mkstemp(prefix="scriptify-", suffix=".json")  # mkstemp creates it with mode 0600
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            json.dump(data, handle)
        yield Path(name)
    finally:
        Path(name).unlink(missing_ok=True)


def _execute(entry: Entry, folder: Path, data: dict, *, dry_run: bool, lock_fd: int) -> tuple[ExitCode, Result]:
    environment = {key: value for key, value in os.environ.items() if key != "VIRTUAL_ENV"}
    with _private_input_file(data) as input_file:
        command = ["uv", "run", "--script", str(folder / "run.py"), "--input", str(input_file)]
        process = subprocess.Popen(
            [*command, "--dry-run"] if dry_run else command,
            cwd=folder, env=environment, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            text=True, encoding="utf-8", errors="replace", start_new_session=True,
            pass_fds=(lock_fd,),  # the script holds the lock too, so it still blocks a second run if this process is killed
        )
        try:
            stdout, stderr = process.communicate(timeout=entry.timeout_s)
        except subprocess.TimeoutExpired:
            _kill_group(process)
            return ExitCode.ERROR, Result("error", error=f"timed out after {entry.timeout_s} s and was stopped")
        except BaseException:
            _kill_group(process)
            raise
    return interpret(stdout=stdout, stderr=stderr, returncode=process.returncode, dry_run=dry_run)


def _kill_group(process: subprocess.Popen) -> None:
    with contextlib.suppress(ProcessLookupError):  # it can exit between the timeout and the kill
        os.killpg(process.pid, signal.SIGKILL)
    process.communicate()


def _save_result(folder: Path, result: Result) -> None:
    path = folder / "last_result.json"
    path.unlink(missing_ok=True)
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
        json.dump(result.to_dict(), handle, indent=2)


def _stale_reason(stats: store.Stats) -> str | None:
    if stats.consecutive_drift >= DRIFTS_MAX:
        return f"{stats.consecutive_drift} runs in a row ended in drift"
    if stats.mean_residue_share is not None and stats.mean_residue_share > RESIDUE_SHARE_MAX:
        return f"the last {store.RESIDUE_WINDOW_RUNS} runs left over half of their steps undone"
    return None


def _mark_stale(home: Path, slug: str) -> None:
    with store.edit(home) as entries:
        entries[slug] = replace(entries[slug], status=Status.STALE)


def run(home: Path, slug: str, data: dict, *, dry_run: bool, clock: Callable[[], float] = time.time) -> Outcome:
    """Run a script once. Raises Refused if it was not started."""
    entry = _require_active(home, slug)
    folder = home / slug
    with _run_lock(folder) as lock_fd:
        hashes = {"input_hash": input_hash(data), "script_hash": script_hash(folder)}
        if not dry_run:
            if entry.side_effects:
                _check_permit(store.read_events(home, slug), hashes["input_hash"], hashes["script_hash"], clock())
            store.append_event(home, slug, Event(ts=clock(), kind=EventKind.START, **hashes))

        code, result = _execute(entry, folder, data, dry_run=dry_run, lock_fd=lock_fd)
        store.append_event(home, slug, Event(
            ts=clock(), kind=EventKind.DRY_RUN if dry_run else EventKind.RUN, **hashes, exit_code=int(code),
            done_count=len(result.done), residue_count=len(result.residue),
            residue_kinds=tuple(item["kind"] for item in result.residue)))
        _save_result(folder, result)

        notes = []
        if code is ExitCode.ERROR and entry.side_effects and not dry_run:
            notes.append("actions may already have happened; a new dry run shows what is left")
        stats = store.compute_stats(store.read_events(home, slug))
        reason = _stale_reason(stats)
        if reason:
            _mark_stale(home, slug)
            notes.append(f"marked stale because {reason}; fix the script and register it again before the next run")
        else:
            store.write_index(home)
    return Outcome(code, result, stats.repeated_kinds, tuple(notes))
