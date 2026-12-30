"""Tests for ledger.py. Run from this folder: uv run --isolated --no-project --with pytest python -m pytest"""
import json
import time

import pytest

import ledger

USAGE = {"input_tokens": 10, "output_tokens": 100, "cache_read_input_tokens": 1000,
         "cache_creation": {"ephemeral_5m_input_tokens": 20, "ephemeral_1h_input_tokens": 30},
         "output_tokens_details": {"thinking_tokens": 40}, "speed": "standard"}


def reply(id, blocks=({"type": "text", "text": "ok"},), ts="2026-12-01T10:01:00.000Z", model="claude-opus-5-6",
          session="s1", cwd="/work/app", usage=None, **extra):
    """One reply as Claude Code writes it: a line per content block, each repeating the whole usage."""
    return [{"type": "assistant", "timestamp": ts, "sessionId": session, "cwd": cwd, **extra,
             "message": {"id": id, "model": model, "content": [block], "usage": usage or USAGE}} for block in blocks]


def typed(text, prompt_id, ts="2026-12-01T10:00:00.000Z", session="s1"):
    return {"type": "user", "timestamp": ts, "sessionId": session, "promptId": prompt_id, "uuid": "u-" + prompt_id,
            "origin": {"kind": "human"}, "message": {"role": "user", "content": text}}


def tool_result(prompt_id):
    return {"type": "user", "timestamp": "2026-12-01T10:02:00.000Z", "sessionId": "s1", "promptId": prompt_id,
            "message": {"role": "user", "content": [{"type": "tool_result", "content": 'said "kind":"human" in a file'}]}}


def tool(id, name, **input):
    return {"type": "tool_use", "id": id, "name": name, "input": input}


def write(path, rows, mode="w"):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, mode) as f:
        f.writelines(json.dumps(row, separators=(",", ":")) + "\n" for row in rows)


@pytest.fixture
def root(tmp_path):
    return tmp_path / "projects"


@pytest.fixture
def db(tmp_path):
    con = ledger.connect(tmp_path / "ledger.sqlite")
    yield con
    con.close()


def rows(con, sql):
    return [tuple(r) for r in con.execute(sql)]


def test_a_reply_written_as_several_lines_is_counted_once_with_all_its_tools(root, db):
    blocks = ({"type": "thinking", "thinking": ""}, tool("t1", "Bash", command="pytest -q"),
              tool("t2", "Edit", file_path="/work/app/main.py"))
    write(root / "p" / "s1.jsonl", reply("m1", blocks))
    ledger.update(db, root)
    assert rows(db, "select id, input, output, thinking, cache_read, write_5m, write_1h from replies") == [
        ("m1", 10, 100, 40, 1000, 20, 30)]
    assert rows(db, "select id, reply, name, detail from tools order by id") == [
        ("t1", "m1", "Bash", "pytest -q"), ("t2", "m1", "Edit", ".py")]


def test_lines_added_between_runs_are_read_once_and_totals_match_the_file(root, db):
    path = root / "p" / "s1.jsonl"
    write(path, reply("m1", (tool("t1", "Read", file_path="a.md"),)))
    ledger.update(db, root)
    # The rest of m1 arrives after the first run, then a new reply, then a line still being written.
    write(path, reply("m1", (tool("t2", "Read", file_path="b.md"),)) + reply("m2"), mode="a")
    unfinished = json.dumps(reply("m3")[0], separators=(",", ":"))  # compact, as Claude Code writes it
    with open(path, "a") as f:
        f.write(unfinished[:50])
    ledger.update(db, root)
    ledger.update(db, root)
    assert rows(db, "select count(*), sum(output) from replies") == [(2, 200)]
    assert rows(db, "select count(*) from tools") == [(2,)]
    with open(path, "a") as f:
        f.write(unfinished[50:] + "\n")
    ledger.update(db, root)
    assert rows(db, "select count(*) from replies") == [(3,)]


def test_a_reply_copied_into_another_file_is_counted_once(root, db):
    write(root / "p" / "s1.jsonl", reply("m1"))
    write(root / "p" / "s2.jsonl", reply("m1", session="s2"))
    ledger.update(db, root)
    assert rows(db, "select count(*) from replies") == [(1,)]


