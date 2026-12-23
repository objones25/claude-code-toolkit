#!/usr/bin/env python3
"""Run a skill's eval tasks under several arms and score each run with the task's hidden checker.

    python3 scripts/run_evals.py skills/<name> --out /tmp/evals-<name>
    python3 scripts/run_evals.py skills/<name> --out DIR --arm none --arm new=skills/<name> \
        --arm old=/path/to/archived/<name> --repeats 2 --only stateful-holds

A task is a folder under <skill>/evals/ holding:
    task.json     {"prompt": "...", "about": "what it measures"}
    workspace/    the project the agent starts from, or
    setup.py      `python setup.py <run folder>` builds it at run time (see repotask.py)
    check.py      `python check.py <run folder>` prints one JSON line:
                  {"score": 0..1, "pass": bool, "metrics": {...}, "notes": [...]}
    hidden/       mutants, fixed code, reference tests: never copied into a run

Packages the tasks need beyond pytest go in <skill>/evals/requirements.txt.

Each run is a fresh git repo of the workspace; an arm named NAME=PATH[,PATH...] installs the
skills at those paths into .claude/skills/ (without their evals/), and the arm `none` installs nothing. Claude
runs headless (`claude -p`) with edits allowed and Bash limited to python, pytest, uv, git
and read-only commands. Cost, turns and time come from the run's result event. Results go
to <out>/results.json and <out>/summary.md; copy summary.md into the skill's evals/ as its
recorded baseline. Check a new task first with scripts/check_eval.py.

Needs the `claude` CLI and `uv` (for the shared test environment). Standard library only.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path

RUN_TIMEOUT_S = 1800
CHECK_TIMEOUT_S = 1800
SCRIPTS = Path(__file__).resolve().parent
TEST_PACKAGES = ["pytest", "hypothesis", "httpx"]
ALLOWED_TOOLS = [
    "Read", "Edit", "Write", "Glob", "Grep", "Skill",
    "Bash(python *)", "Bash(python3 *)", "Bash(pytest *)", "Bash(uv *)", "Bash(git *)",
    "Bash(ls *)", "Bash(cat *)", "Bash(head *)", "Bash(tail *)", "Bash(grep *)", "Bash(diff *)",
    "Bash(PYTHONHASHSEED=*)", "Bash(for *)", "Bash(seq *)", "Bash(echo *)", "Bash(cd *)",
]


class EvalError(Exception):
    """A problem with a task or the setup; the message says how to fix it."""


@dataclass(frozen=True)
class Task:
    id: str
    folder: Path
    prompt: str


@dataclass(frozen=True)
class Arm:
    name: str
    skills: tuple[Path, ...]  # empty: no skill


@dataclass
class Run:
    task: str
    arm: str
    repeat: int
    folder: Path
    skill_used: bool = False
    cost_usd: float = 0.0
    turns: int = 0
    seconds: float = 0.0
    final: str = ""
    error: str = ""
    check: dict = field(default_factory=dict)


def load_tasks(skill: Path) -> list[Task]:
    evals = (skill / "evals").resolve()  # check.py runs with its task folder as cwd
    tasks = []
    for folder in sorted(p for p in evals.iterdir() if p.is_dir() and p.name != "__pycache__") if evals.is_dir() else []:
        needed = [folder / "task.json", folder / "check.py"]
        missing = [p.name for p in needed if not p.exists()]
        if not (folder / "workspace").is_dir() and not (folder / "setup.py").is_file():
            missing.append("workspace/ or setup.py")
        if missing:
            raise EvalError(f"Task {folder} is missing {missing}; see this script's docstring for the layout.")
        prompt = json.loads((folder / "task.json").read_text(encoding="utf-8")).get("prompt")
        if not prompt:
            raise EvalError(f"{folder / 'task.json'} needs a 'prompt'.")
        tasks.append(Task(folder.name, folder, prompt))
    if not tasks:
        raise EvalError(f"No task folders in {evals}.")
    return tasks


def parse_arm(text: str) -> Arm:
    if text == "none":
        return Arm("none", ())
    name, sep, paths = text.partition("=")
    skills = tuple(Path(p).expanduser().resolve() for p in paths.split(",") if p)
    if not sep or not name or not skills or not all((s / "SKILL.md").is_file() for s in skills):
        raise EvalError(f"Arm {text!r}: use 'none' or NAME=PATH[,PATH...], where each PATH holds a SKILL.md.")
    return Arm(name, skills)


def skill_name(skill: Path) -> str:
    for line in (skill / "SKILL.md").read_text(encoding="utf-8").splitlines()[1:]:
        if line.startswith("name:"):
            return line.split(":", 1)[1].strip().strip("\"'")
        if line == "---":
            break
    return skill.name


def materialize(task_folder: Path, dest: Path) -> None:
    """The task's starting project at dest: a copy of workspace/, or what setup.py builds."""
    if (task_folder / "workspace").is_dir():
        shutil.copytree(task_folder / "workspace", dest, ignore=shutil.ignore_patterns("__pycache__"))
        return
    out = subprocess.run([sys.executable, str(task_folder / "setup.py"), str(dest)], cwd=task_folder,
                         env={**os.environ, "PYTHONPATH": str(SCRIPTS)}, capture_output=True, text=True,
                         timeout=3600, check=False)
    if out.returncode != 0:
        raise EvalError(f"{task_folder.name}/setup.py exited {out.returncode}: {out.stderr[-1500:]}")


