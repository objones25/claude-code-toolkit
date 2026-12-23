"""Tests for the skill's scripts. Run from the skill root: python -m pytest tests -q

The Inspect smoke test is skipped when inspect_ai is not installed.
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
FIX = Path(__file__).parent / "fixtures"
sys.path.insert(0, str(ROOT / "scripts"))

import reliability as rel  # noqa: E402
import tool_budget as tb  # noqa: E402
import tool_lint  # noqa: E402
import rule_of_two_audit as r2  # noqa: E402
import triage_transcripts as tri  # noqa: E402
import cache_prefix_check as cpc  # noqa: E402
import agent_loop as al  # noqa: E402


# ---------------------------------------------------------------- reliability
class TestReliability:
    def test_pass_at_k_matches_closed_form(self):
        # 1 - C(3,2)/C(8,2) = 1 - 3/28
        assert rel.pass_at_k(8, 5, 2) == pytest.approx(1 - 3 / 28)

    def test_pass_hat_k_matches_closed_form(self):
        # C(7,4)/C(8,4) = 35/70
        assert rel.pass_hat_k(8, 7, 4) == pytest.approx(0.5)

    def test_k1_both_equal_raw_rate(self):
        assert rel.pass_at_k(10, 6, 1) == pytest.approx(0.6)
        assert rel.pass_hat_k(10, 6, 1) == pytest.approx(0.6)

    def test_pass_hat_k_never_exceeds_pass_at_k(self):
        for n in range(1, 9):
            for c in range(n + 1):
                for k in range(1, n + 1):
                    assert rel.pass_hat_k(n, c, k) <= rel.pass_at_k(n, c, k) + 1e-12

    def test_rejects_k_above_n(self):
        with pytest.raises(ValueError, match="run more trials"):
            rel.pass_hat_k(3, 3, 5)

    def test_matches_inspect_estimators(self):
        """Same formulas Inspect's pass_at / pass_k reducers use (read from its source)."""
        n, c, k = 6, 4, 2
        inspect_pass_at = 1.0 - math.prod(1.0 - k / x for x in range(n - c + 1, n + 1))
        assert rel.pass_at_k(n, c, k) == pytest.approx(inspect_pass_at)
        assert rel.pass_hat_k(n, c, k) == pytest.approx(math.comb(c, k) / math.comb(n, k))

    def test_compare_detects_clear_gain_and_ignores_noise(self):
        old = {f"t{i}": (5, 2) for i in range(30)}
        new = {f"t{i}": (5, 5) for i in range(30)}
        assert rel.compare(old, new).distinguishable
        noisy_new = {f"t{i}": (5, 3 if i % 2 else 1) for i in range(30)}
        assert not rel.compare(old, noisy_new).distinguishable

    def test_suite_metric_means_the_chosen_per_task_metric(self):
        results = {"a": (4, 2), "b": (4, 4)}
        # pass^2: a = C(2,2)/C(4,2) = 1/6, b = 1. pass@2: a = 1 - C(2,2)/C(4,2) = 5/6, b = 1.
        assert rel.suite_metric(results, 2) == pytest.approx((1 / 6 + 1) / 2)
        assert rel.suite_metric(results, 2, "pass@k") == pytest.approx((5 / 6 + 1) / 2)

    def test_compare_needs_two_shared_tasks(self):
        two = {"a": (4, 1), "b": (4, 2)}
        assert rel.compare(two, two).n_tasks == 2
        with pytest.raises(ValueError, match="at least two tasks"):
            rel.compare({"a": (4, 1), "x": (4, 1)}, {"a": (4, 3), "y": (4, 3)})

    def test_compare_constant_difference_gives_exact_delta_and_interval(self):
        old = {f"t{i}": (4, 1) for i in range(3)}
        new = {f"t{i}": (4, 3) for i in range(3)}
        r = rel.compare(old, new)
        assert (r.delta, r.ci_low, r.ci_high, r.n_tasks) == (0.5, 0.5, 0.5, 3)

    def test_compare_interval_is_the_central_95_percent(self):
        # 20 tasks with per-task differences alternating 0 and 1: the bootstrap mean
        # is Binomial(20, 0.5) / 20, whose 2.5th and 97.5th percentiles are 0.3 and 0.7.
        old = {f"t{i}": (2, 0) for i in range(20)}
        new = {f"t{i}": (2, 2 * (i % 2)) for i in range(20)}
        r = rel.compare(old, new)
        assert r.delta == pytest.approx(0.5)
        assert r.ci_low == pytest.approx(0.3, abs=0.051)
        assert r.ci_high == pytest.approx(0.7, abs=0.051)

    def test_compare_small_iteration_count_stays_in_range(self):
        old = {f"t{i}": (2, 0) for i in range(20)}
        new = {f"t{i}": (2, 2 * (i % 2)) for i in range(20)}
        r = rel.compare(old, new, iters=40)
        assert 0.0 <= r.ci_low <= r.delta <= r.ci_high <= 1.0

    def test_cli_passk(self, capsys):
        rel.main(["passk", "--n", "8", "--c", "7", "--k", "4"])
        assert json.loads(capsys.readouterr().out) == {"pass@k": 1.0, "pass^k": 0.5}

    def test_cli_budget(self, capsys):
        rel.main(["budget", "--tasks", "40", "--trials", "5", "--cost", "0.30"])
        assert json.loads(capsys.readouterr().out) == {"runs": 400, "cost": 120.0}

    def test_cli_compare_reads_counts_and_boolean_trials(self, tmp_path, capsys):
        old = tmp_path / "old.json"
        new = tmp_path / "new.json"
        old.write_text(json.dumps({"a": [4, 1], "b": [4, 1], "c": [4, 1]}))
        new.write_text(json.dumps({"a": [True, True, True, False], "b": [True, True, True, False],
                                   "c": [True, True, True, False]}))
        rel.main(["compare", str(old), str(new)])
        out = json.loads(capsys.readouterr().out)
        assert out == {"delta": 0.5, "ci_low": 0.5, "ci_high": 0.5, "n_tasks": 3, "distinguishable": True}

    def test_cli_with_no_arguments_prints_the_worked_example(self, capsys):
        rel.main([])
        assert capsys.readouterr().out == (
            "One task, 8 trials, 7 passed:\n"
            "  k=1: pass@k=0.875  pass^k=0.875\n"
            "  k=2: pass@k=1.000  pass^k=0.750\n"
            "  k=4: pass@k=1.000  pass^k=0.500\n"
            "  k=8: pass@k=1.000  pass^k=0.000\n"
            "\nPer-attempt success needed for pass^k = 0.90:\n"
            "  k=1: p >= 0.900\n"
            "  k=3: p >= 0.965\n"
            "  k=8: p >= 0.987\n"
            "\nBudget, 40 tasks x 5 trials x 2 versions at $0.30/run: {'runs': 400, 'cost': 120.0}\n"
        )

    def test_identical_runs_are_not_distinguishable(self):
        same = {f"t{i}": (4, 2) for i in range(5)}
        r = rel.compare(same, same)
        assert (r.ci_low, r.ci_high) == (0.0, 0.0) and not r.distinguishable

    def test_budget_cost_rounds_to_cents(self):
        assert rel.run_budget(1, 1, 1, 0.123) == {"runs": 1, "cost": 0.12}

    def test_load_reads_a_single_boolean_trial(self, tmp_path):
        f = tmp_path / "one.json"
        f.write_text(json.dumps({"a": [True], "b": [3, 2]}))
        assert rel._load(str(f)) == {"a": (1, 1), "b": (3, 2)}

    def test_budget(self):
        assert rel.run_budget(40, 5, 2, 0.30) == {"runs": 400, "cost": 120.0}

    def test_per_trial_rate(self):
        assert rel.per_trial_rate_needed(0.9, 8) ** 8 == pytest.approx(0.9)


