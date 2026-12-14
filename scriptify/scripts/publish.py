"""Create, register, save and retire scripts. Nothing becomes active or is committed unless its tests pass."""
from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
import time
from dataclasses import replace
from pathlib import Path
from xml.etree import ElementTree

import store
from store import Entry, Event, EventKind, Status, check_slug

TEMPLATES = Path(__file__).resolve().parents[1] / "assets" / "templates"
REQUIRED_TESTS = ("test_dry_run_changes_nothing", "test_second_run_changes_nothing", "test_drift_stops_before_any_action")
IGNORED = ("INDEX.md", "runs.log", "last_result.json", ".run.lock", ".registry.lock", "__pycache__/", ".pytest_cache/")
TESTS_TIMEOUT_S = 300
COMMAND_TIMEOUT_S = 60
OUTPUT_LINES_MAX = 40


class PublishError(Exception):
    """The script cannot be created, registered, saved or retired as asked."""


def _command(arguments: list[str], cwd: Path, timeout_s: int = COMMAND_TIMEOUT_S) -> subprocess.CompletedProcess[str]:
    environment = {key: value for key, value in os.environ.items() if key != "VIRTUAL_ENV"}
    environment["PYTHONDONTWRITEBYTECODE"] = "1"
    try:
        return subprocess.run(arguments, cwd=cwd, env=environment, stdin=subprocess.DEVNULL, capture_output=True,
                              text=True, timeout=timeout_s, check=False)
    except FileNotFoundError as error:
        raise PublishError(f"{arguments[0]} is not on PATH") from error
    except subprocess.TimeoutExpired as error:
        raise PublishError(f"{' '.join(arguments[:3])} timed out after {timeout_s} s") from error


def _checked(arguments: list[str], cwd: Path) -> str:
    done = _command(arguments, cwd)
    if done.returncode != 0:
        raise PublishError(f"{' '.join(arguments[:3])} failed: {(done.stderr or done.stdout).strip()}")
    return done.stdout


def _one_line(text: str) -> str:
    return " ".join(text.split())


def _existing(home: Path, slug: str) -> Entry:
    entry = store.load(home).get(slug)
    if entry is None:
        raise PublishError(f"no script named {slug!r} in the registry")
    return entry


def _run_tests(folder: Path, *, has_side_effects: bool) -> None:
    with tempfile.TemporaryDirectory() as scratch:
        report = Path(scratch) / "report.xml"
        done = _command(["uv", "run", "--isolated", "--no-project", "--with-requirements", "run.py", "--with", "pytest",
                         "python", "-m", "pytest", "-q", "-p", "no:cacheprovider", f"--junitxml={report}", "tests"],
                        folder, TESTS_TIMEOUT_S)
        output = "\n".join((done.stdout + done.stderr).strip().splitlines()[-OUTPUT_LINES_MAX:])
        if done.returncode not in (0, 5):  # 5 means pytest found no tests
            raise PublishError(f"the script's tests failed:\n{output}")
        cases = ElementTree.parse(report).iter("testcase")
        passed = {case.get("name", "").split("[")[0] for case in cases if case.find("skipped") is None}
    if not passed:
        raise PublishError(f"no test passed in {folder / 'tests'}; a script needs tests before it can be used")
    missing = [name for name in REQUIRED_TESTS if name not in passed]
    if has_side_effects and missing:
        raise PublishError(f"a script with side effects needs these tests to pass: {', '.join(missing)}")


def ensure_repo(home: Path) -> None:
    home.mkdir(parents=True, exist_ok=True)
    if not (home / ".git").exists():
        _checked(["git", "init", "-q", "-b", "main"], home)
    ignore = home / ".gitignore"
    if not ignore.exists():
        ignore.write_text("".join(f"{pattern}\n" for pattern in IGNORED), encoding="utf-8")


