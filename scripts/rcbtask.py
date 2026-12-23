"""Eval tasks from ResearchCodeBench (github.com/PatrickHua/ResearchCodeBench): implement a block of
an ML paper's code from the paper.

The repository has no license, so nothing from it is committed here: setup.py fetches it at a pinned
commit into CACHE and builds the workspace. A task folder holds task.json with "source": {dataset,
commit, paper, file, snippet}, plus setup.py and check.py calling this module. The workspace is the
paper's folder with the snippet replaced by ResearchCodeBench's placeholder and the reference and test
files removed. The check puts the agent's file back next to the reference and runs the benchmark's
own unit test. Needs uv.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

CACHE = Path(os.environ.get("OBJONES_EVAL_CACHE", Path.home() / ".cache" / "objones-evals"))
REPO = "https://github.com/PatrickHua/ResearchCodeBench.git"
# From the repository's environment.yml (python 3.11, pytorch 2.1.2, numpy 1.26, timm 0.9.12).
PACKAGES = ["torch==2.1.2", "torchvision==0.16.2", "numpy==1.26.4", "scipy==1.11.4", "timm==0.9.12", "matplotlib"]
START = re.compile(r'^(\s*)#\s*<paper2code\s+name="([^"]+)">\s*$')
END = re.compile(r'^\s*#\s*</paper2code\s+name="([^"]+)">\s*$')
HIDDEN = re.compile(r"(_ref\.py$|^paper2code_test\.py$|^paper2code\.yaml$)")


class RcbTaskError(Exception):
    pass


def _run(cmd: list[str], **kwargs) -> subprocess.CompletedProcess:
    out = subprocess.run(cmd, capture_output=True, text=True, timeout=kwargs.pop("timeout", 1800), check=False,
                         **kwargs)
    if out.returncode != 0:
        raise RcbTaskError(f"{' '.join(cmd[:6])} exited {out.returncode}: {(out.stdout + out.stderr)[-1500:]}")
    return out


def _source(task: Path) -> dict:
    return json.loads((task / "task.json").read_text(encoding="utf-8"))["source"]


def repo(commit: str) -> Path:
    root = CACHE / f"rcb-{commit}"
    if (root / ".ready").exists():
        return root
    shutil.rmtree(root, ignore_errors=True)
    root.mkdir(parents=True)
    _run(["git", "init", "-q"], cwd=root)
    _run(["git", "fetch", "-q", "--depth", "1", REPO, commit], cwd=root)
    _run(["git", "checkout", "-q", "FETCH_HEAD"], cwd=root)
    (root / ".ready").write_text("")
    return root


def venv() -> Path:
    path = CACHE / "rcb-venv"
    if (path / ".ready").exists():
        return path
    shutil.rmtree(path, ignore_errors=True)
    _run(["uv", "venv", "-q", "--python", "3.11", str(path)])
    _run(["uv", "pip", "install", "-q", "--python", str(path / "bin" / "python"), *PACKAGES])
    (path / ".ready").write_text("")
    return path


def mask(text: str, snippet: str) -> str:
    """ResearchCodeBench's masking: the snippet becomes a TODO placeholder, and every marker is removed."""
    lines = text.splitlines(keepends=True)
    found = [(i, m.group(1)) for i, line in enumerate(lines) if (m := START.match(line)) and m.group(2) == snippet]
    if not found:
        raise RcbTaskError(f"snippet {snippet!r} not found")
    start, indent = found[0]
    end = next(i for i in range(start + 1, len(lines)) if (m := END.match(lines[i])) and m.group(1) == snippet)
    body = [line for line in lines[start + 1:end] if line.strip() and not START.match(line) and not END.match(line)]
    placeholder = [f'{indent}# TODO: Implement block "{snippet}"\n', f"{indent}# Approximately {len(body)} line(s) of code.\n"]
    out = lines[:start] + placeholder + lines[end + 1:]
    return "".join(line for line in out if not START.match(line) and not END.match(line))


def setup(task: Path, dest: Path) -> None:
    src = _source(task)
    paper = repo(src["commit"]) / "pset" / src["paper"]
    shutil.copytree(paper, dest, ignore=lambda _dir, names: [n for n in names if HIDDEN.search(n) or n == "__pycache__"])
    target = dest / src["file"]
    target.write_text(mask(target.read_text(encoding="utf-8"), src["snippet"]), encoding="utf-8")
    (dest / ".venv").symlink_to(venv())


def check(task: Path, run: Path) -> dict:
    src = _source(task)
    answer = run / src["file"]
    if not answer.is_file():
        return {"score": 0.0, "pass": False, "metrics": {}, "notes": [f"{src['file']} is missing"]}
    code = answer.read_text(encoding="utf-8")
    if re.search(r"\b\w+_ref\b", code):
        return {"score": 0.0, "pass": False, "metrics": {}, "notes": ["the answer refers to a reference module"]}
    paper = repo(src["commit"]) / "pset" / src["paper"]
    with tempfile.TemporaryDirectory() as tmp:
        tree = Path(tmp) / "paper"
        shutil.copytree(paper, tree)
        (tree / src["file"]).write_text(code, encoding="utf-8")
        out = subprocess.run([str(venv() / "bin" / "python"), "paper2code_test.py"], cwd=tree, capture_output=True,
                             text=True, timeout=900, check=False, env={**os.environ, "PYTHONPATH": str(tree)})
    ok = out.returncode == 0
    return {"score": 1.0 if ok else 0.0, "pass": ok, "metrics": {"exit_code": out.returncode},
            "notes": [] if ok else [(out.stdout + out.stderr)[-500:]]}


def reference(task: Path, run: Path) -> None:
    """Write the benchmark's own code (markers removed) into a run, for check_eval.py."""
    src = _source(task)
    original = (repo(src["commit"]) / "pset" / src["paper"] / src["file"]).read_text(encoding="utf-8")
    (run / src["file"]).write_text("".join(line for line in original.splitlines(keepends=True)
                                           if not START.match(line) and not END.match(line)), encoding="utf-8")


if __name__ == "__main__":  # python rcbtask.py TASK RUN: check one run by hand
    print(json.dumps(check(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve())))
