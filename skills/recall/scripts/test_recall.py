"""Tests for recall.py. Run from this folder: uv run --isolated --no-project --with pytest python -m pytest"""
import json
import sqlite3

import pytest

import recall


def user(text, ts="2026-12-01T10:00:00.000Z", **extra):
    return {"type": "user", "timestamp": ts, "cwd": "/work/app", "gitBranch": "main",
            "message": {"role": "user", "content": text}, **extra}


def assistant(text, ts="2026-12-01T10:01:00.000Z"):
    return {"type": "assistant", "timestamp": ts,
            "message": {"role": "assistant", "content": [{"type": "text", "text": text},
                                                         {"type": "tool_use", "name": "Bash", "input": {}}]}}


def tool_result(text):
    return {"type": "user", "timestamp": "2026-12-01T10:02:00.000Z",
            "message": {"role": "user", "content": [{"type": "tool_result", "content": text}]}}


def write(path, rows, mode="w"):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, mode) as f:
        for row in rows:
            f.write(json.dumps(row) + "\n")


@pytest.fixture
def root(tmp_path):
    return tmp_path / "projects"


@pytest.fixture
def db(tmp_path):
    con = recall.connect(tmp_path / "index.sqlite")
    yield con
    con.close()


SESSION = [
    user("fix the flaky checkout test"),
    assistant("The checkout test raced the payment mock."),
    tool_result("zebra output from a tool"),
    {"type": "ai-title", "aiTitle": "Flaky checkout test"},
    {"type": "pr-link", "prNumber": 12, "prUrl": "https://example.test/pull/12"},
    user("<local-command-stdout>noise</local-command-stdout>"),
    user("meta noise", isMeta=True),
    assistant("Fixed: the mock now waits. Opened pull request 12."),
]


def test_search_finds_typed_prompts_and_replies_but_not_tool_output(root, db):
    write(root / "-work-app" / "aaaa1111.jsonl", SESSION)
    recall.update(db, root)
    hits = recall.search(db, "payment mock")
    assert [(h["session"], h["line"], h["role"]) for h in hits] == [("aaaa1111", 2, "assistant")]
    assert recall.search(db, "zebra") == []
    assert recall.search(db, "noise") == []


def test_search_treats_punctuation_as_plain_text(root, db):
    write(root / "-work-app" / "aaaa1111.jsonl", [user('why does "AND (x* fail?')])
    recall.update(db, root)
    assert len(recall.search(db, '"AND (x*')) == 1


def test_search_filters_by_project(root, db):
    write(root / "-work-app" / "aaaa1111.jsonl", [user("tune the cache")])
    write(root / "-work-site" / "bbbb2222.jsonl", [user("tune the cache")])
    recall.update(db, root)
    assert [h["session"] for h in recall.search(db, "cache", project="site")] == ["bbbb2222"]


def test_session_row_keeps_title_first_prompt_last_reply_and_pull_requests(root, db):
    write(root / "-work-app" / "aaaa1111.jsonl", SESSION)
    recall.update(db, root)
    (row,) = recall.recent(db, "-work-app")
    assert row["title"] == "Flaky checkout test"
    assert row["first_prompt"] == "fix the flaky checkout test"
    assert row["last_reply"].startswith("Fixed: the mock now waits")
    assert row["prs"] == "https://example.test/pull/12"
    assert row["started"] == "2026-12-01T10:00:00.000Z"


def test_indexing_in_two_steps_equals_indexing_once(root, tmp_path):
    path = root / "-work-app" / "aaaa1111.jsonl"
    once = recall.connect(tmp_path / "once.sqlite")
    twice = recall.connect(tmp_path / "twice.sqlite")
    write(path, SESSION[:3])
    recall.update(twice, root)
    write(path, SESSION[3:], mode="a")
    recall.update(twice, root)
    recall.update(once, root)
    dump = lambda con: (con.execute("select text, session, line, role, ts from msgs order by line").fetchall(),
                        [tuple(r) for r in con.execute("select * from sessions")])
    assert dump(once) == dump(twice)


