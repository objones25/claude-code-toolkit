"""Tiny throwaway projects for the script tests, and a way to run a script in one."""

import os
import shutil
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"
# the tiny projects need no plugins, and loading them more than doubles each pytest start
QUIET = {"PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1"}
GIT = ["git", "-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false"]


def write(root, files):
    """Writes {path: text}; None deletes."""
    for name, text in files.items():
        path = root / name
        if text is None:
            path.unlink()
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text)


def make_project(root, files, changes=None):
    """A git repository with `files` committed and then `changes` left uncommitted."""
    root.mkdir(parents=True, exist_ok=True)
    write(root, files)
    for args in (["init", "-q"], ["add", "-A"], ["commit", "-q", "--allow-empty", "-m", "base"]):
        subprocess.run([*GIT, *args], cwd=root, check=True, capture_output=True, timeout=30)
    write(root, changes or {})
    return root


def script_command(name, *args, python_flags=()):
    return [sys.executable, *python_flags, str(SCRIPTS / f"{name}.py"), *map(str, args)]


def run_script(name, cwd, *args, env=None, stdin="", python_flags=(), timeout=60):
    return subprocess.run(
        script_command(name, *args, python_flags=python_flags),
        cwd=cwd, check=False, input=stdin, env={**os.environ, **QUIET, **(env or {})},
        capture_output=True, text=True, timeout=timeout,
    )


def snapshot(root):
    """Every file's bytes outside .git, to show that a run changed nothing."""
    return {
        p.relative_to(root).as_posix(): p.read_bytes()
        for p in sorted(root.rglob("*"))
        if p.is_file() and ".git" not in p.relative_to(root).parts
    }


@pytest.fixture(scope="session")
def toolbox():
    return SimpleNamespace(
        write=write, make_project=make_project, run_script=run_script, snapshot=snapshot,
        script_command=script_command, quiet=QUIET, has_git=shutil.which("git") is not None,
    )