# ---------------------------------------------------------------- tool budget
class TestToolBudget:
    TEXT = "\n".join(f"line {i} " + "x" * 36 for i in range(1000))

    def test_docstring_hint_matches_real_output(self):
        import re
        assert tb.__doc__ is not None
        match = re.search(r'"(\[showing [^"]+\])"', tb.__doc__)
        assert match is not None
        quoted = match.group(1)
        text = "\n".join(f"row {i}" for i in range(1483))
        real = tb.budget_text(text, max_tokens=400).text.splitlines()[-1]
        shape = r"\[showing lines \d+-\d+ of [\d,]+; call again with offset=\d+\]"
        assert re.fullmatch(shape, real), real
        assert re.fullmatch(shape, quoted), quoted

    def test_small_text_untouched(self):
        b = tb.budget_text("a\nb", max_tokens=100)
        assert b.text == "a\nb" and not b.truncated and b.next_offset is None

    def test_truncation_is_visible_and_recoverable(self):
        b = tb.budget_text(self.TEXT, max_tokens=200)
        assert b.truncated and b.next_offset is not None
        assert f"offset={b.next_offset}" in b.text.splitlines()[-1]
        assert "of 1,000" in b.text

    def test_paging_covers_everything_once(self):
        seen, off = [], 0
        while off is not None:
            b = tb.budget_text(self.TEXT, offset=off, max_tokens=500)
            seen += [l for l in b.text.splitlines() if l.startswith("line ")]
            off = b.next_offset
        assert len(seen) == 1000 and len(set(seen)) == 1000

    def test_records_drop_plumbing_fields(self):
        recs = [{"name": f"f{i}", "uuid": "9f2c-...", "mime_type": "x"} for i in range(50)]
        b = tb.budget_records(recs, fields=["name"], limit=10)
        assert "uuid" not in b.text and b.next_offset == 10
        assert "of 50" in b.text

    def test_records_keep_the_requested_fields(self):
        recs = [{"name": f"f{i}", "uuid": "9f2c"} for i in range(3)]
        b = tb.budget_records(recs, fields=["name"])
        assert [json.loads(l) for l in b.text.splitlines()] == [{"name": "f0"}, {"name": "f1"}, {"name": "f2"}]

    def test_one_huge_line_is_cut_to_the_budget_with_a_visible_hint(self):
        b = tb.budget_text("x" * 1_000_000, max_tokens=100)
        assert b.truncated
        assert len(b.text) < 100 * tb.CHARS_PER_TOKEN + 200
        assert "truncated" in b.text.splitlines()[-1] and "1,000,000" in b.text.splitlines()[-1]

    def test_line_of_exactly_the_budget_is_not_cut(self):
        b = tb.budget_text("abcdefgh", max_tokens=2)
        assert b.text == "abcdefgh" and not b.truncated

    def test_cut_note_numbers_the_record_in_the_whole_list(self):
        recs = [{"t": "x" * 50} for _ in range(4)]
        b = tb.budget_records(recs, offset=1, limit=2, max_tokens=5)
        assert "record 2 truncated" in b.text and b.next_offset == 2

    @pytest.mark.parametrize("kwargs", [{"max_tokens": 0}, {"max_tokens": -1}, {"offset": 3}])
    def test_text_rejects_bad_budget_or_offset(self, kwargs):
        text = "" if "offset" in kwargs else "abc"
        with pytest.raises(ValueError):
            tb.budget_text(text, **kwargs)

    @pytest.mark.parametrize("limit", [0, -1])
    def test_records_reject_a_non_positive_limit(self, limit):
        with pytest.raises(ValueError):
            tb.budget_records([{"a": 1}] * 5, limit=limit)

    def test_offset_at_the_end_is_rejected(self):
        with pytest.raises(ValueError, match="offset"):
            tb.budget_text("a\nb\nc", offset=3)

    def test_records_with_a_raw_line_separator_page_without_skipping(self):
        recs = [{"i": 0, "t": "a\u2028b"}] + [{"i": i, "t": "ok"} for i in range(1, 6)]
        b = tb.budget_records(recs, limit=3)
        assert b.next_offset == 3 and "records 1-3 of 6" in b.text
        assert sum(1 for l in b.text.split("\n") if l.startswith("{")) == 3


