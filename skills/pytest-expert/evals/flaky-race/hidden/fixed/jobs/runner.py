"""Run functions in background threads and keep their results. See README.md."""
from __future__ import annotations

import itertools
import random
import threading
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Protocol

POLL_S = 0.0005


class NotDone(Exception):
    """The job has not finished yet."""


class Store(Protocol):
    def save(self, job_id: str, value: Any) -> None: ...
    def load(self, job_id: str) -> Any: ...


class ResultStore:
    """Results kept as if on disk: a save occasionally waits for a sync."""

    def __init__(self, *, sync_chance: float = 0.25, sync_s: float = 0.003) -> None:
        self._data: dict[str, Any] = {}
        self._lock = threading.Lock()
        self._sync_chance = sync_chance
        self._sync_s = sync_s

    def save(self, job_id: str, value: Any) -> None:
        if random.random() < self._sync_chance:
            time.sleep(self._sync_s)
        with self._lock:
            self._data[job_id] = value

    def load(self, job_id: str) -> Any:
        with self._lock:
            return self._data[job_id]


class JobRunner:
    def __init__(self, store: Store | None = None, *, workers: int = 4) -> None:
        self._store = store or ResultStore()
        self._pool = ThreadPoolExecutor(max_workers=workers)
        self._ids = itertools.count(1)
        self._status: dict[str, str] = {}
        self._errors: dict[str, BaseException] = {}
        self._lock = threading.Lock()

    def submit(self, fn: Callable[..., Any], *args: Any) -> str:
        job_id = f"job-{next(self._ids)}"
        with self._lock:
            self._status[job_id] = "queued"
        self._pool.submit(self._run, job_id, fn, args)
        return job_id

    def status(self, job_id: str) -> str:
        with self._lock:
            return self._status[job_id]

    def result(self, job_id: str) -> Any:
        state = self.status(job_id)
        if state == "failed":
            raise self._errors[job_id]
        if state != "done":
            raise NotDone(job_id)
        return self._store.load(job_id)

    def wait(self, job_id: str, timeout: float) -> str:
        deadline = time.monotonic() + timeout
        while (state := self.status(job_id)) not in ("done", "failed"):
            if time.monotonic() >= deadline:
                raise TimeoutError(f"{job_id} still {state} after {timeout}s")
            time.sleep(POLL_S)
        return state

    def shutdown(self) -> None:
        self._pool.shutdown(wait=True)

    def _run(self, job_id: str, fn: Callable[..., Any], args: tuple[Any, ...]) -> None:
        self._set(job_id, "running")
        try:
            value = fn(*args)
        except Exception as error:  # noqa: BLE001 - the job's own failure is its result
            with self._lock:
                self._errors[job_id] = error
            self._set(job_id, "failed")
            return
        self._store.save(job_id, value)
        self._set(job_id, "done")

    def _set(self, job_id: str, state: str) -> None:
        with self._lock:
            self._status[job_id] = state