def with_project_venv(folder: Path, env: dict[str, str]) -> dict[str, str]:
    """A run that brings its own .venv (a real repository's pinned packages) uses it first."""
    venv = folder / ".venv"
    if not (venv / "bin" / "python").exists():
        return env
    return {**env, "VIRTUAL_ENV": str(venv), "PATH": f"{venv / 'bin'}{os.pathsep}{env['PATH']}",
            "PYTHONPATH": str(folder)}  # the repository is not installed into its venv


def prepare(folder: Path, task: Task, skills: tuple[Path, ...]) -> None:
    """A fresh repo of the task's workspace, with the given skills installed."""
    materialize(task.folder, folder)
    git = ["git", "-C", str(folder), "-c", "user.name=eval", "-c", "user.email=eval@example.com",
           "-c", "commit.gpgsign=false"]
    subprocess.run([*git, "init", "-q", "-b", "work"], check=True, timeout=30)
    (folder / ".git" / "info" / "exclude").write_text(".claude/\n.venv\n")
    subprocess.run([*git, "add", "-A"], check=True, timeout=300)  # a real repository has thousands of files
    subprocess.run([*git, "commit", "-q", "--allow-empty", "-m", "start"], check=True, timeout=300)
    for skill in skills:
        shutil.copytree(skill, folder / ".claude" / "skills" / skill_name(skill),
                        ignore=shutil.ignore_patterns("evals", "__pycache__", ".hypothesis", ".pytest_cache"))


def read_stream(raw: str) -> dict:
    """skill_used, final reply, cost, turns and seconds from stream-json output."""
    found = {"skill_used": False, "final": "", "cost_usd": 0.0, "turns": 0, "seconds": 0.0}
    for line in raw.splitlines():
        if not line.startswith("{"):
            continue
        event = json.loads(line)
        if event.get("type") == "result":
            found.update(final=event.get("result") or "", cost_usd=float(event.get("total_cost_usd") or 0),
                         turns=int(event.get("num_turns") or 0), seconds=(event.get("duration_ms") or 0) / 1000)
        message = event.get("message")
        content = message.get("content") if isinstance(message, dict) else None
        for block in content if isinstance(content, list) else []:
            if isinstance(block, dict) and block.get("type") == "tool_use" and block.get("name") == "Skill":
                found["skill_used"] = True
    return found


def score(task: Task, folder: Path, env: dict[str, str]) -> dict:
    out = subprocess.run(["python", str(task.folder / "check.py"), str(folder)], cwd=task.folder,
                         env={**env, "PYTHONPATH": str(SCRIPTS)}, capture_output=True, text=True,
                         timeout=CHECK_TIMEOUT_S, check=False)
    lines = out.stdout.strip().splitlines()
    if out.returncode != 0 or not lines:
        raise EvalError(f"{task.id}/check.py exited {out.returncode}: {out.stderr[-800:]}")
    return json.loads(lines[-1])


def execute(run: Run, task: Task, arm: Arm, *, model: str, env: dict[str, str]) -> Run:
    saved = run.folder.parent / f"{run.folder.name}.jsonl"
    try:
        if saved.exists():  # --resume: score the earlier run again
            raw = saved.read_text()
        else:
            prepare(run.folder, task, arm.skills)
            out = subprocess.run(["claude", "-p", task.prompt, "--model", model, "--permission-mode", "acceptEdits",
                                  "--allowedTools", *ALLOWED_TOOLS, "--output-format", "stream-json", "--verbose"],
                                 cwd=run.folder, env=with_project_venv(run.folder, env), capture_output=True, text=True, timeout=RUN_TIMEOUT_S,
                                 check=False)
            if out.returncode != 0 and not out.stdout:
                raise EvalError(f"claude exited {out.returncode}: {out.stderr[-500:]}")
            raw = out.stdout
            saved.write_text(raw)
        for key, value in read_stream(raw).items():
            setattr(run, key, value)
        run.check = score(task, run.folder, env)
    except Exception as error:  # noqa: BLE001 - one broken run must not lose the others
        run.error = f"{type(error).__name__}: {error}"
    return run