def _commit(home: Path, message: str, paths: list[str]) -> str:
    """Commit only these paths, leaving anything else in the repository as it was."""
    _checked(["git", "add", "--", *paths], home)
    if _checked(["git", "status", "--porcelain", "--", *paths], home):
        _checked(["git", "commit", "-q", "--only", "-m", message, "--", *paths], home)
    return _checked(["git", "rev-parse", "HEAD"], home).strip()


def new(home: Path, slug: str) -> Path:
    folder = home / check_slug(slug)
    if folder.exists():
        raise PublishError(f"{folder} already exists")
    (folder / "tests").mkdir(parents=True)
    for name, destination in (("run.py", "run.py"), ("config.yaml", "config.yaml"), ("test_run.py", "tests/test_run.py")):
        shutil.copyfile(TEMPLATES / name, folder / destination)
    return folder


def candidate(home: Path, slug: str, task: str, triggers: tuple[str, ...]) -> Entry:
    """Record a task that was done once by hand."""
    entry = Entry(check_slug(slug), _one_line(task), tuple(map(_one_line, triggers)), Status.CANDIDATE)
    with store.edit(home) as entries:
        if slug in entries:
            raise PublishError(f"{slug} is already registered as {entries[slug].status.value}, so this task was done before"
                               " and is worth a script")
        entries[slug] = entry
    return entry


def register(home: Path, slug: str, *, task: str | None, triggers: tuple[str, ...], side_effects: tuple[str, ...],
             timeout_s: int | None = None) -> Entry:
    """Test a script, make it active and commit it. Task, triggers and timeout fall back to the existing entry's."""
    folder = home / check_slug(slug)
    if not (folder / "run.py").is_file():
        raise PublishError(f"{folder / 'run.py'} does not exist; create it with: registry.py new {slug}")
    previous = store.load(home).get(slug)
    if previous is None:
        if task is None:
            raise PublishError(f"{slug} has no entry yet, so it needs --task")
        previous = Entry(slug, task, (), Status.CANDIDATE)
    entry = Entry(
        slug=slug,
        task=_one_line(task or previous.task),
        triggers=tuple(map(_one_line, triggers)) or previous.triggers,
        status=Status.ACTIVE,
        side_effects=tuple(map(_one_line, side_effects)),
        timeout_s=timeout_s or previous.timeout_s,
    )
    _checked(["uv", "lock", "-q", "--script", "run.py"], folder)
    _run_tests(folder, has_side_effects=bool(entry.side_effects))
    ensure_repo(home)
    with store.edit(home) as entries:
        entries[slug] = entry
    _commit(home, f"register {slug}: {entry.task}", [slug, "registry.json", ".gitignore"])
    store.append_event(home, slug, Event(ts=time.time(), kind=EventKind.SAVED))
    return entry


def save(home: Path, slug: str, message: str) -> str:
    """Test and commit one patch to an active script. Returns the commit hash."""
    entry = _existing(home, slug)
    if entry.status is not Status.ACTIVE:
        raise PublishError(f"{slug} is {entry.status.value}; bring it back with: registry.py register {slug}")
    folder = home / slug
    _checked(["uv", "lock", "-q", "--script", "run.py"], folder)
    listing = _checked(["git", "status", "--porcelain", "-z", "--no-renames", "--untracked-files=all", "--", slug], home)
    changed = [item[3:] for item in listing.split("\0") if item]
    if not changed:
        raise PublishError(f"nothing to save: {slug} has no changes")
    if not any(path.startswith(f"{slug}/tests/") for path in changed):
        raise PublishError("the script changed but nothing under tests/ did; add a fixture or test for the new case first")
    _run_tests(folder, has_side_effects=bool(entry.side_effects))
    commit = _commit(home, message, [slug])
    store.append_event(home, slug, Event(ts=time.time(), kind=EventKind.SAVED))
    return commit


def retire(home: Path, slug: str) -> Entry:
    _existing(home, slug)
    with store.edit(home) as entries:
        entries[slug] = replace(entries[slug], status=Status.RETIRED)
        return entries[slug]