def test_a_file_rewritten_shorter_is_read_again_without_double_counting(root, db):
    path = root / "p" / "s1.jsonl"
    write(path, reply("m1") + reply("m2"))
    ledger.update(db, root)
    write(path, reply("m3"))
    ledger.update(db, root)
    write(path, reply("m4"), mode="a")
    ledger.update(db, root)
    assert rows(db, "select id from replies order by id") == [("m1",), ("m2",), ("m3",), ("m4",)]
    assert rows(db, "select sum(output) from replies") == [(400,)]


def test_replies_belong_to_the_last_typed_prompt_across_runs(root, db):
    path = root / "p" / "s1.jsonl"
    write(path, [typed("fix the login bug", "p1"), *reply("m1"), tool_result("p1")])
    ledger.update(db, root)
    write(path, [*reply("m2"), typed("now write the docs", "p2"), *reply("m3")], mode="a")
    ledger.update(db, root)
    assert rows(db, "select id, prompt from replies order by id") == [("m1", "p1"), ("m2", "p1"), ("m3", "p2")]
    assert rows(db, "select id, text from prompts order by id") == [("p1", "fix the login bug"), ("p2", "now write the docs")]


def test_a_subagent_file_carries_its_agent_and_what_it_was_for(root, db):
    folder = root / "p" / "s1" / "subagents"
    write(folder / "agent-a1.jsonl", reply("m1", model="claude-sonnet-5-6"))
    (folder / "agent-a1.meta.json").write_text(json.dumps(
        {"agentType": "objones:builder", "description": "Build the ledger", "model": "claude-sonnet-5-6", "toolUseId": "t9"}))
    write(root / "p" / "s1.jsonl", reply("m0", (tool("t9", "Agent", description="Build the ledger", subagent_type="objones:builder"),)))
    ledger.update(db, root)
    assert rows(db, "select id, agent, session from replies order by id") == [("m0", "", "s1"), ("m1", "a1", "s1")]
    assert rows(db, "select id, type, description, tool_use from agents") == [("a1", "objones:builder", "Build the ledger", "t9")]
    assert rows(db, "select detail from tools") == [("objones:builder",)]


def test_session_titles_are_kept(root, db):
    write(root / "p" / "s1.jsonl", [{"type": "ai-title", "sessionId": "s1", "aiTitle": "Old"},
                                    {"type": "ai-title", "sessionId": "s1", "aiTitle": "Usage plate"}])
    ledger.update(db, root)
    assert rows(db, "select id, title from sessions") == [("s1", "Usage plate")]


def test_synthetic_replies_are_left_out_and_damaged_lines_are_reported(root, db):
    path = root / "p" / "s1.jsonl"
    write(path, reply("m1", model="<synthetic>") + reply("m2"))
    with open(path, "a") as f:
        f.write('{"type":"assistant", broken\n')
    stats = ledger.update(db, root)
    assert rows(db, "select id from replies") == [("m2",)]
    assert stats == {"files": 1, "replies": 1, "damaged": 1}


def test_a_reply_without_the_usage_fields_stops_the_update(root, db):
    write(root / "p" / "s1.jsonl", reply("m1", usage={"input_tokens": 1, "output_tokens": 2}))
    with pytest.raises(KeyError):
        ledger.update(db, root)
    assert rows(db, "select count(*) from files") == [(0,)]


def test_thinking_tokens_are_unknown_not_zero_when_missing(root, db):
    write(root / "p" / "s1.jsonl", reply("m1", usage={k: v for k, v in USAGE.items() if k != "output_tokens_details"}))
    ledger.update(db, root)
    assert rows(db, "select thinking from replies") == [(None,)]


