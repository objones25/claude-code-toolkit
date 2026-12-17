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
import threading
import time
from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass, replace
from pathlib import Path

import store
from contract import ExitCode, Result, interpret
from store import Entry, Event, EventKind, RegistryError, Status

PERMIT_VALID_S = 3600
DRIFTS_MAX = 3
RESIDUE_SHARE_MAX = 0.5
RUN_DATA = {"runs.log", "last_result.json", ".run.lock", ".input.json"}
STOP_SIGNALS = (signal.SIGTERM, signal.SIGHUP, signal.SIGINT)


class Refused(Exception):
    """The runner did not start the script."""


class _Stopped(Exception):
    """Something asked the runner to stop while the script was running."""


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
    try:
        entry = store.load(home).get(slug)
    except RegistryError as error:
        raise Refused(str(error)) from error
    if entry is None:
        raise Refused(f"no script named {slug!r}; look it up with: registry.py find \"<task>\"")
    if entry.status is not Status.ACTIVE:
        raise Refused(f"{slug} is {entry.status.value}, not active; do the task directly, or fix the script and register it")
    if not (home / slug / "run.py").is_file():
        raise Refused(f"{home / slug / 'run.py'} is missing; restore it from git in {home}")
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
        if event.kind is EventKind.DRY_RUN:
            if event.exit_code != ExitCode.OK:
                raise Refused("the latest dry run for this input did not succeed; fix that and do another dry run first")
            if now < event.ts:
                raise Refused("the dry run is dated in the future, so the clock changed; do another dry run first")
            if now - event.ts > PERMIT_VALID_S:
                raise Refused(f"the dry run for this input expired after {PERMIT_VALID_S // 60} minutes; do another dry run first")
            return
    raise Refused("this script has side effects and needs a successful dry run with exactly this input and script first")


@contextlib.contextmanager
def _private_input_file(folder: Path, data: dict) -> Iterator[Path]:
    """A fixed name, so that if this process is killed outright the next run replaces the file."""
    path = folder / ".input.json"
    _write_private(path, data)
    try:
        yield path
    finally:
        path.unlink(missing_ok=True)


@contextlib.contextmanager
def _raise_on_stop_signals() -> Iterator[None]:
    """Let a stopped runner still stop the script, delete the input and report. Signals only work in the main thread."""
    if threading.current_thread() is not threading.main_thread():
        yield
        return

    def stop(number: int, _frame: object) -> None:
        raise _Stopped(signal.Signals(number).name)

    previous = {number: signal.signal(number, stop) for number in STOP_SIGNALS}
    try:
        yield
    finally:
        for number, handler in previous.items():
            signal.signal(number, handler)


def _execute(entry: Entry, folder: Path, data: dict, *, dry_run: bool, lock_fd: int) -> tuple[ExitCode, Result]:
    environment = {key: value for key, value in os.environ.items() if key != "VIRTUAL_ENV"}
    # Output goes to files: with pipes, a child process the script leaves behind would keep the runner waiting.
    with (_private_input_file(folder, data) as input_file, tempfile.TemporaryFile() as stdout,
          tempfile.TemporaryFile() as stderr):
        command = ["uv", "run", "--script", str(folder / "run.py"), "--input", str(input_file)]
        try:
            with _raise_on_stop_signals():
                returncode = _run_process([*command, "--dry-run"] if dry_run else command, entry.timeout_s,
                                          env=environment, stdout=stdout, stderr=stderr, pass_fds=(lock_fd,))
        except subprocess.TimeoutExpired:
            return ExitCode.ERROR, Result("error", error=f"timed out after {entry.timeout_s} s and was stopped")
        except _Stopped as signal_name:
            return ExitCode.ERROR, Result("error", error=f"the runner received {signal_name} and stopped the script")
        texts = []
        for stream in (stdout, stderr):
            stream.seek(0)
            texts.append(stream.read().decode("utf-8", errors="replace"))
    return interpret(stdout=texts[0], stderr=texts[1], returncode=returncode, dry_run=dry_run)


