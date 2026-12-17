"""The template is copied into every new script, so it must work as shipped."""
from __future__ import annotations

import publish
import pytest
from contract import ExitCode
from runner import run

HEADER = "# guest list"


@pytest.fixture
def script(home):
    publish.new(home, "guests")
    publish.register(home, "guests", task="add guests to a list", triggers=(), inputs=("target", "lines"),
                     side_effects=("writes to a shared list",))
    return "guests"


@pytest.fixture
def target(tmp_path):
    path = tmp_path / "guests.txt"
    path.write_text(f"{HEADER}\nAda\n", encoding="utf-8")
    return path


def test_template_follows_the_contract_from_dry_run_to_answer(home, script, target):
    data = {"target": str(target), "lines": ["Ada", "Grace", None]}
    plan = run(home, script, data, dry_run=True)
    assert plan.code is ExitCode.OK
    assert [item["id"] for item in plan.result.residue] == ["line-3"]
    assert target.read_text(encoding="utf-8") == f"{HEADER}\nAda\n"

    answered = {**data, "answers": {"line-3": "Alan"}}
    assert run(home, script, answered, dry_run=True).result.residue == []
    assert run(home, script, answered, dry_run=False).code is ExitCode.OK
    assert target.read_text(encoding="utf-8") == f"{HEADER}\nAda\nGrace\nAlan\n"


def test_template_second_run_changes_nothing(home, script, target):
    data = {"target": str(target), "lines": ["Grace"]}
    for _ in range(2):
        run(home, script, data, dry_run=True)
        run(home, script, data, dry_run=False)
    assert target.read_text(encoding="utf-8") == f"{HEADER}\nAda\nGrace\n"


def test_template_reports_unfinished_lines_as_partial(home, script, target):
    data = {"target": str(target), "lines": ["Grace", None]}
    run(home, script, data, dry_run=True)
    outcome = run(home, script, data, dry_run=False)
    assert outcome.code is ExitCode.PARTIAL
    assert target.read_text(encoding="utf-8") == f"{HEADER}\nAda\nGrace\n"


def test_template_drifts_when_the_target_is_not_recognised(home, script, target):
    target.write_text("# something else\n", encoding="utf-8")
    outcome = run(home, script, {"target": str(target), "lines": ["Grace"]}, dry_run=True)
    assert outcome.code is ExitCode.DRIFT
    assert target.read_text(encoding="utf-8") == "# something else\n"


@pytest.mark.parametrize("data", [{}, {"target": "x"}, {"target": "x", "lines": "Ada"}, {"target": "x", "lines": [1]}])
def test_template_rejects_bad_input(home, script, data):
    assert run(home, script, data, dry_run=True).code is ExitCode.BAD_INPUT


def test_template_handles_a_target_without_a_final_newline(home, script, target):
    target.write_text(f"{HEADER}\nAda", encoding="utf-8")
    data = {"target": str(target), "lines": ["Grace"]}
    for _ in range(2):
        run(home, script, data, dry_run=True)
        run(home, script, data, dry_run=False)
    assert target.read_text(encoding="utf-8") == f"{HEADER}\nAda\nGrace\n"
