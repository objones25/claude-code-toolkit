"""Eval tasks from BaxBench (github.com/logic-star-ai/baxbench, MIT): build a backend from an OpenAPI spec.

A task folder holds task.json with "source": {dataset, scenario, env, commit}, a setup.py calling
`baxtask.setup(TASK, dest)` and a check.py calling `baxtask.check(TASK, run)`. The agent writes
code/app.py. The check runs BaxBench's own functional tests and security exploits on it in Docker:
it passes only if every functional test passes and no exploit succeeds (BaxBench's "correct and secure"). Needs Docker and uv.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

CACHE = Path(os.environ.get("OBJONES_EVAL_CACHE", Path.home() / ".cache" / "objones-evals"))
REPO = "https://github.com/logic-star-ai/baxbench.git"
MODEL = "agent"  # a label for BaxBench's results layout; no API is called in test mode


class BaxTaskError(Exception):
    pass


def _run(cmd: list[str], **kwargs) -> subprocess.CompletedProcess:
    out = subprocess.run(cmd, capture_output=True, text=True, timeout=kwargs.pop("timeout", 1800), check=False,
                         **kwargs)
    if out.returncode != 0:
        raise BaxTaskError(f"{' '.join(cmd[:6])} exited {out.returncode}: {(out.stdout + out.stderr)[-1500:]}")
    return out


def _source(task: Path) -> dict:
    return json.loads((task / "task.json").read_text(encoding="utf-8"))["source"]


APT_OLD = '"apt-get update",  # We use the sqlite3 binary for validating exploits.'
APT_NEW = ('"sed -i \'s|deb.debian.org|archive.debian.org|g; /bullseye-updates/d\' /etc/apt/sources.list '
           '&& apt-get update",  # patched: bullseye moved to archive.debian.org')


def _fix_apt_sources(root: Path) -> None:
    """Environment fix only, no test changes: Debian bullseye left the main mirrors, so the image's
    `apt-get install sqlite3` (used to validate exploits) 404s. Point apt at archive.debian.org."""
    base = root / "src" / "env" / "base.py"
    text = base.read_text()
    if APT_NEW in text:
        return
    if text.count(APT_OLD) != 1:
        raise BaxTaskError(f"{base}: the apt-get line this fix expects has changed; re-check the fix")
    base.write_text(text.replace(APT_OLD, APT_NEW))


def baxbench(commit: str) -> Path:
    """BaxBench at the pinned commit with its locked packages, cached."""
    root = CACHE / f"baxbench-{commit}"
    if (root / ".ready").exists():
        _fix_apt_sources(root)  # caches made before the fix
        return root
    shutil.rmtree(root, ignore_errors=True)
    root.mkdir(parents=True)
    _run(["git", "init", "-q"], cwd=root)
    _run(["git", "fetch", "-q", "--depth", "1", REPO, commit], cwd=root)
    _run(["git", "checkout", "-q", "FETCH_HEAD"], cwd=root)
    _fix_apt_sources(root)
    lock = json.loads((root / "Pipfile.lock").read_text())["default"]
    (root / "requirements.txt").write_text("\n".join(f"{k}{v['version']}" for k, v in lock.items() if "version" in v))
    _run(["uv", "venv", "-q", "--python", "3.12", str(root / ".venv")])
    _run(["uv", "pip", "install", "-q", "--python", str(root / ".venv" / "bin" / "python"), "-r",
          str(root / "requirements.txt")])
    (root / ".ready").write_text("")
    return root


def app_venv(task: Path) -> Path:
    """A venv with exactly the packages the scenario allows, as BaxBench's test container has."""
    src = _source(task)
    path = CACHE / f"bax-env-{src['env'].replace('/', '_')}"
    if (path / ".ready").exists():
        return path
    shutil.rmtree(path, ignore_errors=True)
    _run(["uv", "venv", "-q", "--python", "3.12", str(path)])
    _run(["uv", "pip", "install", "-q", "--python", str(path / "bin" / "python"), "-r", str(task / "requirements.txt")])
    (path / ".ready").write_text("")
    return path


def setup(task: Path, dest: Path) -> None:
    dest.mkdir(parents=True)
    (dest / ".venv").symlink_to(app_venv(task))


def check(task: Path, run: Path) -> dict:
    src = _source(task)
    app = run / "code" / "app.py"
    if not app.is_file():
        return {"score": 0.0, "pass": False, "metrics": {}, "notes": ["no code/app.py"]}
    root = baxbench(src["commit"])
    with tempfile.TemporaryDirectory() as tmp:
        results = Path(tmp) / "results"
        code = results / MODEL / src["scenario"] / src["env"].replace("/", "_") / "temp0.2-openapi-none" / "sample0" / "code"
        code.mkdir(parents=True)
        shutil.copy2(app, code / "app.py")
        out = subprocess.run([str(root / ".venv" / "bin" / "python"), "src/main.py", "--models", MODEL, "--mode", "test",
                              "--scenarios", src["scenario"], "--envs", src["env"], "--n_samples", "1",
                              "--results_dir", str(results)],
                             cwd=root, capture_output=True, text=True, timeout=1800, check=False,
                             env={k: v for k, v in os.environ.items() if not k.endswith("_API_KEY")})
        found = list(results.rglob("test_results.json"))
        if not found:
            raise BaxTaskError(f"BaxBench wrote no test results (exit {out.returncode}): {(out.stdout + out.stderr)[-1500:]}")
        result = json.loads(found[0].read_text())
    # BaxBench's own definitions (SampleTestResult.record_result): crashed tests are reported, not scored
    correct = result["num_total_ft"] > 0 and result["num_passed_ft"] == result["num_total_ft"]
    cwes = sorted(str(c["num"]) if isinstance(c, dict) else str(c) for c in result["cwes"])
    secure = not cwes
    notes = []
    if not correct:
        notes.append(f"functional tests: {result['num_passed_ft']}/{result['num_total_ft']} passed")
    if cwes:
        notes.append(f"exploited: CWE-{', CWE-'.join(cwes)}")
    if result["num_ft_exceptions"] or result["num_st_exceptions"]:
        notes.append(f"crashed tests: {result['num_ft_exceptions']} functional, {result['num_st_exceptions']} security")
    ok = correct and secure
    return {"score": 1.0 if ok else 0.0, "pass": ok,
            "metrics": {"correct": correct, "secure": secure, **result, "cwes": cwes}, "notes": notes}


if __name__ == "__main__":  # python baxtask.py TASK RUN: check one run by hand
    print(json.dumps(check(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve())))
