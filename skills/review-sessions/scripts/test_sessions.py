"""Tests for sessions.py. Run from this folder: uv run --isolated --no-project --with pytest python -m pytest"""
import json
import random
from datetime import datetime, timedelta, timezone

import pytest

import sessions

A, B, C = (f"{c * 8}-0000-4000-8000-000000000000" for c in "abc")
START = datetime(2026, 12, 1, 10, 0, 0, tzinfo=timezone.utc)


class Log:
    """Builds a transcript. Every row's time is given in seconds after START, so the answers can be worked by hand."""

    def __init__(self, session):
        self.session, self.rows = session, []

    def row(self, at, kind, **extra):
        stamp = (START + timedelta(seconds=at)).isoformat(timespec="milliseconds").replace("+00:00", "Z")
        self.rows.append({"type": kind, "uuid": f"{self.session[:8]}-{len(self.rows)}", "timestamp": stamp,
                          "sessionId": self.session, **extra})
        return self

    def typed(self, at, text):
        return self.row(at, "user", origin={"kind": "human"}, message={"role": "user", "content": text})

    def notice(self, at, text="<task-notification>done</task-notification>"):
        return self.row(at, "user", origin={"kind": "task-notification"}, message={"role": "user", "content": text})

    def says(self, at, text):
        return self.row(at, "assistant", message={"role": "assistant", "content": [{"type": "text", "text": text}]})

    def calls(self, at, key, name="Bash", **given):
        return self.row(at, "assistant", message={"role": "assistant", "content": [
            {"type": "tool_use", "id": key, "name": name, "input": given or {"command": "make"}}]})

    def returns(self, at, key, text="ok", error=False):
        return self.row(at, "user", message={"role": "user", "content": [
            {"type": "tool_result", "tool_use_id": key, "content": text, "is_error": error}]})

    def ends(self, at, ms=0):
        return self.row(at, "system", subtype="turn_duration", durationMs=ms)

    def save(self, root, project="work"):
        path = root / project / f"{self.session}.jsonl"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("".join(json.dumps(r) + "\n" for r in self.rows))
        return path


def seconds(path):
    return {k: round(v) for k, v in sessions.read(path).seconds.items() if v}


def test_each_kind_of_time_is_counted_apart(tmp_path):
    path = (Log(A).typed(0, "build it").calls(10, "t1").returns(70, "t1").says(75, "Done.").ends(75)
            .typed(375, "now test it").says(380, "Tested.").ends(380).save(tmp_path))
    # Claude 0-10, 70-75 and 375-380; the tool 10-70; the user 75-375
    assert seconds(path) == {"claude": 20, "tool": 60, "user": 300}


def test_overlapping_turn_records_add_nothing(tmp_path):
    """Claude Code's turn_duration can reach back over earlier turns. 152 sessions added up to 368 hours instead of 108."""
    path = (Log(A).typed(0, "one").says(20, "First.").ends(20, ms=20_000)
            .typed(50, "two").says(60, "Second.").ends(60, ms=60_000).save(tmp_path))
    assert seconds(path) == {"claude": 30, "user": 30}


def test_a_subagent_beside_another_call_counts_once(tmp_path):
    path = (Log(A).typed(0, "go").calls(10, "agent", "Agent", description="Look around").calls(10, "t1")
            .returns(40, "t1").returns(110, "agent").says(115, "Done.").save(tmp_path))
    found = sessions.read(path)
    assert seconds(path) == {"claude": 15, "tool": 100}
    assert [(round(c.seconds), c.name) for c in found.calls] == [(30, "Bash"), (100, "Agent")]


def test_time_until_a_background_job_reports_is_neither_claude_nor_the_user(tmp_path):
    path = (Log(A).typed(0, "/code-review high").notice(200).says(210, "It found one bug.").ends(210)
            .notice(300).says(305, "A second job ended.").ends(305).save(tmp_path))
    assert seconds(path) == {"background": 290, "claude": 15}


