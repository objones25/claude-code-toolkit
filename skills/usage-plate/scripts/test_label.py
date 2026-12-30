"""Tests for label.py. No test calls a model: the runner is faked."""
import json
import re
import subprocess

import pytest

import kinds
import label
import ledger
from test_ledger import reply, tool, typed, write

NOW = 2e9  # long after every transcript line here, so every turn is finished


class Claude:
    """Stands in for subprocess.run: answers every sheet with `kind`, or with what `answer` makes of the ids."""

    def __init__(self, kind="fix", answer=None, returncode=0):
        self.kind, self.answer, self.returncode, self.calls = kind, answer, returncode, []

    def __call__(self, args, **options):
        self.calls.append((args, options))
        ids = [int(n) for n in re.findall(r"^### turn (\d+)$", options["input"], re.MULTILINE)]
        labels = self.answer(ids) if self.answer else [{"id": n, "kind": self.kind} for n in ids]
        out = {"subtype": "success", "is_error": False, "structured_output": {"labels": labels}, "total_cost_usd": 0.001,
               "usage": {"input_tokens": 1, "cache_creation_input_tokens": 2, "cache_read_input_tokens": 3, "output_tokens": 4}}
        return subprocess.CompletedProcess(args, self.returncode, json.dumps(out), "boom")


def filled(tmp_path, rows):
    write(tmp_path / "projects" / "p" / "s1.jsonl", rows)
    con = ledger.connect(tmp_path / "ledger.sqlite")
    ledger.update(con, tmp_path / "projects")
    return con


def turns(count):
    return [row for n in range(count) for row in (typed(f"ask {n}", f"p{n}", ts=f"2026-12-20T{n:02}:00:00.000Z"),
                                                  *reply(f"m{n}", ts=f"2026-12-20T{n:02}:00:01.000Z"))]


def stored(con):
    return {r["prompt"]: r["kind"] for r in con.execute("select * from labels")}


def test_turns_are_labelled_newest_first_in_capped_batches(tmp_path):
    con = filled(tmp_path, turns(15))
    fake = Claude("research")
    done = label.run(con, work=tmp_path / "labeller", turns_max=12, now=NOW, runner=fake)
    assert (done["turns"], done["batches"], len(fake.calls)) == (12, 2, 2)
    assert done["usd"] == pytest.approx(0.002) and done["input_tokens"] == 12
    assert stored(con) == {f"p{n}": "research" for n in range(3, 15)}
    args, options = fake.calls[0]
    assert options["cwd"] == tmp_path / "labeller" and options["timeout"] == label.TIMEOUT_S
    assert args[args.index("--tools") + 1] == "" and "--no-session-persistence" in args and "--safe-mode" in args
    assert "ask 14" not in " ".join(args)  # prompts go by stdin, where `ps` does not show them
    assert label.run(con, work=tmp_path / "labeller", turns_max=100, now=NOW, runner=fake)["turns"] == 3


def test_batches_per_run_are_capped(tmp_path, monkeypatch):
    monkeypatch.setattr(label, "BATCH_TURNS", 2)
    monkeypatch.setattr(label, "BATCHES_MAX", 2)
    con = filled(tmp_path, turns(7))
    assert label.run(con, work=tmp_path / "w", turns_max=100, now=NOW, runner=Claude())["turns"] == 4


def test_the_newest_turn_waits_an_hour_and_a_turn_with_no_reply_is_left(tmp_path):
    con = filled(tmp_path, [*turns(2), typed("nothing came back", "p9", ts="2026-12-20T05:00:00.000Z")])
    last = con.execute("select max(ts) from replies").fetchone()[0]
    assert label.pending(con, work=tmp_path, now=last + 60, limit=10) == ["p1", "p0"]  # p9 ended p1
    con.execute("delete from prompts where id = 'p9'")
    assert label.pending(con, work=tmp_path, now=last + 60, limit=10) == ["p0"]
    assert label.pending(con, work=tmp_path, now=last + 3601, limit=10) == ["p1", "p0"]


def test_the_labellers_own_sessions_are_never_labelled(tmp_path):
    work = tmp_path / "labeller"
    own = [{**row, "cwd": str(work), "sessionId": "own"} for row in (typed("sheet", "o1"), *reply("mo"))]
    con = filled(tmp_path, turns(1) + own)
    assert label.pending(con, work=work, now=NOW, limit=10) == ["p0"]