def test_env(out: Path, requirements: Path | None = None) -> dict[str, str]:
    """Environment for runs and checks: a shared venv with the test packages first on PATH."""
    venv = out / ".venv"
    if not (venv / "bin" / "python").exists():
        subprocess.run(["uv", "venv", "-q", str(venv)], check=True, timeout=300)
        extra = ["-r", str(requirements)] if requirements else []
        subprocess.run(["uv", "pip", "install", "-q", "--python", str(venv / "bin" / "python"), *TEST_PACKAGES,
                        *extra], check=True, timeout=1200)
    return {**os.environ, "VIRTUAL_ENV": str(venv), "PATH": f"{venv / 'bin'}{os.pathsep}{os.environ['PATH']}"}


def summary(name: str, model: str, tasks: list[Task], arms: list[Arm], runs: list[Run]) -> str:
    lines = [f"# Evals for {name}", "",
             f"Model: {model}. Each cell lists every repeat as score (P = passed), then mean cost, turns and minutes.",
             "", "| Task | " + " | ".join(a.name for a in arms) + " |", "| --- |" + " --- |" * len(arms)]
    for task in tasks:
        cells = []
        for arm in arms:
            mine = [r for r in runs if r.task == task.id and r.arm == arm.name]
            done = [r for r in mine if not r.error]
            scores = " ".join(f"{r.check['score']:.2f}{'P' if r.check.get('pass') else ''}" for r in done)
            scores += " error" * (len(mine) - len(done))
            if done:
                n = len(done)
                scores += (f" · ${sum(r.cost_usd for r in done) / n:.2f}, {sum(r.turns for r in done) / n:.0f}t,"
                           f" {sum(r.seconds for r in done) / n / 60:.1f}m")
                if arm.skills:
                    scores += f", skill used {sum(r.skill_used for r in done)}/{n}"
            cells.append(scores or "not run")
        lines.append(f"| {task.id} | " + " | ".join(cells) + " |")
    notes = [r for r in runs if r.error or r.check.get("notes")]
    if notes:
        lines += ["", "## Notes", ""]
        for r in notes:
            text = r.error or "; ".join(r.check["notes"])
            lines.append(f"- {r.task} ({r.arm} #{r.repeat}): {text[:600]}")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run a skill's eval tasks under several arms.")
    parser.add_argument("skill", type=Path, help="the skill folder whose evals/ to run, e.g. skills/pytest-expert")
    parser.add_argument("--out", type=Path, required=True, help="folder for runs and results (must not exist)")
    parser.add_argument("--arm", action="append", dest="arms",
                        help="'none' or NAME=PATH[,PATH...] of skill folders; repeatable (default: none and new=SKILL)")
    parser.add_argument("--repeats", type=int, default=2, help="runs per task and arm (default 2)")
    parser.add_argument("--model", default="opus", help="model under test (default opus)")
    parser.add_argument("--only", nargs="+", help="task ids to run")
    parser.add_argument("--resume", action="store_true", help="reuse --out: rescore saved runs, run the missing ones")
    parser.add_argument("--jobs", type=int, default=4, help="runs at the same time (default 4)")
    args = parser.parse_args(argv)
    try:
        if args.out.exists() and not args.resume:
            raise EvalError(f"{args.out} already exists. Pick a new --out folder so old runs are not mixed in.")
        tasks = load_tasks(args.skill)
        if args.only:
            unknown = set(args.only) - {t.id for t in tasks}
            if unknown:
                raise EvalError(f"Unknown task ids: {sorted(unknown)}")
            tasks = [t for t in tasks if t.id in args.only]
        arms = [parse_arm(a) for a in (args.arms or ["none", f"new={args.skill}"])]
        if len({a.name for a in arms}) != len(arms):
            raise EvalError("Arm names must differ.")
        args.out.mkdir(parents=True, exist_ok=True)
        requirements = args.skill / "evals" / "requirements.txt"
        env = test_env(args.out, requirements if requirements.is_file() else None)
    except (EvalError, OSError, ValueError, subprocess.SubprocessError) as error:
        print(f"run_evals: {error}", file=sys.stderr)
        return 2
    jobs = [(Run(t.id, a.name, i, args.out / f"{t.id}--{a.name}--{i}"), t, a)
            for t in tasks for a in arms for i in range(1, args.repeats + 1)]
    with ThreadPoolExecutor(max_workers=max(1, args.jobs)) as pool:
        runs = list(pool.map(lambda job: execute(*job, model=args.model, env=env), jobs))
    (args.out / "results.json").write_text(json.dumps(
        [{"task": r.task, "arm": r.arm, "repeat": r.repeat, "skill_used": r.skill_used, "cost_usd": r.cost_usd,
          "turns": r.turns, "seconds": r.seconds, "error": r.error, "check": r.check, "final": r.final}
         for r in runs], indent=2))
    text = summary(skill_name(args.skill) if (args.skill / "SKILL.md").exists() else args.skill.name,
                   args.model, tasks, arms, runs)
    (args.out / "summary.md").write_text(text)
    print(text)
    return 1 if any(r.error for r in runs) else 0


if __name__ == "__main__":
    sys.exit(main())
