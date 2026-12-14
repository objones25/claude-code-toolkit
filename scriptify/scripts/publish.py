"""Create, register, save and retire scripts. Nothing becomes active or is committed unless its tests pass."""
from __future__ import annotations

import os
import re
import shlex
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
NEVER_COMMITTED = ("/INDEX.md", "/.registry.lock", "/*/runs.log", "/*/last_result.json", "/*/.run.lock", "/*/.input.json",
                   "__pycache__/", ".pytest_cache/")
SCRIPT_FILES = ("run.py.lock", "config.yaml")  # beside these, only Python files and tests/ belong in a script's folder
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
    try:
        text.encode()
    except UnicodeEncodeError as error:
        raise PublishError(f"{text!r} is not valid UTF-8 text") from error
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


def _input_names(slug: str, inputs: tuple[str, ...] | None, previous: Entry) -> tuple[str, ...]:
    if inputs is None:
        if previous.status is Status.CANDIDATE:
            raise PublishError(f"{slug} needs --input-name for each key its input can hold, or --no-inputs")
        return previous.inputs
    for name in inputs:
        if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_-]{0,39}", name) or name == "answers":
            raise PublishError(f"{name!r} is not a usable input name: use letters, digits, _ and -, at most 40, and not"
                               " 'answers', which every script accepts")
    return inputs


def ensure_repo(home: Path) -> None:
    home.mkdir(parents=True, exist_ok=True)
    if not (home / ".git").exists():
        _checked(["git", "init", "-q", "-b", "main"], home)
    # Kept in git's own exclude file, because a .gitignore may already exist and belong to the user.
    exclude = home / ".git" / "info" / "exclude"
    exclude.parent.mkdir(exist_ok=True)
    present = exclude.read_text(encoding="utf-8") if exclude.exists() else ""
    missing = [pattern for pattern in NEVER_COMMITTED if pattern not in present.splitlines()]
    if missing:
        exclude.write_text("\n".join(filter(None, [present.rstrip("\n"), *missing])) + "\n", encoding="utf-8")


def _commit(home: Path, message: str, paths: list[str]) -> str:
    """Commit only these paths, leaving anything else in the repository as it was."""
    _checked(["git", "add", "--", *paths], home)
    try:
        if _checked(["git", "status", "--porcelain", "--", *paths], home):
            _checked(["git", "commit", "-q", "--only", "-m", message, "--", *paths], home)
    except PublishError:
        _checked(["git", "reset", "-q", "--", *paths], home)
        raise
    return _checked(["git", "rev-parse", "HEAD"], home).strip()


def _changed_files(home: Path, slug: str) -> list[str]:
    """Changed paths inside the script's folder. Refuses files that are not part of a script."""
    listing = _checked(["git", "status", "--porcelain", "-z", "--no-renames", "--untracked-files=all", "--", slug], home)
    changed = [item[3:].removeprefix(f"{slug}/") for item in listing.split("\0") if item]
    stray = [path for path in changed if (home / slug / path).exists()
             and not (path.startswith("tests/") or path.endswith(".py") or path in SCRIPT_FILES)]
    if stray:
        raise PublishError(f"these files in {home / slug} would be committed but are not part of the script: "
                           f"{', '.join(stray)}; move them elsewhere, or under tests/fixtures/ if they are made-up samples")
    return changed


def _set_entry(home: Path, entry: Entry, message: str, *paths: str) -> None:
    """Change one registry entry and commit it. If the commit fails, the entry goes back to what it was."""
    with store.edit(home) as entries:
        previous = entries.get(entry.slug)
        entries[entry.slug] = entry
    try:
        _commit(home, message, [*paths, "registry.json"])
    except PublishError:
        with store.edit(home) as entries:
            if previous is None:
                del entries[entry.slug]
            else:
                entries[entry.slug] = previous
        raise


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
    previous = store.load(home).get(slug)
    if previous is not None:
        raise PublishError(f"{slug} is already registered as {previous.status.value}, so this task was done before"
                           " and is worth a script")
    ensure_repo(home)
    _set_entry(home, entry, f"record candidate {slug}")
    return entry


def register(home: Path, slug: str, *, task: str | None, triggers: tuple[str, ...], side_effects: tuple[str, ...],
             inputs: tuple[str, ...] | None = None, timeout_s: int | None = None) -> Entry:
    """Test a script, make it active and commit it. Everything but the side effects falls back to the old entry."""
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
        inputs=_input_names(slug, inputs, previous),
    )
    _checked(["uv", "lock", "-q", "--script", "run.py"], folder)
    _run_tests(folder, has_side_effects=bool(entry.side_effects))
    ensure_repo(home)
    _changed_files(home, slug)
    _set_entry(home, entry, f"register {slug}: {entry.task}", slug)
    store.append_event(home, slug, Event(ts=time.time(), kind=EventKind.SAVED))
    return entry


def _register_command(entry: Entry) -> str:
    effects = " ".join(f"--side-effect {shlex.quote(effect)}" for effect in entry.side_effects) or "--no-side-effects"
    return f"registry.py register {entry.slug} {effects}"


def save(home: Path, slug: str, message: str) -> str:
    """Test and commit one patch to an active script. Returns the commit hash."""
    entry = _existing(home, slug)
    if entry.status is not Status.ACTIVE:
        raise PublishError(f"{slug} is {entry.status.value}; bring it back with: {_register_command(entry)}")
    folder = home / slug
    _checked(["uv", "lock", "-q", "--script", "run.py"], folder)
    ensure_repo(home)
    changed = _changed_files(home, slug)
    if not changed:
        raise PublishError(f"nothing to save: {slug} has no changes")
    if not any(path.startswith("tests/") for path in changed):
        raise PublishError("the script changed but nothing under tests/ did; add a fixture or test for the new case first")
    _run_tests(folder, has_side_effects=bool(entry.side_effects))
    commit = _commit(home, message, [slug])
    store.append_event(home, slug, Event(ts=time.time(), kind=EventKind.SAVED))
    return commit


def retire(home: Path, slug: str) -> Entry:
    entry = replace(_existing(home, slug), status=Status.RETIRED)
    ensure_repo(home)
    _set_entry(home, entry, f"retire {slug}")
    return entry
