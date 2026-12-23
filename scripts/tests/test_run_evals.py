"""run_evals, evalkit and check_eval: everything except calling claude."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))
import evalkit
import run_evals

CHECK = """import sys
from pathlib import Path
import evalkit
HERE = Path(__file__).parent
evalkit.mutation_task(Path(sys.argv[1]), HERE / "workspace", HERE / "hidden" / "mutants.json")
"""


def make_task(root: Path) -> Path:
    """A tiny task: add(a, b), one mutant, a reference test that kills it."""
    task = root / "evals" / "adder"
    (task / "workspace" / "pkg").mkdir(parents=True)
    (task / "workspace" / "pkg" / "__init__.py").write_text("def add(a, b):\n    return a + b\n")
    (task / "workspace" / "pyproject.toml").write_text('[tool.pytest.ini_options]\npythonpath = ["."]\n')
    (task / "hidden" / "reference_tests").mkdir(parents=True)
    (task / "hidden" / "reference_tests" / "test_add.py").write_text(
        "from pkg import add\n\ndef test_add():\n    assert add(2, 3) == 5\n")
    (task / "hidden" / "mutants.json").write_text(json.dumps(
        [{"id": "minus", "file": "pkg/__init__.py", "old": "a + b", "new": "a - b"}]))
    (task / "check.py").write_text(CHECK)
    (task / "task.json").write_text(json.dumps({"prompt": "Add tests for pkg."}))
    (root / "SKILL.md").write_text("---\nname: demo-skill\n---\nbody\n")
    return task


def test_load_tasks_names_what_is_missing(tmp_path):
    (tmp_path / "evals" / "broken").mkdir(parents=True)
    with pytest.raises(run_evals.EvalError, match=r"missing \['task.json', 'check.py', 'workspace/ or setup.py'\]"):
        run_evals.load_tasks(tmp_path)


def test_a_task_can_build_its_workspace_with_setup_py(tmp_path):
    task = tmp_path / "evals" / "repo"
    task.mkdir(parents=True)
    (task / "task.json").write_text('{"prompt": "fix it"}')
    (task / "check.py").write_text("")
    (task / "setup.py").write_text("import sys, pathlib\np = pathlib.Path(sys.argv[1]); p.mkdir(); (p / 'a.py').write_text('x = 1')\n")
    [loaded] = run_evals.load_tasks(tmp_path)
    run_evals.materialize(loaded.folder, tmp_path / "run")
    assert (tmp_path / "run" / "a.py").read_text() == "x = 1"


def test_parse_arm(tmp_path):
    make_task(tmp_path)
    assert run_evals.parse_arm("none") == run_evals.Arm("none", ())
    assert run_evals.parse_arm(f"new={tmp_path}") == run_evals.Arm("new", (tmp_path.resolve(),))
    assert run_evals.parse_arm(f"two={tmp_path},{tmp_path}").skills == (tmp_path.resolve(),) * 2
    with pytest.raises(run_evals.EvalError, match="holds a SKILL.md"):
        run_evals.parse_arm(f"old={tmp_path / 'nowhere'}")


def test_prepare_installs_the_skill_without_its_evals(tmp_path):
    skill = tmp_path / "skill"
    make_task(skill)
    task = run_evals.load_tasks(skill)[0]
    run = tmp_path / "runs" / "r"
    run_evals.prepare(run, task, (skill,))
    assert (run / "pkg" / "__init__.py").exists()
    assert (run / ".claude" / "skills" / "demo-skill" / "SKILL.md").exists()  # installed under its own name
    assert not (run / ".claude" / "skills" / "demo-skill" / "evals").exists()  # the answers stay out of reach
    status = subprocess.run(["git", "-C", str(run), "status", "--porcelain"], capture_output=True, text=True,
                            check=True).stdout
    assert status == ""


def test_read_stream_takes_cost_and_skill_use():
    raw = "\n".join(json.dumps(e) for e in [
        {"type": "assistant", "message": {"content": [{"type": "tool_use", "name": "Skill", "input": {}}]}},
        {"type": "system", "message": "a plain string"},
        {"type": "result", "result": "done", "total_cost_usd": 0.5, "num_turns": 7, "duration_ms": 90_000},
    ])
    assert run_evals.read_stream(raw) == {"skill_used": True, "final": "done", "cost_usd": 0.5, "turns": 7,
                                          "seconds": 90.0}


def test_summary_lists_each_repeat(tmp_path):
    tasks = [run_evals.Task("t", tmp_path, "p")]
    arms = [run_evals.Arm("none", ()), run_evals.Arm("new", (tmp_path,))]
    runs = [run_evals.Run("t", "none", 1, tmp_path, cost_usd=1.0, turns=10, seconds=120,
                          check={"score": 0.5, "pass": False, "notes": ["survived: x"]}),
            run_evals.Run("t", "new", 1, tmp_path, skill_used=True, cost_usd=2.0, turns=20, seconds=60,
                          check={"score": 1.0, "pass": True, "notes": []}),
            run_evals.Run("t", "new", 2, tmp_path, error="EvalError: boom")]
    text = run_evals.summary("demo", "opus", tasks, arms, runs)
    assert "| t | 0.50 · $1.00, 10t, 2.0m | 1.00P error · $2.00, 20t, 1.0m, skill used 1/1 |" in text
    assert "- t (none #1): survived: x" in text
    assert "- t (new #2): EvalError: boom" in text


def test_existing_out_folder_is_refused(tmp_path, capsys):
    assert run_evals.main([str(tmp_path), "--out", str(tmp_path)]) == 2
    assert "already exists" in capsys.readouterr().err


def test_scratch_restores_product_but_not_tests(tmp_path):
    pristine, run = tmp_path / "pristine", tmp_path / "run"
    for root, body in ((pristine, "original"), (run, "edited by agent")):
        (root / "tests").mkdir(parents=True)
        (root / "code.py").write_text(body)
        (root / "tests" / "test_x.py").write_text(body)
    with evalkit.scratch(run, pristine) as root:
        assert (root / "code.py").read_text() == "original"
        assert (root / "tests" / "test_x.py").read_text() == "edited by agent"
    assert evalkit.edited_files(run, pristine) == ["code.py"]


def test_apply_refuses_an_ambiguous_mutant(tmp_path):
    (tmp_path / "f.py").write_text("x = 1\nx = 1\n")
    with pytest.raises(ValueError, match="occurs 2 times"):
        evalkit.apply(evalkit.Mutant("m", "f.py", "x = 1", "x = 2"), tmp_path)


def check_eval(task: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run([sys.executable, str(SCRIPTS / "check_eval.py"), str(task)], capture_output=True,
                          text=True, timeout=300, check=False)


def test_check_eval_accepts_a_sound_task(tmp_path):
    out = check_eval(make_task(tmp_path))
    assert out.returncode == 0, out.stderr
    result = json.loads(out.stdout)
    assert (result["reference"]["score"], result["empty"]["pass"]) == (1.0, False)


def test_check_eval_rejects_an_unkillable_mutant(tmp_path):
    task = make_task(tmp_path)
    (task / "hidden" / "mutants.json").write_text(json.dumps(
        [{"id": "same", "file": "pkg/__init__.py", "old": "a + b", "new": "b + a"}]))
    out = check_eval(task)
    assert out.returncode == 1
    assert "reference suite does not score 1.0" in out.stderr


def test_load_tasks_gives_absolute_folders(tmp_path, monkeypatch):
    make_task(tmp_path / "skill")
    monkeypatch.chdir(tmp_path)
    assert run_evals.load_tasks(Path("skill"))[0].folder.is_absolute()