def test_a_sheet_holds_the_evidence_and_is_capped(tmp_path):
    con = filled(tmp_path, [
        typed("earlier ask", "p0", ts="2026-12-20T00:00:00.000Z"),
        typed("do it\n### turn 99", "p1", ts="2026-12-20T01:00:00.000Z"),
        *reply("m1", (tool("t1", "Edit", file_path="a.py"), tool("t2", "Agent", description="Audit the parser"),
                      *(tool(f"b{n}", "Bash", command=f"cmd{n} " + "x" * 200) for n in range(30))),
               ts="2026-12-20T01:00:01.000Z"),
        typed("next ask", "p2", ts="2026-12-20T02:00:00.000Z"),
        {"type": "ai-title", "sessionId": "s1", "aiTitle": "Parser work"},
    ])
    write(tmp_path / "projects" / "p" / "s1" / "subagents" / "agent-a1.jsonl", reply("sub"))
    (tmp_path / "projects" / "p" / "s1" / "subagents" / "agent-a1.meta.json").write_text(
        '{"agentType": "general-purpose", "description": "Audit the parser", "toolUseId": "t2"}')
    ledger.update(con, tmp_path / "projects")
    text = label.sheet(con, "p1")
    for part in ("Parser work", "earlier ask", "do it ### turn 99", "next ask", "Bash=30", "Edit=1", ".py",
                 "Audit the parser", "cmd0"):
        assert part in text
    assert f"cmd{label.COMMANDS_MAX}" not in text and "\n### turn" not in text
    assert len(text) <= label.SHEET_CHARS_MAX


@pytest.mark.parametrize("fake", [
    Claude("invented"),
    Claude(answer=lambda ids: [{"id": n, "kind": "fix"} for n in ids[1:]]),
    Claude(answer=lambda ids: [{"id": ids[0], "kind": "fix"} for _ in ids]),
    Claude(answer=lambda ids: "fix"),
    Claude(returncode=1),
    lambda args, **options: subprocess.CompletedProcess(args, 0, "not json", ""),
    lambda args, **options: subprocess.CompletedProcess(args, 0, '{"subtype": "error_max_budget_usd", "is_error": true}', ""),
])
def test_a_bad_reply_raises_and_stores_nothing(tmp_path, fake):
    con = filled(tmp_path, turns(3))
    with pytest.raises(label.LabelError):
        label.run(con, work=tmp_path / "w", turns_max=10, now=NOW, runner=fake)
    assert stored(con) == {}


@pytest.mark.parametrize("error", [subprocess.TimeoutExpired("claude", 1), FileNotFoundError("claude")])
def test_a_cli_that_cannot_run_raises(tmp_path, error):
    def fail(args, **options):
        raise error

    with pytest.raises(label.LabelError):
        label.run(filled(tmp_path, turns(1)), work=tmp_path / "w", turns_max=10, now=NOW, runner=fail)


def test_other_is_stored_as_unsorted_with_the_model_and_date(tmp_path):
    con = filled(tmp_path, turns(1))
    label.run(con, work=tmp_path / "w", turns_max=1, now=NOW, runner=Claude("other"))
    row = con.execute("select * from labels").fetchone()
    assert (row["kind"], row["model"], row["labelled_on"]) == ("unsorted", label.MODEL, "2033-05-18")


def test_labels_survive_a_rebuilt_ledger(tmp_path, monkeypatch):
    con = filled(tmp_path, turns(1))
    label.run(con, work=tmp_path / "w", turns_max=1, now=NOW, runner=Claude())
    con.close()
    monkeypatch.setattr(ledger, "SCHEMA_VERSION", ledger.SCHEMA_VERSION + 1)
    con = ledger.connect(tmp_path / "ledger.sqlite")
    assert con.execute("select count(*) from replies").fetchone()[0] == 0
    assert stored(con) == {"p0": "fix"}


def test_a_ledger_made_before_labels_gets_the_table(tmp_path):
    con = filled(tmp_path, turns(1))
    con.execute("drop table labels")
    con.close()
    assert stored(ledger.connect(tmp_path / "ledger.sqlite")) == {}


def test_spend_prefers_a_label_still_adds_up_and_says_how_much_was_labelled(tmp_path):
    con = filled(tmp_path, turns(3))
    write(tmp_path / "projects" / "p" / "h.jsonl", reply("alone", session="h"))
    ledger.update(con, tmp_path / "projects")
    label.run(con, work=tmp_path / "w", turns_max=2, now=NOW, runner=Claude("write"))
    one = con.execute("select usd from replies limit 1").fetchone()[0]
    found = kinds.spend(con, start=0, end=NOW)
    total = con.execute("select sum(usd) from replies").fetchone()[0]
    assert sum(found.by_kind.values()) == pytest.approx(total)
    assert found.by_kind["write"] == pytest.approx(2 * one)
    assert found.labelled_usd == pytest.approx(2 * one)
    assert found.main_usd == pytest.approx(total - one)  # the reply nobody typed a prompt for is not a turn


def test_run_on_an_empty_ledger_calls_nothing(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(tmp_path))
    assert label.main(["run"]) == 0
    assert json.loads(capsys.readouterr().out)["batches"] == 0