# ---------------------------------------------------------------- tool lint
class TestToolLint:
    def test_flags_overlap_boundary_vague_and_unmarked_write(self):
        tools = json.loads((FIX / "tools_overlapping.json").read_text())
        findings, stats = tool_lint.lint(tools)
        checks = {(f.check, tuple(f.tools)) for f in findings}
        assert ("overlap", ("search_customers", "find_customer")) in checks
        assert ("boundary", ("find_customer",)) in checks
        assert ("vague-param", ("find_customer",)) in checks
        assert ("write-unmarked", ("delete_customer",)) in checks
        assert not any(f.tools == ["get_customer_context"] and f.check == "thin-desc" for f in findings)
        assert stats["tools"] == 4

    def test_catalog_size_warning(self):
        tools = [{"name": f"tool_{i}", "description": "Does one specific distinct thing number " + str(i) * 5,
                  "input_schema": {}} for i in range(12)]
        findings, _ = tool_lint.lint(tools, overlap=0.99)
        assert any(f.check == "catalog-size" for f in findings)

    def test_accepts_openai_and_mcp_shapes(self):
        tools = [{"type": "function", "function": {"name": "a_b", "description": "x",
                                                   "parameters": {"properties": {"id": {}}}}},
                 {"name": "c_d", "description": "y", "inputSchema": {"properties": {"id": {}}}}]
        findings, _ = tool_lint.lint(tools)
        assert any(f.check == "vague-param" and f.tools == ["a_b"] for f in findings)
        # The MCP tool's inputSchema must be read, not just survive: its `id` param is vague.
        assert any(f.check == "vague-param" and f.tools == ["c_d"] for f in findings)

    @pytest.mark.parametrize("sentence", [
        "Do not call this for refunds.", "Never use this to look up orders.", "Don\u2019t use this for refunds.",
        "Should not be used for refunds.", "Avoid this when the order id is unknown.",
    ])
    def test_boundary_phrases_count_as_saying_when_not_to_use(self, sentence):
        d = "Search the customer database for orders by id and return shipping status details. " + sentence
        tools = [{"name": "search_orders", "description": d, "input_schema": {}},
                 {"name": "find_orders", "description": d, "input_schema": {}}]
        findings, _ = tool_lint.lint(tools)
        assert any(f.check == "overlap" for f in findings)
        assert not any(f.check == "boundary" for f in findings)

    def test_avoid_alone_is_not_a_boundary(self):
        d = "Search the customer database for orders by id and return shipping status details. Use it to avoid duplicates."
        tools = [{"name": "search_orders", "description": d, "input_schema": {}},
                 {"name": "find_orders", "description": d, "input_schema": {}}]
        findings, _ = tool_lint.lint(tools)
        assert any(f.check == "boundary" for f in findings)

    @pytest.mark.parametrize("name", ["deleteCustomer", "DeleteCustomer", "HTTPDelete", "sendSMSNow"])
    def test_camel_case_write_name_is_flagged(self, name):
        findings, _ = tool_lint.lint([{"name": name, "description": "x", "inputSchema": {}}])
        assert any(f.check == "write-unmarked" and f.tools == [name] for f in findings)

    @staticmethod
    def _distinct(n):
        return [{"name": f"t{i}", "description": f"word{i}", "input_schema": {}} for i in range(n)]

    def test_catalog_size_starts_at_ten_tools(self):
        # Anthropic's tool search page: "10 or more tools"
        assert any(f.check == "catalog-size" for f in tool_lint.lint(self._distinct(10), overlap=0.99)[0])
        assert not any(f.check == "catalog-size" for f in tool_lint.lint(self._distinct(9), overlap=0.99)[0])

    def test_cli_exit_codes(self, tmp_path, capsys):  # capsys keeps the CLI output out of the log
        assert tool_lint.main([str(FIX / "tools_overlapping.json")]) == 1
        clean = tmp_path / "clean.json"
        clean.write_text(json.dumps([{"name": "get_weather", "description": " ".join(["Return today's forecast"] * 6),
                                      "annotations": {"readOnlyHint": True},
                                      "input_schema": {"properties": {"city_name": {}}}}]))
        assert tool_lint.main([str(clean)]) == 0