def test_half_written_last_line_waits_for_the_next_update(root, db):
    path = root / "-work-app" / "aaaa1111.jsonl"
    write(path, [user("first prompt")])
    whole = json.dumps(user("second prompt about walrus")) + "\n"
    with open(path, "a") as f:
        f.write(whole[:30])
    recall.update(db, root)
    assert recall.search(db, "walrus") == []
    with open(path, "a") as f:
        f.write(whole[30:])
    recall.update(db, root)
    assert [h["line"] for h in recall.search(db, "walrus")] == [2]


def test_unreadable_line_is_skipped_and_the_rest_indexed(root, db):
    path = root / "-work-app" / "aaaa1111.jsonl"
    path.parent.mkdir(parents=True)
    path.write_text("{not json\n" + json.dumps(user("after the bad line")) + "\n")
    recall.update(db, root)
    assert [h["line"] for h in recall.search(db, "bad line")] == [2]


def test_subagent_and_excluded_folders_are_not_indexed(root, db):
    write(root / "-work-app" / "aaaa1111" / "subagents" / "agent-1.jsonl", [user("subagent walrus")])
    write(root / "x-claude-mem-observer-sessions-1" / "cccc3333.jsonl", [user("observer walrus")])
    recall.update(db, root)
    assert recall.search(db, "walrus") == []


def test_update_stops_at_its_time_budget_and_says_what_is_left(root, db):
    for name in ("aaaa1111", "bbbb2222"):
        write(root / "-work-app" / f"{name}.jsonl", [user("walrus")])
    assert recall.update(db, root, budget_s=0) == 2
    assert recall.update(db, root) == 0
    assert len(recall.search(db, "walrus")) == 2


def test_show_returns_the_messages_around_a_line(root, db):
    write(root / "-work-app" / "aaaa1111.jsonl", SESSION)
    recall.update(db, root)
    rows = recall.show(db, "aaaa", line=2, around=1)
    assert [r["line"] for r in rows] == [1, 2, 8]  # one message each side; line 3 is tool output
    with pytest.raises(recall.RecallError, match="no session"):
        recall.show(db, "zzzz", line=1, around=1)


def test_show_refuses_a_prefix_that_matches_two_sessions(root, db):
    write(root / "-work-app" / "aaaa1111.jsonl", [user("one")])
    write(root / "-work-app" / "aaaa2222.jsonl", [user("two")])
    recall.update(db, root)
    with pytest.raises(recall.RecallError, match="2 sessions"):
        recall.show(db, "aaaa", line=1, around=1)


def test_recap_lists_earlier_sessions_newest_first_without_the_current_one(root, db):
    write(root / "-work-app" / "aaaa1111.jsonl", SESSION)
    write(root / "-work-app" / "bbbb2222.jsonl",
          [user("add dark mode", ts="2026-12-02T09:00:00.000Z"), {"type": "ai-title", "aiTitle": "Dark mode"},
           assistant("Dark mode is in.", ts="2026-12-02T09:05:00.000Z")])
    # Scripted runs get no title from Claude Code, and 469 of 586 real sessions were such runs.
    write(root / "-work-app" / "dddd4444.jsonl", [user("reply with ready", ts="2026-12-02T12:00:00.000Z")])
    write(root / "-work-app" / "cccc3333.jsonl", [user("the session that is starting", ts="2026-12-03T09:00:00.000Z")])
    recall.update(db, root)
    text = recall.recap(db, "-work-app", current="cccc3333")
    assert text.index("Dark mode") < text.index("Flaky checkout test")
    assert "reply with ready" not in text
    assert "the session that is starting" not in text
    assert "https://example.test/pull/12" in text
    assert len(text) <= recall.RECAP_CHARS_MAX


def test_recap_is_empty_for_a_project_with_no_earlier_session(root, db):
    write(root / "-work-app" / "cccc3333.jsonl", [user("hello")])
    recall.update(db, root)
    assert recall.recap(db, "-work-app", current="cccc3333") == ""


def test_index_from_an_older_layout_is_rebuilt(root, tmp_path):
    old = sqlite3.connect(tmp_path / "index.sqlite")
    old.execute("create table sessions (id text)")
    old.execute("pragma user_version = 0")
    old.commit()
    old.close()
    con = recall.connect(tmp_path / "index.sqlite")
    write(root / "-work-app" / "aaaa1111.jsonl", SESSION)
    recall.update(con, root)
    assert len(recall.recent(con, "-work-app")) == 1