@pytest.mark.parametrize("model, usage, usd", [
    # 10 in at 4, 100 out at 20, 1000 read at 0.2, 20 5m-write at 5, 30 1h-write at 8, all per million
    ("claude-opus-5-6", USAGE, (10 * 4 + 100 * 20 + 1000 * 0.2 + 20 * 5 + 30 * 8) / 1e6),
    ("claude-fable-5-2", USAGE, (10 * 8 + 100 * 40 + 1000 * 0.2 + 20 * 10 + 30 * 16) / 1e6),
    ("claude-haiku-5-5-20261001", USAGE, (10 * 0.1 + 100 * 0.5 + 1000 * 0.01 + 20 * 0.125 + 30 * 0.2) / 1e6),
    # A Haiku 5.5 prompt over 100,000 tokens is charged five times the base price for the whole request.
    ("claude-haiku-5-5", {**USAGE, "cache_read_input_tokens": 100_000},
     5 * (10 * 0.1 + 100 * 0.5 + 100_000 * 0.01 + 20 * 0.125 + 30 * 0.2) / 1e6),
    ("claude-next-9", USAGE, None),
    ("claude-opus-5-6", {**USAGE, "speed": "fast"}, None),
])
def test_cost_at_list_prices(root, db, model, usage, usd):
    write(root / "p" / "s1.jsonl", reply("m1", model=model, usage=usage))
    ledger.update(db, root)
    assert rows(db, "select usd from replies") == [(pytest.approx(usd),)]


@pytest.mark.parametrize("cwd, project", [
    ("/Users/me/app", "/Users/me/app"),
    ("/Users/me/app/.claude/worktrees/fix-login/src", "/Users/me/app"),
    ("/private/tmp/claude-501/s/1/scratchpad/run", "scratch"),
    ("/var/folders/ab/T/x", "scratch"),
    ("/tmp/x", "scratch"),
])
def test_worktrees_fold_into_their_repo_and_temp_folders_into_scratch(cwd, project):
    assert ledger.project_of(cwd) == project


def test_spend_groups_by_local_day_not_utc(root, db, monkeypatch):
    monkeypatch.setenv("TZ", "America/Los_Angeles")
    time.tzset()
    # 06:30 UTC on the 2nd is still the evening of the 1st in Los Angeles.
    write(root / "p" / "s1.jsonl", reply("m1", ts="2026-12-02T06:30:00.000Z") + reply("m2", ts="2026-12-02T20:00:00.000Z")
          + reply("m3", ts="2026-12-02T21:00:00.000Z", model="claude-next-9"))
    ledger.update(db, root)
    one = (10 * 4 + 100 * 20 + 1000 * 0.2 + 20 * 5 + 30 * 8) / 1e6
    found = ledger.spend(db, by="day", start=0, end=2e9)
    assert [(r["key"], r["replies"], r["unpriced"]) for r in found] == [("2026-12-01", 1, 0), ("2026-12-02", 2, 1)]
    assert [r["usd"] for r in found] == [pytest.approx(one), pytest.approx(one)]
    assert ledger.spend(db, by="day", start=0, end=1) == []


def test_spend_by_side_and_project(root, db):
    write(root / "p" / "s1.jsonl", reply("m1", cwd="/Users/me/app/.claude/worktrees/x"))
    write(root / "p" / "s1" / "subagents" / "agent-a1.jsonl", reply("m2", cwd="/tmp/run"))
    ledger.update(db, root)
    assert [r["key"] for r in ledger.spend(db, by="side", start=0, end=2e9)] == ["main", "subagent"]
    assert [r["key"] for r in ledger.spend(db, by="project", start=0, end=2e9)] == ["/Users/me/app", "scratch"]
    with pytest.raises(KeyError):
        ledger.spend(db, by="replies; drop table replies", start=0, end=2e9)


def test_a_ledger_from_an_older_layout_is_rebuilt(tmp_path, root):
    path = tmp_path / "ledger.sqlite"
    old = ledger.connect(path)
    old.execute("drop table replies")
    old.execute("create table replies (id text)")
    old.execute("pragma user_version = 0")
    old.close()
    write(root / "p" / "s1.jsonl", reply("m1"))
    con = ledger.connect(path)
    ledger.update(con, root)
    assert rows(con, "select id, output from replies") == [("m1", 100)]
    con.close()
