"""Plants one listed change at a time in a private copy of a repo and records whether its tests notice.

    python run.py <repo> <changes.json> <out.json> --python <interpreter> [--tests tests] [--jobs 6]
                  [--only id,id] [--stub claude,osascript] [--never REGEX] [--timeout 150] [--users]

The repo is only read. Copies, a throwaway HOME and the stand-in programs live beside <out.json>.
Each change meets the tests that import its module and, with --users, if it survives, those of the modules that use that module.
Results already in <out.json> are kept, so a stopped run resumes with the same command.
<interpreter> needs pytest and the project's dependencies, and must import the package from the working
folder, not from an installed copy of the real repo.
"""
import argparse
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from queue import Queue

IGNORE = shutil.ignore_patterns(".git", ".venv", "node_modules", "__pycache__", ".pytest_cache", ".ruff_cache")
# A changed signal number once hung up on the session running the tests, so these lines are never changed.
NEVER = r"os\.kill\(|os\.killpg\(|signal\.\w+\(|\.send_signal\(|\.terminate\(|\.kill\("


def run(command: list[str], cwd: Path, env: dict, timeout_s: int) -> tuple[int | None, str]:
    """Exit code and output, or None when it ran out of time. Everything it started is stopped."""
    with subprocess.Popen(command, cwd=cwd, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, text=True, errors="replace", start_new_session=True) as p:
        try:
            out, _ = p.communicate(timeout=timeout_s)
            code = p.returncode
        except subprocess.TimeoutExpired:
            code, out = None, ""
        finally:
            try:
                os.killpg(p.pid, signal.SIGKILL)
            except (ProcessLookupError, PermissionError):
                pass
        return code, out


def _imports(file: str) -> re.Pattern:
    stem = Path(file).stem
    return re.compile(rf"^\s*(?:from [\w.]*\b{stem} import|from [\w.]+ import [^\n(]*\b{stem}\b|import [\w.]*\b{stem}\b)", re.MULTILINE)


def related(worker: Path, tests: str, file: str) -> list[str]:
    """The test files named for the changed module or importing it; the whole test folder when there are none."""
    stem, imports = Path(file).stem, _imports(file)
    found = sorted(str(f.relative_to(worker)) for f in (worker / tests).rglob("test_*.py") if f.stem == f"test_{stem}" or imports.search(f.read_text(errors="replace")))
    return found or [tests]


def through_users(worker: Path, tests: str, file: str) -> list[str]:
    """The other test files, those of the modules that import the changed one. A helper is often tested only through its user."""
    imports = _imports(file)
    users = [str(f.relative_to(worker)) for f in (worker / Path(file).parts[0]).rglob("*.py") if imports.search(f.read_text(errors="replace"))]
    direct = related(worker, tests, file)
    if direct == [tests]:
        return []
    return sorted({t for user in users for t in related(worker, tests, user)} - {tests, *direct})


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("repo", type=Path)
    ap.add_argument("changes", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--python", required=True)
    ap.add_argument("--tests", default="tests")
    ap.add_argument("--jobs", type=int, default=6)
    ap.add_argument("--only", default="")
    ap.add_argument("--stub", default="", help="programs to replace with one that fails, so no planted bug can run the real one")
    ap.add_argument("--never", default=NEVER, help="lines matching this are never changed")
    ap.add_argument("--timeout", type=int, default=150)
    ap.add_argument("--users", action="store_true", help="try a survivor on the tests of the modules that use the changed one too")
    a = ap.parse_args()
    began = time.monotonic()
    base = a.out.resolve().parent
    home, stubs = base / "home", base / "stubs"
    home.mkdir(parents=True, exist_ok=True)
    stubs.mkdir(exist_ok=True)
    for name in filter(None, a.stub.split(",")):
        (stubs / name).write_text("#!/bin/sh\nexit 1\n")
        (stubs / name).chmod(0o755)
    keep = {k: os.environ[k] for k in ("PATH", "TMPDIR", "LANG") if k in os.environ}
    env = keep | {"HOME": str(home), "PATH": f"{stubs}:{keep.get('PATH', '')}", "PYTHONDONTWRITEBYTECODE": "1"}

    changes = json.loads(a.changes.read_text())
    results = json.loads(a.out.read_text()) if a.out.exists() else {}
    never = re.compile(a.never)
    lines = {f: (a.repo / f).read_text().split("\n") for f in {m["file"] for m in changes}}
    for m in changes:
        if never.search(lines[m["file"]][m["line"] - 1]):
            results.setdefault(m["id"], {"status": "left out", "why": "on a line that signals or stops a process"})
    only = set(filter(None, a.only.split(",")))
    todo = [m for m in changes if m["id"] not in results and (not only or m["id"] in only)]

    workers = [base / f"work/{os.getpid()}-{n}" for n in range(a.jobs)]
    for w in workers:
        shutil.copytree(a.repo.resolve(), w, ignore=IGNORE)
    try:
        code, out = run([a.python, "-m", "pytest", "-q", "-p", "no:cacheprovider", a.tests], workers[0], env, a.timeout * 4)
        if code != 0:
            sys.exit(f"the unchanged copy does not pass its tests, so no result would mean anything:\n{out[-2000:]}")
        print(f"unchanged suite passes; {len(todo)} to run", flush=True)
        idle: Queue = Queue()
        for w in workers:
            idle.put(w)
        lock, done = threading.Lock(), [0]

        def one(m: dict) -> None:
            w = idle.get()
            file = w / m["file"]
            original = file.read_bytes()
            try:
                file.write_bytes(original[:m["start"]] + m["now_full"].encode() + original[m["end"]:])
                code, out = 0, ""
                for find in (related, through_users) if a.users else (related,):
                    if code == 0 and (files := find(w, a.tests, m["file"])):
                        code, out = run([a.python, "-m", "pytest", "-x", "-q", "-p", "no:cacheprovider", *files], w, env, a.timeout)
                if code == 0:
                    r = {"status": "survived"}
                else:
                    found = re.search(r"^(?:FAILED|ERROR) (\S+)", out, re.MULTILINE)
                    r = {"status": "caught", "by": "timeout" if code is None else found[1][:120] if found else f"exit {code}"}
            finally:
                file.write_bytes(original)
                idle.put(w)
            with lock:
                results[m["id"]] = r
                done[0] += 1
                if done[0] % 50 == 0 or done[0] == len(todo):
                    a.out.write_text(json.dumps(results))
                    print(done[0], f"{time.monotonic() - began:.0f} s", flush=True)

        with ThreadPoolExecutor(a.jobs) as pool:
            list(pool.map(one, todo))
    finally:
        a.out.write_text(json.dumps(results))
        for w in workers:
            shutil.rmtree(w, ignore_errors=True)
    counts: dict[str, int] = {}
    for m in changes:
        status = results.get(m["id"], {}).get("status", "not run")
        counts[status] = counts.get(status, 0) + 1
    print(counts, f"{time.monotonic() - began:.0f} s")


if __name__ == "__main__":
    main()