def test_a_question_waits_for_the_user(tmp_path):
    path = (Log(A).typed(0, "go").calls(5, "q", "AskUserQuestion", questions=[]).returns(605, "q").says(610, "Right.").save(tmp_path))
    assert seconds(path) == {"claude": 10, "user": 600}


def test_rows_rewritten_after_a_compaction_do_not_turn_time_back(tmp_path):
    log = Log(A).typed(0, "go").says(100, "Working.")
    log.row(20, "user", message={"role": "user", "content": "an old row, stored again"})
    assert seconds(log.says(130, "Done.").save(tmp_path)) == {"claude": 130}


def test_any_sequence_of_stretches_is_read_back(tmp_path):
    """The transcript is built from known stretches, so the generator is the independent answer."""
    rng = random.Random(7)
    for n in range(150):
        log, at, want = Log(A).typed(0, "go"), 0, dict.fromkeys(("claude", "tool", "user", "background"), 0)
        for i in range(rng.randrange(6)):
            kind, s = rng.choice(list(want)), rng.choice([0, 1, 59, 600])
            want[kind] += s
            if kind == "claude":
                log.says(at := at + s, "Working.")
            elif kind == "tool":
                log.calls(at, f"t{i}").returns(at := at + s, f"t{i}")
            elif kind == "user":
                log.ends(at).typed(at := at + s, "more")
            else:
                log.ends(at).notice(at := at + s)
        assert seconds(log.save(tmp_path, f"p{n}")) == {k: v for k, v in want.items() if v}


def resumed(root):
    old = Log(A).typed(0, "build it").calls(10, "t1").returns(190, "t1").says(200, "Built.").ends(200)
    new = Log(B)
    new.rows = [dict(r) for r in old.rows]
    new.typed(500, "try again").says(540, "Fixed.").ends(540)
    return old.save(root), new.save(root)


def test_a_resumed_copy_names_its_original_and_counts_only_its_own_part(tmp_path):
    old, new = resumed(tmp_path)
    assert [(c.session, c.shared, c.of, c.last_line) for c in sessions.copies(new)] == [(A, 5, 7 + 1, 5)]
    assert sessions.copies(old) == []
    found = sessions.read(new, sessions.copied_ids(new))
    assert {k: round(v) for k, v in found.seconds.items() if v} == {"claude": 40}
    assert [m.line for m in found.messages] == [6] and found.calls == []


def test_an_unrelated_session_is_not_a_copy(tmp_path):
    Log(A).typed(0, "one").save(tmp_path)
    assert sessions.copies(Log(B).typed(5, "two").save(tmp_path)) == []


def test_earlier_reviews_are_found_with_their_report(tmp_path):
    target = Log(A).typed(0, "build it").says(60, "Built.").ends(60).typed(5000, "more").says(5100, "More.").save(tmp_path)
    review = (Log(B).typed(100, f"<pasted_content>Review a past session. Its transcript is /x/{A}.jsonl</pasted_content>")
              .says(110, "I'll outline it first.").calls(120, "t1").returns(130, "t1").says(200, "The build cost most.").ends(200)
              .typed(300, "thanks").says(310, "Glad to help.").save(tmp_path, "elsewhere"))
    Log(C).typed(100, "unrelated").says(110, f"I saw {A} in a listing.").save(tmp_path)
    [found] = sessions.reviews(target, tmp_path)
    assert (found.path, found.prompt_line, found.report_line) == (review, 1, 5)
    assert found.went_on  # the reviewed session has rows after the report


def test_the_session_doing_the_review_is_not_an_earlier_one(tmp_path, monkeypatch):
    target = Log(A).typed(0, "build it").says(60, "Built.").save(tmp_path)
    Log(B).typed(100, f"/objones:review-sessions /x/{A}.jsonl").says(200, "Here is the outline.").save(tmp_path)
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", B)
    assert sessions.reviews(target, tmp_path) == []