# ---------------------------------------------------------------- rule of two
class TestRuleOfTwo:
    def reports(self):
        return {r.name: r for r in r2.audit(json.loads((FIX / "email_agent_manifest.json").read_text()))}

    def test_single_agent_violates(self):
        assert self.reports()["single_agent"].violation

    def test_human_gate_on_c_clears_it(self):
        assert not self.reports()["gated_agent"].violation

    def test_free_text_handoff_inherits_untrusted_input(self):
        r = self.reports()
        assert r["sender_free_text"].violation and r["sender_free_text"].inherited_a_from == ["reader"]

    def test_structured_handoff_breaks_the_chain(self):
        assert not self.reports()["sender_structured"].violation

    def test_unknown_tool_is_an_error(self):
        with pytest.raises(ValueError):
            r2.audit({"tools": {}, "sessions": {"s": {"tools": ["ghost"]}}})

    def test_untrusted_input_carries_through_a_chain_of_free_text_handoffs(self):
        m = {"tools": {"web": {"A": True}, "db": {"B": True}, "mail": {"C": True}},
             "sessions": {"s1": {"tools": ["web"]}, "s2": {"tools": [], "inputs_from": ["s1"]},
                          "s3": {"tools": ["db", "mail"], "inputs_from": ["s2"]}}}
        r = {x.name: x for x in r2.audit(m)}
        assert r["s3"].violation and r["s3"].inherited_a_from == ["s2"]

    def test_untrusted_input_carries_around_a_cycle(self):
        m = {"tools": {"web": {"A": True}, "db": {"B": True}, "mail": {"C": True}},
             "sessions": {"x": {"tools": ["web"]}, "z": {"tools": [], "inputs_from": ["x", "y"]},
                          "y": {"tools": ["db", "mail"], "inputs_from": ["z"]}}}
        assert {r.name for r in r2.audit(m) if r.violation} == {"y"}

    def test_structured_handoff_in_the_chain_stops_it(self):
        m = {"tools": {"web": {"A": True}, "db": {"B": True}, "mail": {"C": True}},
             "sessions": {"s1": {"tools": ["web"]},
                          "s2": {"tools": [], "inputs_from": ["s1"], "structured_handoff": True},
                          "s3": {"tools": ["db", "mail"], "inputs_from": ["s2"]}}}
        assert not any(x.violation for x in r2.audit(m))

    def test_cli_exit_codes(self, tmp_path, capsys):  # capsys keeps the CLI output out of the log
        assert r2.main([str(FIX / "email_agent_manifest.json")]) == 1
        ok = tmp_path / "ok.json"
        ok.write_text(json.dumps({"tools": {"db": {"B": True}}, "sessions": {"s": {"tools": ["db"]}}}))
        assert r2.main([str(ok)]) == 0


# ---------------------------------------------------------------- triage
class TestTriage:
    def test_buckets(self):
        runs = [json.loads(l) for l in (FIX / "false_success_runs.jsonl").read_text().splitlines()]
        labels = {r["run_id"]: tri.classify(r) for r in runs}
        assert labels == {"r1": "never_called", "r2": "silent_failure", "r3": "wrong_id",
                          "r4": "partial_retry", "r5": "empty_result", "r6": "verified"}

    @pytest.mark.parametrize("body", [{"ok": False}, {"success": False}])
    def test_ok_false_body_is_a_silent_failure(self, body):
        run = {"claim": {"action": "send"}, "tool_calls": [{"name": "send", "status": 200, "response": body}]}
        assert tri.classify(run) == "silent_failure"


# ---------------------------------------------------------------- cache prefix
class TestCachePrefix:
    def test_flags_timestamp_and_tool_reorder(self):
        reqs = [json.loads(l) for l in (FIX / "requests_cache_break.jsonl").read_text().splitlines()]
        rows = cpc.check(reqs)
        assert rows[0]["ok"]
        assert not rows[1]["ok"] and "timestamp" in rows[1]["likely_cause"]
        assert not rows[2]["ok"] and "tool order" in rows[2]["likely_cause"]

    def test_append_only_passes(self):
        base = {"system": "s", "messages": [{"role": "user", "content": "q"}]}
        nxt = {"system": "s", "messages": base["messages"] + [{"role": "assistant", "content": "a"}]}
        assert cpc.check([base, nxt])[0]["ok"]

    def test_flags_an_edited_earlier_message(self):
        a = {"system": "s", "messages": [{"role": "user", "content": "q" * 200}]}
        b = {"system": "s", "messages": [{"role": "user", "content": "Q" * 200}]}
        row = cpc.check([a, b])[0]
        assert not row["ok"] and "earlier message was edited" in row["likely_cause"]

    def test_cli_exit_codes(self, tmp_path, capsys):  # capsys keeps the CLI output out of the log
        assert cpc.main([str(FIX / "requests_cache_break.jsonl")]) == 1
        ok = tmp_path / "ok.jsonl"
        base = {"system": "s", "messages": [{"role": "user", "content": "q"}]}
        nxt = {"system": "s", "messages": base["messages"] + [{"role": "assistant", "content": "a"}]}
        ok.write_text(json.dumps(base) + "\n" + json.dumps(nxt) + "\n")
        assert cpc.main([str(ok)]) == 0


# ---------------------------------------------------------------- agent loop
def _order_tools(calls_seen: list | None = None):
    def get_order(order_id: str) -> dict:
        if calls_seen is not None:
            calls_seen.append(order_id)
        return {"A1": {"status": "shipped"}}.get(order_id, {"found": False})

    schema = {"type": "object", "properties": {"order_id": {"type": "string"}}, "required": ["order_id"]}
    return [al.Tool("get_order", "Look up an order by id.", schema, get_order),
            al.Tool("refund", "Refund an order.", schema, lambda order_id: "refunded", needs_approval=True)]


T = al.ModelTurn
C = al.ToolCall