def _run_process(command: list[str], timeout_s: int, **options) -> int:
    """Run in its own process group and always end the whole group.

    The script inherits the run lock through pass_fds, so it still blocks a second run if this process is killed.
    """
    process = subprocess.Popen(command, stdin=subprocess.DEVNULL, start_new_session=True, **options)
    try:
        return process.wait(timeout=timeout_s)
    finally:
        with contextlib.suppress(ProcessLookupError, PermissionError):  # the group is already gone; macOS says EPERM
            os.killpg(process.pid, signal.SIGKILL)
        process.wait()


def _write_private(path: Path, data: dict) -> None:
    path.unlink(missing_ok=True)
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
        json.dump(data, handle, indent=2)


def _stale_reason(stats: store.Stats) -> str | None:
    if stats.consecutive_drift >= DRIFTS_MAX:
        return f"{stats.consecutive_drift} runs in a row ended in drift"
    if stats.mean_residue_share is not None and stats.mean_residue_share > RESIDUE_SHARE_MAX:
        return f"the last {store.RESIDUE_WINDOW_RUNS} runs left over half of their steps undone"
    return None


def _mark_stale(home: Path, slug: str) -> None:
    with store.edit(home) as entries:
        entries[slug] = replace(entries[slug], status=Status.STALE)


def _record(home: Path, slug: str, event: Event, result: Result) -> tuple[tuple[str, ...], list[str]]:
    """Log a finished run. Returns the patch candidates and any notes for the agent."""
    store.append_event(home, slug, event)
    _write_private(home / slug / "last_result.json", result.to_dict())
    stats = store.compute_stats(store.read_events(home, slug))
    candidates, notes = stats.repeated_kinds, []
    if store.REJECTED_INPUT in candidates:
        if event.exit_code == ExitCode.BAD_INPUT:
            notes.append("this script has refused other input before; if this value was a reasonable one to send, finish the"
                         " task, then make it accept the value and save the patch")
        else:  # the refused values are not logged, so only the run that was refused can act on this
            candidates = tuple(kind for kind in candidates if kind != store.REJECTED_INPUT)
    reason = _stale_reason(stats)
    if reason is None:
        store.write_index(home)
        return candidates, notes
    _mark_stale(home, slug)
    return candidates, [*notes, f"marked stale because {reason}; fix the script and register it again before the next run"]


def run(home: Path, slug: str, data: dict, *, dry_run: bool, clock: Callable[[], float] = time.time) -> Outcome:
    """Run a script once. Raises Refused if it was not started. Once it was, always returns what it reported."""
    entry = _require_active(home, slug)
    unknown = sorted(set(data) - {*entry.inputs, "answers"})
    if unknown:  # a script would ignore these without a word, and a detail the user gave would be lost
        raise Refused(f"{slug} does not take {', '.join(map(repr, unknown))}; it takes: {', '.join(entry.inputs) or 'nothing'}")
    folder = home / slug
    with _run_lock(folder) as lock_fd:
        this_input, this_script = input_hash(data), script_hash(folder)
        try:
            events = store.read_events(home, slug)
            if not dry_run:
                if entry.side_effects:
                    _check_permit(events, this_input, this_script, clock())
                store.append_event(home, slug, Event(clock(), EventKind.START, this_input, this_script))
        except (OSError, RegistryError) as error:
            raise Refused(f"{error}; move the log aside if it cannot be repaired") from error

        code, result = _execute(entry, folder, data, dry_run=dry_run, lock_fd=lock_fd)
        notes = []
        if entry.side_effects and not dry_run and code not in (ExitCode.OK, ExitCode.DRIFT, ExitCode.PARTIAL):
            notes.append("actions may already have happened; a new dry run shows what is left")
        event = Event(clock(), EventKind.DRY_RUN if dry_run else EventKind.RUN, this_input, this_script, exit_code=int(code),
                      done_count=len(result.done), residue_count=len(result.residue),
                      residue_kinds=tuple(item["kind"] for item in result.residue))
        try:
            patch_candidates, more = _record(home, slug, event, result)
        except (OSError, RegistryError) as error:
            patch_candidates, more = (), [f"the script ran, but the run could not be recorded: {error}"]
    return Outcome(code, result, patch_candidates, (*notes, *more))
