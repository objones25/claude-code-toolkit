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
    hits = recall.search(db, "raced payment")
    assert [(h["session"], h["line"], h["role"], h["source"]) for h in hits] == [("aaaa1111", 2, "assistant", "transcript")]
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
    dump = lambda con: (con.execute("select text, session, line, role, ts, source, tag from msgs order by line").fetchall(),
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


def test_search_ranks_the_message_with_most_of_the_words_first_and_needs_only_one(root, db):
    # Every search in the logs this replaced had 4 to 12 words; requiring all of them found nothing.
    write(root / "-work-app" / "aaaa1111.jsonl", SESSION)
    recall.update(db, root)
    hits = recall.search(db, "checkout payment mock gateway research")
    assert hits[0]["line"] == 2
    assert {h["line"] for h in hits} == {1, 2, 8}


def handback(report):
    return {"type": "user", "isMeta": True, "timestamp": "2026-12-01T10:03:00.000Z",
            "origin": {"kind": "peer", "handback": True, "handbackReportText": report, "name": "general-purpose"},
            "message": {"role": "user", "content": "Another Claude session sent a message:\n<agent-message>" + report}}


def agent_result(text, **result):
    return {"type": "user", "timestamp": "2026-12-01T10:04:00.000Z", "toolUseResult": {"agentId": "a1", **result},
            "message": {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "t1",
                                                     "content": [{"type": "text", "text": text}]}]}}


def test_subagent_reports_are_indexed_but_not_the_launch_notice(root, db):
    write(root / "-work-app" / "aaaa1111.jsonl", [
        user("research rivals"),
        handback("Background report: the ocelot tool is the closest rival."),
        agent_result("Foreground report: the pangolin tool has no search."),
        agent_result("Async agent launched successfully. narwhal", isAsync=True),
    ])
    recall.update(db, root)
    assert [(h["line"], h["role"]) for h in recall.search(db, "ocelot")] == [(2, "subagent")]
    assert [(h["line"], h["role"]) for h in recall.search(db, "pangolin")] == [(3, "subagent")]
    assert recall.search(db, "narwhal") == []
    assert recall.recent(db, "-work-app") == []  # a report is not a typed prompt, so no title and no recap entry


def test_corrections_are_tagged_on_typed_prompts_only(root, db):
    write(root / "-work-app" / "aaaa1111.jsonl", [
        user("build the page"),
        assistant("Here it is. I hope it is not generic."),
        user("first line is fine\nthis looks like generic AI slop", ts="2026-12-01T11:00:00.000Z"),
        user("I told you to use the token file", ts="2026-12-01T12:00:00.000Z"),
    ])
    recall.update(db, root)
    found = recall.corrections(db)
    assert [(c["line"], c["tag"], c["said"]) for c in found] == [
        (4, "repeated-yourself", "I told you to use the token file"),
        (3, "called-slop", "this looks like generic AI slop"),
    ]
    assert recall.corrections(db, project="site") == []


def claude_mem_db(path, notes=2):
    con = sqlite3.connect(path)
    con.execute("create table observations (id integer primary key, project, type, title, subtitle, facts, narrative, created_at)")
    con.execute("create table session_summaries (id integer primary key, project, request, investigated, learned, completed,"
                " next_steps, notes, created_at)")
    for i in range(1, notes + 1):
        con.execute("insert into observations values (?, 'Design', 'discovery', ?, 'sub', ?, 'A narrative about quokkas.', ?)",
                    (i, f"Note {i}", json.dumps(["fact one", "fact two"]), f"2026-12-2{i}T08:00:00.000Z"))
    con.execute("insert into session_summaries values (1, 'Design', 'asked for wombats', null, 'learned x', 'did y', 'next z',"
                " null, '2026-12-22T09:00:00.000Z')")
    con.commit()
    con.close()


def test_claude_mem_notes_are_exported_once_and_searchable_as_their_own_source(root, db, tmp_path):
    claude_mem_db(tmp_path / "mem.db")
    out = tmp_path / "imported"
    assert recall.export_claude_mem(tmp_path / "mem.db", out) == {"note": 2, "summary": 1}
    assert recall.export_claude_mem(tmp_path / "mem.db", out) == {"note": 0, "summary": 0}
    recall.update(db, root, imported=out)
    recall.update(db, root, imported=out)
    (hit,) = recall.search(db, "wombats")
    assert (hit["source"], hit["role"], hit["project"], hit["ts"]) == ("claude-mem", "summary", "Design", "2026-12-22T09:00:00.000Z")
    hits = recall.search(db, "quokkas fact")
    assert {(h["source"], h["role"], h["line"]) for h in hits} == {("claude-mem", "note", 1), ("claude-mem", "note", 2)}
    assert db.execute("select count(*) from msgs where source = 'claude-mem'").fetchone()[0] == 3
    assert [m["line"] for m in recall.show(db, hits[0]["session"], line=1, around=0)] == [1]


def test_export_adds_only_the_notes_written_since_the_last_one(root, db, tmp_path):
    claude_mem_db(tmp_path / "mem.db")
    out = tmp_path / "imported"
    recall.export_claude_mem(tmp_path / "mem.db", out)
    recall.update(db, root, imported=out)
    con = sqlite3.connect(tmp_path / "mem.db")
    con.execute("insert into observations values (3, 'Site', 'decision', 'Chose axolotl', null, null, null, '2026-12-23T08:00:00.000Z')")
    con.commit()
    con.close()
    assert recall.export_claude_mem(tmp_path / "mem.db", out) == {"note": 1, "summary": 0}
    recall.update(db, root, imported=out)
    assert db.execute("select count(*) from msgs where source = 'claude-mem'").fetchone()[0] == 4
    assert [h["project"] for h in recall.search(db, "axolotl")] == ["Site"]


def test_export_names_a_missing_database(tmp_path):
    with pytest.raises(recall.RecallError, match="no claude-mem database"):
        recall.export_claude_mem(tmp_path / "absent.db", tmp_path / "imported")


def test_index_from_the_first_released_layout_is_rebuilt_with_the_new_columns(root, tmp_path):
    old = sqlite3.connect(tmp_path / "index.sqlite")
    old.executescript("""create table files (path text primary key, offset integer not null, lines integer not null);
        create table sessions (id text primary key, project text not null, cwd text, branch text, title text,
                               started text, ended text, first_prompt text, last_reply text, prs text);
        create virtual table msgs using fts5(text, session unindexed, line unindexed, role unindexed, ts unindexed);
        insert into files values ('gone.jsonl', 10, 1);
        pragma user_version = 1;""")
    old.close()
    con = recall.connect(tmp_path / "index.sqlite")
    write(root / "-work-app" / "aaaa1111.jsonl", SESSION)
    recall.update(con, root)
    assert recall.search(con, "raced")[0]["source"] == "transcript"
    assert con.execute("select count(*) from files").fetchone()[0] == 1


def test_compaction_summary_is_not_indexed_as_something_the_user_typed(root, db):
    # Claude Code stores its own summary as a user row; it repeats earlier messages, complaints included.
    write(root / "-work-app" / "aaaa1111.jsonl", [
        user("build the page"),
        user('Summary: the user said "this is generic slop" about the capybara page', isCompactSummary=True),
    ])
    recall.update(db, root)
    assert recall.search(db, "capybara") == []
    assert recall.corrections(db) == []