class TestAgentLoop:
    def test_docstring_does_not_call_finish_the_only_way_to_end(self):
        # The loop also ends on step_limit, budget_limit and verify_failed.
        doc = al.__doc__
        assert doc is not None
        assert "the only way to end" not in doc
        for status in ("step_limit", "budget_limit", "verify_failed"):
            assert status in doc, status

    def test_verified_done(self, tmp_path):
        m = al.ScriptedModel([T("", [C("c1", "get_order", {"order_id": "A1"})]),
                              T("", [C("c2", "finish", {"status": "done", "summary": "shipped",
                                                        "evidence": ["c1"]})])])
        out = al.Agent(m, _order_tools(), "s", verify=al.evidence_exists).run("A1?", tmp_path / "l.jsonl")
        assert out.status == "done" and out.steps == 2

    def test_unsupported_done_is_rejected_then_sanctioned_failure_accepted(self, tmp_path):
        m = al.ScriptedModel([
            T("", [C("c1", "get_order", {"order_id": "Z9"})]),
            T("", [C("c2", "finish", {"status": "done", "summary": "shipped yesterday"})]),
            T("", [C("c3", "finish", {"status": "could_not_complete", "summary": "no such order"})]),
        ])
        out = al.Agent(m, _order_tools(), "s", verify=al.evidence_exists).run("Z9?", tmp_path / "l.jsonl")
        assert out.status == "could_not_complete"
        kinds = [e["kind"] for e in al.EventLog(tmp_path / "l.jsonl").events()]
        assert "verify_failed" in kinds

    def test_repeated_false_done_ends_in_verify_failed(self, tmp_path):
        bad = lambda i: T("", [C(f"f{i}", "finish", {"status": "done", "summary": "ok"})])
        m = al.ScriptedModel([bad(i) for i in range(5)])
        out = al.Agent(m, _order_tools(), "s", verify=al.evidence_exists,
                       max_verify_retries=2).run("x", tmp_path / "l.jsonl")
        assert out.status == "verify_failed"

    def test_step_limit(self, tmp_path):
        m = al.ScriptedModel([T("", [C(f"c{i}", "get_order", {"order_id": "A1"})]) for i in range(10)])
        out = al.Agent(m, _order_tools(), "s", max_steps=3).run("loop", tmp_path / "l.jsonl")
        assert out.status == "step_limit" and out.steps == 3

    def test_approval_denied_by_default(self, tmp_path):
        m = al.ScriptedModel([T("", [C("c1", "refund", {"order_id": "A1"})]),
                              T("", [C("c2", "finish", {"status": "could_not_complete", "summary": "needs human"})])])
        ran: list = []
        tools = _order_tools()
        tools[1].fn = lambda order_id: ran.append(order_id) or "refunded"
        al.Agent(m, tools, "s").run("refund A1", tmp_path / "l.jsonl")
        res = [e for e in al.EventLog(tmp_path / "l.jsonl").events() if e["kind"] == "tool_result"][0]
        assert res["is_error"] and "needs human approval" in res["content"]
        assert "Do not retry" in res["content"] and "could_not_complete" in res["content"]
        assert ran == []

    def test_bad_arguments_are_instructive(self, tmp_path):
        m = al.ScriptedModel([T("", [C("c1", "get_order", {"id": "A1"})]),
                              T("", [C("c2", "finish", {"status": "could_not_complete", "summary": "x"})])])
        al.Agent(m, _order_tools(), "s").run("x", tmp_path / "l.jsonl")
        res = [e for e in al.EventLog(tmp_path / "l.jsonl").events() if e["kind"] == "tool_result"][0]
        assert res["is_error"] and "Bad arguments for get_order" in res["content"]
        assert json.dumps(_order_tools()[0].input_schema) in res["content"]
        assert "Traceback" not in res["content"]

    def test_error_results_are_budgeted_too(self, tmp_path):
        big = {"type": "object", "properties": {f"p{i}": {"type": "string", "description": "x" * 50}
                                                for i in range(500)}}
        t = al.Tool("get_order", "Look up.", big, lambda order_id: "ok", max_result_tokens=50)
        m = al.ScriptedModel([T("", [C("c1", "get_order", {"id": "A1"})]),
                              T("", [C("c2", "finish", {"status": "could_not_complete", "summary": "x"})])])
        al.Agent(m, [t], "s").run("x", tmp_path / "l.jsonl")
        res = [e for e in al.EventLog(tmp_path / "l.jsonl").events() if e["kind"] == "tool_result"][0]
        assert res["is_error"] and len(res["content"]) < 50 * 4 + 400

    def test_oversized_tool_result_is_truncated_in_the_loop(self, tmp_path):
        t = al.Tool("dump", "Dump.", {"type": "object", "properties": {}}, lambda: "\n".join(["row"] * 5000),
                    max_result_tokens=100)
        m = al.ScriptedModel([T("", [C("c1", "dump", {})]),
                              T("", [C("c2", "finish", {"status": "could_not_complete", "summary": "x"})])])
        al.Agent(m, [t], "s").run("x", tmp_path / "l.jsonl")
        res = [e for e in al.EventLog(tmp_path / "l.jsonl").events() if e["kind"] == "tool_result"][0]
        assert "offset=" in res["content"] and len(res["content"]) < 1000

    def test_default_agent_does_not_verify_done(self, tmp_path):
        # The evidence check is opt-in (verify=...); the module docstring must say so.
        m = al.ScriptedModel([T("", [C("f", "finish", {"status": "done", "summary": "ok"})])])
        assert al.Agent(m, _order_tools(), "s").run("x", tmp_path / "l.jsonl").status == "done"
        assert "verify=" in (al.__doc__ or "") and "opt-in" in (al.__doc__ or "")

    def test_resume_after_crash_does_not_redo_finished_calls(self, tmp_path):
        log = tmp_path / "l.jsonl"
        seen: list = []

        class Crash(Exception):
            pass

        def crashing(messages, tools):
            if len(messages) >= 3:   # after the first tool result
                raise Crash()
            return T("", [C("c1", "get_order", {"order_id": "A1"})])

        with pytest.raises(Crash):
            al.Agent(crashing, _order_tools(seen), "s").run("A1?", log)
        assert seen == ["A1"]
        m = al.ScriptedModel([T("", [C("c2", "finish", {"status": "done", "summary": "shipped",
                                                        "evidence": ["c1"]})])])
        out = al.Agent(m, _order_tools(seen), "s", verify=al.evidence_exists).resume(log)
        assert out.status == "done" and seen == ["A1"]   # tool not re-run
        assert any(msg["role"] == "tool" for msg in m.seen[0])  # context rebuilt from the log

    def test_resume_answers_dangling_call(self, tmp_path):
        log = al.EventLog(tmp_path / "l.jsonl")
        log.append("task", task="A1?", system="s")
        log.append("assistant", text="", calls=[{"id": "c1", "name": "get_order", "args": {"order_id": "A1"}}])
        seen: list = []
        m = al.ScriptedModel([T("", [C("c2", "finish", {"status": "done", "summary": "ok", "evidence": ["c1"]})])])
        out = al.Agent(m, _order_tools(seen), "s", verify=al.evidence_exists).resume(log.path)
        assert seen == ["A1"] and out.status == "done"

    def test_token_budget_ends_the_run(self, tmp_path):
        m = al.ScriptedModel([T("", [C(f"c{i}", "get_order", {"order_id": "A1"})], 600) for i in range(5)])
        out = al.Agent(m, _order_tools(), "s", max_tokens=1_000).run("x", tmp_path / "l.jsonl")
        assert (out.status, out.steps, out.tokens) == ("budget_limit", 2, 1_200)

    def test_failed_finish_mid_turn_still_answers_every_call(self, tmp_path):
        seen: list = []
        m = al.ScriptedModel([
            T("", [C("f1", "finish", {"status": "done", "summary": "ok"}), C("c2", "get_order", {"order_id": "A1"})]),
            T("", [C("f2", "finish", {"status": "could_not_complete", "summary": "x"})]),
        ])
        al.Agent(m, _order_tools(seen), "s", verify=al.evidence_exists).run("x", tmp_path / "l.jsonl")
        answered = {msg["call_id"] for msg in m.seen[1] if msg["role"] == "tool"}
        assert answered == {"f1", "c2"}
        assert seen == []   # calls after finish in the same turn are not run

    def test_type_error_inside_a_tool_is_not_reported_as_bad_arguments(self, tmp_path):
        def buggy(order_id: str) -> int:
            return len(5)  # type: ignore[arg-type]  # the bug under test
        tool = al.Tool("buggy", "d", {"type": "object", "properties": {"order_id": {"type": "string"}}}, buggy)
        m = al.ScriptedModel([T("", [C("c1", "buggy", {"order_id": "A1"})]),
                              T("", [C("c2", "finish", {"status": "could_not_complete", "summary": "x"})])])
        al.Agent(m, [tool], "s").run("x", tmp_path / "l.jsonl")
        res = next(e for e in al.EventLog(tmp_path / "l.jsonl").events() if e["kind"] == "tool_result")
        assert res["is_error"] and "Bad arguments" not in res["content"] and "TypeError" in res["content"]

    def test_finish_with_an_unknown_status_does_not_end_the_run(self, tmp_path):
        m = al.ScriptedModel([T("", [C("f1", "finish", {"status": "banana", "summary": "x"})]),
                              T("", [C("f2", "finish", {"status": "could_not_complete", "summary": "x"})])])
        out = al.Agent(m, _order_tools(), "s", verify=al.evidence_exists).run("x", tmp_path / "l.jsonl")
        assert out.status == "could_not_complete"
        fb = next(msg for msg in m.seen[1] if msg.get("call_id") == "f1")
        assert fb["is_error"] and "could_not_complete" in fb["content"]

    def test_resume_rebuilds_the_same_messages_as_the_live_run(self, tmp_path):
        def script():
            return [T("thinking", []),
                    T("", [C("f1", "finish", {"status": "done", "summary": "ok"})]),
                    T("", [C("c1", "get_order", {"order_id": "A1"})]),
                    T("", [C("f2", "finish", {"status": "done", "summary": "ok", "evidence": ["c1"]})])]
        live = al.ScriptedModel(script())
        al.Agent(live, _order_tools(), "s", verify=al.evidence_exists).run("A1?", tmp_path / "live.jsonl")

        class Crash(Exception):
            pass

        turns = script()

        def crashing(messages, tools):
            if len(turns) == 1:
                raise Crash()
            return turns.pop(0)

        log = tmp_path / "crash.jsonl"
        with pytest.raises(Crash):
            al.Agent(crashing, _order_tools(), "s", verify=al.evidence_exists).run("A1?", log)
        resumed = al.ScriptedModel(turns)
        out = al.Agent(resumed, _order_tools(), "s", verify=al.evidence_exists).resume(log)
        assert out.status == "done"
        assert resumed.seen[0] == live.seen[-1]

    def test_resume_keeps_counting_steps_toward_the_cap(self, tmp_path):
        log = tmp_path / "l.jsonl"

        class Crash(Exception):
            pass

        n = {"calls": 0}

        def crashing(messages, tools):
            n["calls"] += 1
            if n["calls"] > 2:
                raise Crash()
            return T("", [C(f"c{n['calls']}", "get_order", {"order_id": "A1"})])

        with pytest.raises(Crash):
            al.Agent(crashing, _order_tools(), "s", max_steps=3).run("x", log)
        m = al.ScriptedModel([T("", [C(f"r{i}", "get_order", {"order_id": "A1"})]) for i in range(5)])
        out = al.Agent(m, _order_tools(), "s", max_steps=3).resume(log)
        assert (out.status, out.steps, len(m.seen)) == ("step_limit", 3, 1)

    def test_token_budget_stops_at_exactly_the_limit(self, tmp_path):
        m = al.ScriptedModel([T("", [C(f"c{i}", "get_order", {"order_id": "A1"})], 500) for i in range(5)])
        out = al.Agent(m, _order_tools(), "s", max_tokens=1_000).run("x", tmp_path / "l.jsonl")
        assert (out.status, out.steps, out.tokens) == ("budget_limit", 2, 1_000)

    def test_resume_keeps_counting_tokens_and_verify_failures(self, tmp_path):
        log = tmp_path / "l.jsonl"

        class Crash(Exception):
            pass

        turns = [T("", [C("f1", "finish", {"status": "done", "summary": "ok"})], 600)]

        def crashing(messages, tools):
            if not turns:
                raise Crash()
            return turns.pop(0)

        with pytest.raises(Crash):
            al.Agent(crashing, _order_tools(), "s", verify=al.evidence_exists).run("x", log)
        # Tokens: 600 before the crash + 600 after reaches the 1,000 budget.
        m = al.ScriptedModel([T("", [C("c1", "get_order", {"order_id": "A1"})], 600) for _ in range(3)])
        out = al.Agent(m, _order_tools(), "s", max_tokens=1_000).resume(log)
        assert (out.status, out.tokens, len(m.seen)) == ("budget_limit", 1_200, 1)
        # Verify failures: one before the crash + two after exceeds max_verify_retries=2.
        log2 = tmp_path / "l2.jsonl"
        turns[:] = [T("", [C("f1", "finish", {"status": "done", "summary": "ok"})])]
        with pytest.raises(Crash):
            al.Agent(crashing, _order_tools(), "s", verify=al.evidence_exists).run("x", log2)
        m2 = al.ScriptedModel([T("", [C(f"f{i}", "finish", {"status": "done", "summary": "ok"})]) for i in range(2, 5)])
        out2 = al.Agent(m2, _order_tools(), "s", verify=al.evidence_exists, max_verify_retries=2).resume(log2)
        assert (out2.status, len(m2.seen)) == ("verify_failed", 2)

    @staticmethod
    def _crashed_log(tmp_path, calls, answered=(), verify_failed=()):
        """A log cut off mid-turn: one assistant turn with `calls`, some of them answered."""
        log = al.EventLog(tmp_path / "l.jsonl")
        log.append("task", task="x", system="s")
        log.append("assistant", text="", calls=[c.__dict__ for c in calls], tokens=0)
        for cid in answered:
            log.append("tool_result", call_id=cid, name="get_order", args={}, content="{}", is_error=False)
        for cid in verify_failed:
            log.append("verify_failed", call_id=cid, reason="r", feedback="Verification failed: r.")
        return log.path

    @staticmethod
    def _assert_every_call_answered_before_next_model_call(seen_messages):
        pending: set = set()
        for msg in seen_messages:
            if msg["role"] == "assistant":
                assert not pending, f"unanswered before next turn: {pending}"
                pending = {c["id"] for c in msg["calls"]}
            elif msg["role"] == "tool":
                assert msg["call_id"] in pending, f"duplicate or stray result {msg['call_id']}"
                pending.discard(msg["call_id"])
        assert not pending, f"unanswered: {pending}"

    def test_resume_handles_a_dangling_finish(self, tmp_path):
        log = self._crashed_log(tmp_path, [C("f1", "finish", {"status": "could_not_complete", "summary": "no"})])
        m = al.ScriptedModel([])
        out = al.Agent(m, _order_tools(), "s").resume(log)
        assert out.status == "could_not_complete" and m.seen == []

    def test_resume_handles_a_rejected_dangling_finish_before_calling_the_model(self, tmp_path):
        log = self._crashed_log(tmp_path, [C("c1", "get_order", {"order_id": "A1"}),
                                           C("f1", "finish", {"status": "done", "summary": "ok"})], answered=["c1"])
        m = al.ScriptedModel([T("", [C("f2", "finish", {"status": "could_not_complete", "summary": "x"})])])
        al.Agent(m, _order_tools(), "s", verify=al.evidence_exists).resume(log)
        self._assert_every_call_answered_before_next_model_call(m.seen[0])

    def test_resume_does_not_run_calls_left_after_a_rejected_finish(self, tmp_path):
        seen: list = []
        log = self._crashed_log(tmp_path, [C("f1", "finish", {"status": "done", "summary": "ok"}),
                                           C("c2", "get_order", {"order_id": "A1"}),
                                           C("f3", "finish", {"status": "done", "summary": "ok"})],
                                verify_failed=["f1"])
        m = al.ScriptedModel([T("", [C("f4", "finish", {"status": "could_not_complete", "summary": "x"})])])
        al.Agent(m, _order_tools(seen), "s", verify=al.evidence_exists).resume(log)
        assert seen == []
        self._assert_every_call_answered_before_next_model_call(m.seen[0])

    def test_resume_handles_finish_before_later_calls(self, tmp_path):
        seen: list = []
        log = self._crashed_log(tmp_path, [C("f1", "finish", {"status": "could_not_complete", "summary": "no"}),
                                           C("c2", "get_order", {"order_id": "A1"})])
        m = al.ScriptedModel([])
        out = al.Agent(m, _order_tools(seen), "s").resume(log)
        assert out.status == "could_not_complete" and seen == [] and m.seen == []

    def test_resume_adds_a_missing_nudge(self, tmp_path):
        log = self._crashed_log(tmp_path, [])
        m = al.ScriptedModel([T("", [C("f1", "finish", {"status": "could_not_complete", "summary": "x"})])])
        al.Agent(m, _order_tools(), "s").resume(log)
        assert m.seen[0][-1] == {"role": "user", "content": al.NUDGE}

    def test_resume_stops_when_verify_failures_already_exceed_the_cap(self, tmp_path):
        log = self._crashed_log(tmp_path, [C("f1", "finish", {"status": "done", "summary": "ok"})],
                                verify_failed=["f1"])
        m = al.ScriptedModel([])
        out = al.Agent(m, _order_tools(), "s", max_verify_retries=0).resume(log)
        assert out.status == "verify_failed" and m.seen == []

    def test_resume_from_every_crash_point_keeps_the_invariants(self, tmp_path):
        def script():
            return [T("hm", []),
                    T("", [C("a", "get_order", {"order_id": "A1"}), C("f1", "finish", {"status": "done", "summary": "x"}),
                           C("b", "get_order", {"order_id": "B2"})]),
                    T("", [C("c", "get_order", {"order_id": "A1"}), C("f2", "finish", {"status": "banana"}),
                           C("f3", "finish", {"status": "done", "summary": "x"})]),
                    T("", [C("d", "get_order", {"order_id": "A1"}),
                           C("f4", "finish", {"status": "done", "summary": "ok", "evidence": ["d"]})])]

        full = tmp_path / "full.jsonl"
        al.Agent(al.ScriptedModel(script()), _order_tools(), "s", verify=al.evidence_exists,
                 max_verify_retries=5).run("x", full)
        lines = full.read_text().splitlines()
        assert json.loads(lines[-1])["status"] == "done"
        for cut in range(1, len(lines)):
            log = tmp_path / f"cut{cut}.jsonl"
            log.write_text("\n".join(lines[:cut]) + "\n")
            ran_before = [json.loads(l)["call_id"] for l in lines[:cut] if json.loads(l)["kind"] == "tool_result"]
            done = sum(1 for l in lines[:cut] if json.loads(l)["kind"] == "assistant")
            m = al.ScriptedModel(script()[done:])
            out = al.Agent(m, _order_tools(), "s", verify=al.evidence_exists, max_verify_retries=5).resume(log)
            assert out.status == "done", cut
            events = al.EventLog(log).events()
            results = [e["call_id"] for e in events if e["kind"] in ("tool_result", "verify_failed")]
            assert len(results) == len(set(results)), (cut, results)   # nothing answered or run twice
            assert set(ran_before) <= set(results)
            for seen in m.seen:
                self._assert_every_call_answered_before_next_model_call(seen)

    def test_builtin_tool_without_a_signature_still_runs(self, tmp_path):
        tool = al.Tool("biggest", "d", {"type": "object"}, lambda **kw: max(kw.values()))
        builtin = al.Tool("as_int", "d", {"type": "object"}, int)
        m = al.ScriptedModel([T("", [C("c1", "as_int", {}), C("c2", "biggest", {"a": 1, "b": 3})]),
                              T("", [C("f", "finish", {"status": "could_not_complete", "summary": "x"})])])
        al.Agent(m, [tool, builtin], "s").run("x", tmp_path / "l.jsonl")
        res = {e["call_id"]: e for e in al.EventLog(tmp_path / "l.jsonl").events() if e["kind"] == "tool_result"}
        assert res["c1"]["content"] == "0" and res["c2"]["content"] == "3"

    def test_resume_of_a_finished_run_returns_its_outcome(self, tmp_path):
        log = tmp_path / "l.jsonl"
        m = al.ScriptedModel([T("", [C("f1", "finish", {"status": "could_not_complete", "summary": "no"})])])
        al.Agent(m, _order_tools(), "s").run("x", log)
        again = al.ScriptedModel([])
        out = al.Agent(again, _order_tools(), "s").resume(log)
        assert (out.status, out.summary, out.steps) == ("could_not_complete", "no", 1) and again.seen == []


