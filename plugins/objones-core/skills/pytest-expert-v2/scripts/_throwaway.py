"""What plant.py and replay.py share: copies of the project, pytest runs in them, and the results.

Each run also loads a copy of this file as a pytest plugin, which records one result per test.
"""

import argparse
import contextlib
import importlib.util
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

if sys.version_info < (3, 11):  # noqa: UP036 - older Pythons must get one line, not a traceback
    print("cannot check: these scripts need Python 3.11 or later", file=sys.stderr)
    sys.exit(2)

PLUGIN = "_throwaway_plugin"
ORIGINAL, TREE, REPORT = "THROWAWAY_ORIGINAL", "THROWAWAY_TREE", "THROWAWAY_REPORT"
STOP_SIGNALS = (signal.SIGINT, signal.SIGTERM, signal.SIGHUP)
RANK = {"passed": 0, "skipped": 1, "failed": 2}


class CannotCheck(Exception):
    """No trustworthy answer is possible: one line on stderr and exit 2."""


class Stopped(BaseException):
    """Ctrl-C or SIGTERM, raised so that cleanup runs on the way out."""


def _stop(signum, _frame):
    for each in STOP_SIGNALS:
        signal.signal(each, signal.SIG_IGN)  # a second Ctrl-C must not cut cleanup short
    raise Stopped(signum)


def main(script, argv, parser):
    """Parses `argv`, runs `script(args, pytest_args)` and turns every failure into an exit code."""
    for each in STOP_SIGNALS:
        signal.signal(each, _stop)
    split = argv.index("--") if "--" in argv else len(argv)
    try:
        args = parser.parse_args(argv[:split])
        if importlib.util.find_spec("pytest") is None:
            raise CannotCheck(f"pytest is not installed for {sys.executable}")
        if any(str(Path.cwd()) in arg for arg in argv[split + 1 :]):
            raise CannotCheck("give pytest paths relative to the project, or the original files run")
        return script(args, argv[split + 1 :])
    except Stopped as stopped:
        return 128 + stopped.args[0]
    except Exception as error:  # noqa: BLE001 - the top of the program: report it, never a traceback
        known = isinstance(error, CannotCheck)
        message = str(error) if known else f"{type(error).__name__}: {error}"
        print("cannot check:", " ".join(message.split()), file=sys.stderr)
        return 2


class Parser(argparse.ArgumentParser):
    def error(self, message):
        raise CannotCheck(message)


@contextlib.contextmanager
def scratch_dir():
    with tempfile.TemporaryDirectory(prefix="throwaway-") as made:
        yield Path(made).resolve()


def git(*args, stdin=None):
    if shutil.which("git") is None:
        raise CannotCheck("git is not installed")
    done = subprocess.run(["git", *args], input=stdin, check=False, capture_output=True,
                          timeout=120)
    if done.returncode:
        if b"not a git repository" in done.stderr:
            raise CannotCheck("this script needs a git repository, and there is none here")
        raise CannotCheck(f"git {args[0]}: {os.fsdecode(done.stderr).strip().splitlines()[0]}")
    return done.stdout


def project_files():
    """Tracked and untracked files under the current folder, without ignored ones or bytecode."""
    listed = os.fsdecode(git("ls-files", "-co", "--exclude-standard", "-z")).split("\0")
    return [name for name in listed if name and "__pycache__" not in Path(name).parts]


def link_inside(root, path, target):
    """Makes `path` a symlink, only if it stays inside `root`: a plant must never write outside."""
    if not Path(os.path.normpath(path.parent / target)).is_relative_to(root):
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    path.symlink_to(target)
    return True


def copy_files(source, names, dest):
    """Copies `names` from `source` (resolved) to `dest`; a link within the project stays a link."""
    for name in names:
        src, dst = source / name, dest / name
        if src.is_symlink():
            real = Path(os.path.realpath(src))
            if real.is_relative_to(source):
                link_inside(dest, dst, os.path.relpath(real, src.parent.resolve()))
                continue
        if src.is_file():
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)


@dataclass
class Run:
    code: int | None = None  # None: stopped by the time limit
    results: dict = field(default_factory=dict)  # node id -> (status, first line of the failure)
    unloadable: set = field(default_factory=set)  # could not import or find what it names
    running: str = ""  # the last test started
    last_line: str = ""
    finished: bool = False  # pytest reached the end of its session

    def failed(self):
        return {test: msg for test, (status, msg) in self.results.items() if status == "failed"}

    def red(self):
        """A test failed or the run died. A non-zero exit alone (coverage threshold) is neither."""
        return not self.finished or bool(self.failed())


def _outside_tree(path, tree, original):
    """Whether `path` leads to the user's own files (installed packages and the venv do not count)."""
    real = Path(os.path.realpath(path))
    installed = "site-packages" in real.parts or real.is_relative_to(os.path.realpath(sys.prefix))
    return real.is_relative_to(original) and not real.is_relative_to(tree) and not installed