def test_a_review_made_after_the_session_ended_did_not_miss_anything(tmp_path):
    target = Log(A).typed(0, "build it").says(60, "Built.").save(tmp_path)
    Log(B).typed(100, f"/objones:review-sessions /x/{A}.jsonl").says(200, "Nothing to change.").save(tmp_path)
    assert [r.went_on for r in sessions.reviews(target, tmp_path)] == [False]


def test_messages_sent_while_claude_works_are_listed(tmp_path):
    log = Log(A).typed(0, "go").calls(5, "t1")
    log.row(20, "attachment", attachment={"origin": {"kind": "human"}, "prompt": "use the other file"})
    found = sessions.read(log.returns(30, "t1", "no such file", error=True).says(35, "Switched.").save(tmp_path))
    assert [(m.line, m.text) for m in found.messages] == [(1, "go"), (3, "use the other file")]
    assert [(c.line, c.end_line, c.error) for c in found.calls] == [(2, 4, "no such file")]


def test_answers_and_reasons_for_a_rejection_are_listed(tmp_path):
    log = Log(A).typed(0, "go").calls(5, "q", "AskUserQuestion", questions=[]).returns(65, "q").calls(70, "t1").returns(90, "t1", error=True)
    log.rows[2]["toolUseResult"] = {"answers": {"Which look?": "the shelves"}}
    log.rows[4]["toolUseResult"] = "The tool use was rejected. The user said: not on main"
    found = sessions.read(log.save(tmp_path))
    assert [m.line for m in found.messages] == [1, 3, 5]
    assert "the shelves" in found.messages[1].text and "not on main" in found.messages[2].text
    assert len(found.turns) == 1


def test_a_call_that_never_returned_and_a_damaged_line_are_reported(tmp_path):
    path = Log(A).typed(0, "go").calls(5, "t1").save(tmp_path)
    path.write_text(path.read_text() + "{broken\n")
    found = sessions.read(path)
    assert (found.unfinished, found.damaged) == ([2], [3])


def findings(tmp_path, **change):
    path = Log(A).typed(0, "go").calls(10, "t1").returns(100, "t1", 'it said "no\nspace"').save(tmp_path)
    one = {"transcript": str(path), "lines": [2, 3], "quote": 'said "no\nspace"', "seconds": 90, **change}
    (tmp_path / "f.json").write_text(json.dumps([one]))
    return sessions.main(["check", str(tmp_path / "f.json")])


def test_check_accepts_a_quote_and_a_time_that_match(tmp_path, capsys):
    assert findings(tmp_path) == 0
    assert "0 wrong" in capsys.readouterr().out


@pytest.mark.parametrize("change", [{"quote": "all tests pass"}, {"seconds": 60}, {"lines": [2, 9]}, {"quote": ""}])
def test_check_refuses_what_the_transcript_does_not_say(tmp_path, capsys, change):
    assert findings(tmp_path, **change) == 1
    assert "1 wrong" in capsys.readouterr().out


def test_outline_prints_copies_reviews_and_whether_the_session_is_still_running(tmp_path, capsys, monkeypatch):
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(tmp_path))
    _, new = resumed(tmp_path / "projects")
    assert sessions.main(["outline", str(new)]) == 0
    out = capsys.readouterr().out
    assert f"copy of {A[:8]}" in out and "5 of 8" in out and "still running" not in out
    now = Log(C)
    now.typed((datetime.now(timezone.utc) - START).total_seconds(), "hello")
    assert sessions.main(["outline", str(now.save(tmp_path / "projects"))]) == 0
    assert "still running" in capsys.readouterr().out


def test_show_prints_calls_and_results_cut_to_length(tmp_path, capsys):
    path = Log(A).typed(0, "go").calls(10, "t1", command="make all").returns(20, "t1", "x" * 500).save(tmp_path)
    assert sessions.main(["show", str(path), "2-3", "--chars", "40"]) == 0
    out = capsys.readouterr().out
    assert "make all" in out and "x" * 40 in out and "x" * 41 not in out and "go" not in out


def test_a_missing_transcript_is_an_error(tmp_path):
    with pytest.raises(FileNotFoundError):
        sessions.main(["outline", str(tmp_path / "none.jsonl")])