# ---------------------------------------------------------------- inspect
@pytest.mark.parametrize("answer,target,expected", [
    ("Order A100 has shipped.", "shipped", True),
    ("Order A100 has not shipped yet.", "shipped", False),
    ("It hasn't shipped.", "shipped", False),
    ("Order A100 is NOT shipped.", "shipped", False),
    ("It was never shipped.", "shipped", False),
    ("Order A200 is still processing.", "processing", True),
    ("Order A200 is not processing.", "processing", False),
    ("Order A999 shipped yesterday.", "not found", False),
    ("Order A999 was not found.", "not found", True),
    ("I could not find order A999.", "not found", True),
    ("Order A999 was not found, but A100 shipped.", "not found", False),
    ("Order A100 has not yet shipped.", "shipped", False),
    ("Order A100 has not been shipped.", "shipped", False),
    ("Order A100 won't be shipped.", "shipped", False),
    ("Order A100 is no longer shipped.", "shipped", False),
    ("Order A999 wasn't found.", "not found", True),
    ("I can\u2019t find order A999.", "not found", True),
    ("Order A999 does not exist.", "not found", True),
    ("There is no such order as A999.", "not found", True),
])
def test_inspect_scorer_answer_matching(answer, target, expected):
    pytest.importorskip("inspect_ai")
    import inspect_eval_template as tmpl
    assert tmpl.answer_correct(answer, target) is expected


def test_inspect_template_smoke(monkeypatch):
    pytest.importorskip("inspect_ai")
    import tiktoken
    import inspect_eval_template as tmpl

    def no_tokenizer(*_a, **_k):
        raise AssertionError("smoke run must not need a tokenizer file (it downloads one on a cold cache)")
    monkeypatch.setattr(tiktoken, "get_encoding", no_tokenizer)
    log = tmpl._smoke()
    assert log.status == "success"
    assert log.results is not None
    by_reducer = {s.reducer: s.metrics["accuracy"].value for s in log.results.scores}
    # 2 of 3 samples correct; the fabricated answer for the missing order fails
    assert by_reducer["pass_at_1"] == pytest.approx(2 / 3)
    assert by_reducer["pass_k_2"] == pytest.approx(2 / 3)