def run_pytest(tree, original, scratch, pytest_args, timeout_s):
    plugin_dir, report, output = scratch / "plugin", scratch / "report.jsonl", scratch / "output.txt"
    plugin_dir.mkdir(exist_ok=True)
    shutil.copyfile(__file__, plugin_dir / f"{PLUGIN}.py")
    report.write_text("")
    inherited = [p for p in os.environ.get("PYTHONPATH", "").split(os.pathsep) if p]
    paths = [tree / "src", tree, plugin_dir]
    paths += [p for p in inherited if not _outside_tree(p, tree, original)]
    env = {
        **os.environ,
        "PYTHONPATH": os.pathsep.join(map(str, paths)),
        "PYTHONDONTWRITEBYTECODE": "1",
        ORIGINAL: str(original), TREE: str(tree), REPORT: str(report),
    }
    env.pop("PYTHONPYCACHEPREFIX", None)
    # ours come last, so that -x or --maxfail in the project's settings cannot cut a run short
    command = [sys.executable, "-m", "pytest", *pytest_args, "-q", "-p", PLUGIN,
               "-p", "no:cacheprovider", "-p", "no:randomly",
               "--continue-on-collection-errors", "--maxfail=0"]
    # a signal between starting pytest and the try block would orphan it, so hold it until inside
    held = []
    before = {s: signal.signal(s, lambda number, _: held.append(number)) for s in STOP_SIGNALS}
    with output.open("wb") as out:
        process = subprocess.Popen(command, cwd=tree, env=env, start_new_session=True,
                                   stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT)
    run = Run()
    try:
        for each, handler in before.items():
            signal.signal(each, handler)
        if held:
            _stop(held[0], None)
        with contextlib.suppress(subprocess.TimeoutExpired):
            run.code = process.wait(timeout_s)
    finally:
        with contextlib.suppress(ProcessLookupError, PermissionError):
            os.killpg(process.pid, signal.SIGKILL)  # also what the tests left running
        process.wait()
    lines = output.read_text(errors="replace").strip().splitlines()
    run.last_line = lines[-1] if lines else ""
    for line in report.read_text().splitlines():
        kind, test, *rest = json.loads(line)
        if kind == "start":
            run.running = test
        elif kind == "finished":
            run.finished = run.code is not None
        elif kind == "unloadable":
            run.unloadable.add(test)
        elif kind == "foreign":
            raise CannotCheck(f"tests import {test} from {rest[0]}, not the copy")
        elif RANK[rest[0]] >= RANK[run.results.get(test, ("passed",))[0]]:
            run.results[test] = (rest[0], rest[1])
    return run


# Everything below runs inside pytest.


def _record(*entry):
    with open(os.environ[REPORT], "a") as out:
        out.write(json.dumps(entry) + "\n")


def _first_line(report):
    crash = getattr(report.longrepr, "reprcrash", None)
    lines = str(crash.message if crash else report.longrepr or "").strip().splitlines()
    errors = [line[1:].strip() for line in lines if line.startswith("E ")]
    return (errors or (lines[:1] if crash else lines[-1:]) or [""])[0][:200]


def pytest_runtest_logstart(nodeid, location):
    _record("start", nodeid)


def pytest_runtest_makereport(item, call):
    kind = call.excinfo.type if call.excinfo else None
    if kind and (issubclass(kind, (ImportError, AttributeError, NameError))
                 or kind.__name__ == "FixtureLookupError"):
        _record("unloadable", item.nodeid)


def pytest_runtest_logreport(report):
    if report.failed:
        status = "failed"
    else:
        status = "skipped" if report.skipped or hasattr(report, "wasxfail") else "passed"
    if report.when == "call" or status != "passed":
        _record("result", report.nodeid, status, _first_line(report) if report.failed else "")


def pytest_collectreport(report):
    if report.failed:
        _record("unloadable", report.nodeid)
        _record("result", report.nodeid, "failed", _first_line(report))
    elif report.skipped:
        _record("result", report.nodeid, "skipped", "")


def pytest_sessionfinish(session, exitstatus):
    """Records that the run got here, and any module imported from outside the copy."""
    if exitstatus not in (2, 3):  # interrupted or internal error
        _record("finished", "")
    tree, original = Path(os.environ[TREE]), Path(os.environ[ORIGINAL])
    roots = [root / sub for root in (tree, original) for sub in ("", "src")]
    for name, module in list(sys.modules.items()):
        file = getattr(module, "__file__", None)
        if not file or name == "__main__" or Path(os.path.realpath(file)).is_relative_to(tree):
            continue
        path = name.replace(".", "/")
        # from the user's project by any route, or another copy of a module the project has
        namesake = name.partition(".")[0] not in sys.stdlib_module_names and any(
            (r / f"{path}.py").is_file() or (r / path / "__init__.py").is_file() for r in roots)
        if namesake or _outside_tree(file, tree, original):
            _record("foreign", name, file)


if __name__ == PLUGIN:
    # an editable install puts the original source on sys.path: there, a module the copy
    # lacks (new code, seen from the old tree) would load from the user's files
    sys.path[:] = [p for p in sys.path
                   if not _outside_tree(p, Path(os.environ[TREE]), os.environ[ORIGINAL])]
