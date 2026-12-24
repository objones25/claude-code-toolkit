#!/usr/bin/env python3
"""Start Cloudflare Workers in the local runtime and report which ones fail to start.

Usage: worker_smoke.py [--timeout-s N] WORKER_DIR...
Exits 0 when every worker starts, 1 when any does not, 2 when there is nothing to check.
"""

import argparse
import os
import re
import signal
import socket
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

CONFIGS = ("wrangler.toml", "wrangler.json", "wrangler.jsonc")
PARALLEL_MAX = 4  # each one runs its own copy of the runtime
ANSI = re.compile(r"\x1b\[[0-9;]*m")


def free_ports(count: int) -> list[int]:
    sockets = [socket.socket() for _ in range(count)]
    try:
        for s in sockets:
            s.bind(("127.0.0.1", 0))
        return [s.getsockname()[1] for s in sockets]
    finally:
        for s in sockets:
            s.close()


def failure(log: str) -> str:
    """The runtime's own error, or the end of the log when it gave none."""
    lines = [line.strip() for line in log.splitlines() if line.strip()]
    errors = [line for line in lines if "ERROR" in line or "Uncaught" in line]
    return "\n    ".join(errors[:3] or lines[-5:] or ["no output"])


def stop(process: subprocess.Popen) -> None:
    """End wrangler and the runtime it started, which share a process group."""
    for sig in (signal.SIGTERM, signal.SIGKILL):
        try:
            os.killpg(process.pid, sig)
        except ProcessLookupError:
            break
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            continue
    process.wait()


def check(folder: Path, ports: list[int], timeout_s: float) -> str | None:
    """None when the worker starts, otherwise what went wrong."""
    with tempfile.TemporaryDirectory() as tmp:
        log_path = Path(tmp) / "log"
        command = ["npx", "--no-install", "wrangler", "dev"]
        command += ["--port", str(ports[0]), "--inspector-port", str(ports[1])]
        command += ["--persist-to", str(Path(tmp) / "state")]
        with log_path.open("w") as log_file:
            process = subprocess.Popen(
                command,
                cwd=folder,
                stdin=subprocess.DEVNULL,
                stdout=log_file,
                stderr=subprocess.STDOUT,
                env={**os.environ, "WRANGLER_SEND_METRICS": "false"},
                start_new_session=True,
            )
        try:
            deadline = time.monotonic() + timeout_s
            while time.monotonic() < deadline:
                ended = process.poll() is not None  # before reading, so no output is missed
                log = ANSI.sub("", log_path.read_text(errors="replace"))
                if "failed to start" in log or ended:
                    return failure(log)
                if "Ready on" in log:
                    return None
                time.sleep(0.2)
            return f"not ready after {timeout_s:g} s\n    {failure(log_path.read_text())}"
        finally:
            stop(process)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("folders", nargs="+", type=Path, metavar="WORKER_DIR")
    parser.add_argument("--timeout-s", type=float, default=45)
    args = parser.parse_args(argv)
    workers = [f for f in args.folders if any((f / name).is_file() for name in CONFIGS)]
    if not workers:
        print("no folder with a wrangler config was given", file=sys.stderr)
        return 2
    ports = free_ports(2 * len(workers))
    pairs = [ports[i : i + 2] for i in range(0, len(ports), 2)]
    with ThreadPoolExecutor(PARALLEL_MAX) as pool:
        problems = list(pool.map(lambda w, p: check(w, p, args.timeout_s), workers, pairs))
    for worker, problem in zip(workers, problems):
        print(f"{worker.resolve().name}: {'ready' if problem is None else 'FAILED'}")
        if problem is not None:
            print(f"    {problem}")
    return 1 if any(p is not None for p in problems) else 0


if __name__ == "__main__":
    sys.exit(main())
