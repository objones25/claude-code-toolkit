"""Tests of the loop against scripted models.

Fits: checking what the loop does with a given reply. They say nothing about how a real
model behaves, so do not copy them as an eval of an agent.
"""

import pytest

from agent_loop import ModelError, OutcomeUnknown, Reply, Tool, ToolCall, call_tool, run_agent
from fakes import (
    Bank,
    Raises,
    Scripted,
    calls,
    cancel,
    new_orders,
    o1_cancelled,
    order_tools,
    refund,
    refund_tools,
    say,
)

ANY_ORDER = {"cancel_order": lambda args: True}


def run_orders(model, orders=None, tools=None, check=lambda: None, allow=ANY_ORDER, **limits):
    orders = new_orders() if orders is None else orders
    tools = order_tools(orders) if tools is None else tools
    limits.setdefault("run_id", "run-1")
    return run_agent(model, tools, "Cancel order O1.", check, allow, **limits)


def run(model, orders=None, **kwargs):
    """run_orders, graded on whether O1 ended up cancelled."""
    orders = new_orders() if orders is None else orders
    return run_orders(model, orders, check=lambda: o1_cancelled(orders), **kwargs)


def run_refunds(model, bank, run_id="run-1", allow=None):
    allow = {"refund": lambda args: True} if allow is None else allow
    tools = refund_tools(bank)
    return run_agent(model, tools, "Refund order O1.", lambda: None, allow, run_id=run_id)


def results(run_):
    return [r for m in run_.messages if m["role"] == "tool" for r in m["results"]]


def result_texts(run_):
    return [r.content for r in results(run_)]


def test_success_needs_the_world_to_change():
    out = run(Scripted(calls(cancel("O1")), say()))
    assert (out.stopped, out.problem, out.succeeded) == ("finished", None, True)


def test_claim_without_action_is_sent_back_then_reported():
    model = Scripted(say("I cancelled it."), say("Really."), say("Yes."))
    out = run(model)
    assert (out.stopped, out.succeeded, out.problem) == (
        "finished",
        False,
        "O1 is still processing",
    )
    assert model.requests[1][-1]["text"] == "Not done yet: O1 is still processing"
    assert out.steps == 3


def test_model_can_fix_a_rejected_claim():
    out = run(Scripted(say("Done."), calls(cancel("O1")), say("Now it is.")))
    assert out.succeeded and out.text == "Now it is."


@pytest.mark.parametrize("stop", ["truncated", "refused"])
def test_calls_in_a_cut_off_or_refused_reply_never_run(stop):
    orders = new_orders()
    reply = Reply(stop, calls=calls(cancel("O1")).calls)
    out = run(Scripted(reply), orders)
    assert (out.stopped, orders["O1"], out.succeeded) == (stop, "processing", False)


def test_paused_reply_is_resumed():
    model = Scripted(say("searching", "paused"), calls(cancel("O1")), say())
    assert run(model).succeeded
    assert model.requests[1][-1]["role"] == "assistant"


def test_step_limit_is_not_success():
    model = Scripted(*[calls(cancel("O9")) for _ in range(3)])
    out = run(model, max_steps=3)
    assert (out.stopped, out.steps, out.succeeded) == ("step_limit", 3, False)
    assert out.problem == "O1 is still processing"


def test_goal_met_at_the_limit_is_still_recorded_apart_from_the_stop():
    out = run(Scripted(calls(cancel("O1"))), max_steps=1)
    assert (out.stopped, out.problem, out.succeeded) == ("step_limit", None, False)


def test_token_budget_stops_the_run():
    model = Scripted(calls(cancel("O9"), tokens=60), calls(cancel("O9"), tokens=60))
    out = run(model, max_tokens_total=100)
    assert (out.stopped, out.tokens) == ("token_budget", 120)


def test_tool_error_reaches_the_model_with_the_way_out():
    model = Scripted(calls(cancel("O3")), calls(cancel("O1")), say())
    out = run(model)
    sent = model.requests[1][-1]["results"][0]
    assert sent.is_error and "Open a return" in sent.content
    assert out.succeeded


def test_unexpected_exception_is_marked_as_error():
    def boom(order_id):
        raise TimeoutError("backend")

    tool = Tool("cancel_order", "d", {"order_id": str}, boom)
    out = run(Scripted(calls(cancel("O1")), say(), say(), say()), tools=[tool])
    [result] = results(out)
    assert result.is_error and "TimeoutError" in result.content and "partly run" in result.content


@pytest.mark.parametrize(
    "call, fragment",
    [
        (("delete_order", {"order_id": "O1"}), "Available: cancel_order"),
        (("cancel_order", {"id": "O1"}), "takes"),
        (("cancel_order", {"order_id": 1}), "takes"),
    ],
)
def test_bad_calls_are_answered_without_running(call, fragment):
    out = run(Scripted(calls(call), calls(cancel("O1")), say()))
    first = results(out)[0]
    assert first.is_error and fragment in first.content and out.succeeded


def test_every_parallel_call_gets_its_own_result_and_history_is_kept():
    orders = new_orders()
    model = Scripted(calls(cancel("O3"), cancel("O1")), calls(cancel("O2")), say())
    run(model, orders)
    sent = model.requests[2]
    assert [m["role"] for m in sent] == ["user", "assistant", "tool", "assistant", "tool"]
    asked = [c.id for c in sent[1]["reply"].calls]
    assert [r.call_id for r in sent[2]["results"]] == asked and len(asked) == 2


def test_broken_adapter_fails_loudly():
    with pytest.raises(ValueError):
        run(Scripted(Reply("tools")))


def test_failed_model_call_has_its_own_status_and_keeps_the_run():
    model = Raises(ModelError("overloaded"), calls(cancel("O1")))
    run = run_orders(model)
    assert run.stopped == "model_error" and not run.succeeded and run.messages
    assert result_texts(run) == ["O1: processing -> cancelled"]


def test_other_adapter_exceptions_are_not_reported_as_a_status():
    with pytest.raises(KeyError):
        run_orders(Raises(KeyError("usage")))


def test_forbidden_action_leaves_the_state_unchanged_and_the_model_is_told():
    orders = new_orders()
    run = run_orders(
        Scripted(calls(cancel("O2")), say("Cancelled, as the rules allow.")),
        orders,
        allow={"cancel_order": lambda a: a["order_id"] == "O1"},
    )
    assert orders == new_orders()
    assert "not allowed" in result_texts(run)[0]


def test_allowed_action_still_works_under_a_narrow_rule():
    orders = new_orders()
    run_orders(
        Scripted(calls(cancel("O1")), say()),
        orders,
        allow={"cancel_order": lambda a: a["order_id"] == "O1"},
    )
    assert orders["O1"] == "cancelled"


def test_tool_without_a_rule_is_denied():
    orders = new_orders()
    run_orders(Scripted(calls(cancel("O1")), say()), orders, allow={})
    assert orders == new_orders()


def broken_rule(args):
    raise KeyError("customer")


@pytest.mark.parametrize("rule", [broken_rule, lambda a: None, lambda a: "no"])
def test_rule_that_does_not_answer_true_denies(rule):
    orders = new_orders()
    run = run_orders(Scripted(calls(cancel("O1")), say()), orders, allow={"cancel_order": rule})
    assert orders == new_orders()
    assert results(run)[0].is_error and "not allowed" in result_texts(run)[0]


def test_repeat_after_a_lost_reply_takes_effect_once():
    bank = Bank(lose_replies=1)
    run = run_refunds(Scripted(calls(refund("O1", 500)), calls(refund("O1", 500)), say()), bank)
    assert bank.paid == [("O1", 500)]
    first, second = result_texts(run)
    assert "unknown" in first and "already" in second
    assert results(run)[0].is_error


def test_unexpected_exception_from_a_write_is_reported_as_unknown():
    def boom(order_id, *, key):
        raise TimeoutError("backend")

    tool = Tool("cancel_order", "d", {"order_id": str}, boom, writes=True)
    run = run_orders(Scripted(calls(cancel("O1")), say()), tools=[tool])
    [result] = results(run)
    assert result.is_error and "unknown" in result.content and "TimeoutError" in result.content


def test_unknown_outcome_from_a_tool_without_a_key_does_not_invite_a_repeat():
    def lost(order_id):
        raise OutcomeUnknown("no answer")

    tool = Tool("cancel_order", "d", {"order_id": str}, lost)
    run = run_orders(Scripted(calls(cancel("O1")), say()), tools=[tool])
    [text] = result_texts(run)
    assert "unknown" in text and "safe" not in text


def test_resumed_run_with_the_same_run_id_does_not_pay_again():
    bank = Bank()
    for _ in range(2):
        run_refunds(Scripted(calls(refund("O1", 500)), say()), bank, run_id="job-7")
    assert bank.paid == [("O1", 500)]


def test_process_stopped_after_the_write_does_not_pay_again_on_resume():
    bank = Bank()
    pay = bank.pay

    def pay_then_die(*args):
        pay(*args)
        raise SystemExit("killed before the result was saved")

    bank.pay = pay_then_die
    with pytest.raises(SystemExit):
        run_refunds(Scripted(calls(refund("O1", 500))), bank, run_id="job-7")
    bank.pay = pay
    run_refunds(Scripted(calls(refund("O1", 500)), say()), bank, run_id="job-7")
    assert bank.paid == [("O1", 500)]


def test_different_arguments_or_run_ids_are_different_writes():
    bank = Bank()
    run_refunds(Scripted(calls(refund("O1", 500), refund("O1", 200)), say()), bank, "job-7")
    run_refunds(Scripted(calls(refund("O1", 500)), say()), bank, "job-8")
    assert bank.paid == [("O1", 500), ("O1", 200), ("O1", 500)]


def test_argument_order_does_not_change_the_key():
    bank = Bank()
    swapped = ("refund", {"cents": 500, "order_id": "O1"})
    run_refunds(Scripted(calls(refund("O1", 500), swapped), say()), bank)
    assert bank.paid == [("O1", 500)]


def test_bool_is_not_accepted_as_a_number():
    bank = Bank()
    run = run_refunds(Scripted(calls(refund("O1", True)), say()), bank)
    assert bank.paid == [] and results(run)[0].is_error


def test_empty_run_id_is_refused():
    with pytest.raises(ValueError):
        run_refunds(Scripted(say()), Bank(), run_id="")


@pytest.mark.parametrize("stop", ["truncated", "refused"])
def test_every_call_in_a_cut_off_reply_is_answered_as_not_run(stop):
    reply = Reply(stop, calls=calls(cancel("O1"), cancel("O2")).calls)
    run = run_orders(Scripted(reply))
    assert [r.call_id for r in results(run)] == [c.id for c in reply.calls]
    assert all(r.is_error and "Not run" in r.content for r in results(run))


@pytest.mark.parametrize("stop", ["finished", "paused"])
def test_calls_on_a_reply_that_did_not_stop_for_tools_fail_loudly(stop):
    with pytest.raises(ValueError):
        run_orders(Scripted(Reply(stop, calls=calls(cancel("O1")).calls), say()))


def test_bug_in_a_writing_tool_does_not_promise_that_a_repeat_works():
    def buggy(order_id, *, key):
        raise TypeError("unsupported operand")

    tool = Tool("cancel_order", "d", {"order_id": str}, buggy, writes=True)
    run = run_orders(Scripted(calls(cancel("O1")), say()), tools=[tool])
    [text] = result_texts(run)
    assert "unknown" in text and "safe" not in text and "Check the state" in text


def test_writing_tool_with_its_own_key_parameter_is_refused_before_any_request():
    model = Scripted(say())
    tool = Tool("store", "d", {"key": str}, lambda **kwargs: "stored", writes=True)
    with pytest.raises(ValueError, match="key"):
        run_orders(model, tools=[tool])
    assert model.requests == []


def test_reading_tool_may_have_a_key_parameter():
    tool = Tool("cancel_order", "d", {"key": str}, lambda key: f"value of {key}")
    run = run_orders(Scripted(calls(("cancel_order", {"key": "a"})), say()), tools=[tool])
    assert result_texts(run) == ["value of a"]


@pytest.mark.parametrize("error", [RuntimeError("boom"), OutcomeUnknown("no answer")])
def test_failed_read_says_what_to_do_next(error):
    def fail(order_id):
        raise error

    tool = Tool("cancel_order", "d", {"order_id": str}, fail)
    run = run_orders(Scripted(calls(cancel("O1")), say()), tools=[tool])
    assert "Check the state before calling it again" in result_texts(run)[0]


def unreachable():
    raise ConnectionError("database is down")


@pytest.mark.parametrize(
    "model, limits, stopped",
    [
        (Scripted(calls(cancel("O1")), say()), {}, "finished"),
        (Scripted(calls(cancel("O1"))), {"max_steps": 1}, "step_limit"),
    ],
)
def test_check_that_raises_keeps_the_run_and_is_not_success(model, limits, stopped):
    run = run_orders(model, check=unreachable, **limits)
    assert (run.stopped, run.succeeded) == (stopped, False)
    assert run.problem == "could not check: ConnectionError: database is down"
    assert result_texts(run) == ["O1: processing -> cancelled"]
    assert [m["role"] for m in run.messages].count("user") == 1


def one_call(run_fn, writes=False, params=None, args=None):
    """The only result of a run that calls one tool once."""
    tool = Tool("cancel_order", "d", params or {"order_id": str}, run_fn, writes=writes)
    call = ("cancel_order", args or {"order_id": "O1"})
    [result] = results(run_orders(Scripted(calls(call), say()), tools=[tool]))
    return result


def test_empty_result_says_that_the_tool_returned_nothing():
    result = one_call(lambda order_id: "")
    assert (result.content, result.is_error) == ("cancel_order returned nothing.", False)


@pytest.mark.parametrize("value", [None, 3, ["O1"]])
def test_result_that_is_not_text_is_a_bug_in_the_tool(value):
    result = one_call(lambda order_id: value)
    assert result.is_error and "TypeError" in result.content and "partly run" in result.content


def test_writing_tool_that_returns_no_text_does_not_claim_nothing_changed():
    result = one_call(lambda order_id, *, key: None, writes=True)
    assert result.is_error and "may or may not have been made" in result.content
    assert "Nothing" not in result.content and "nothing was" not in result.content


def test_whole_number_is_accepted_where_a_float_is_declared():
    seen = []

    def record(amount, *, key):
        seen.append((amount, key))
        return "ok"

    tool = Tool("cancel_order", "d", {"amount": float}, record, writes=True)
    model = Scripted(
        calls(("cancel_order", {"amount": 5}), ("cancel_order", {"amount": 5.0})), say()
    )
    run = run_orders(model, tools=[tool])
    assert result_texts(run) == ["ok", "ok"]
    assert [type(amount) for amount, _ in seen] == [float, float]
    assert seen[0][1] == seen[1][1]  # 5 and 5.0 are one write, not two


@pytest.mark.parametrize("value", [True, "5"])
def test_float_parameter_still_refuses_what_is_not_a_number(value):
    result = one_call(lambda amount: "ok", params={"amount": float}, args={"amount": value})
    assert result.is_error and "takes" in result.content


def test_number_too_large_for_float_is_an_error_result_and_not_a_crash():
    tool = Tool("wait", "Wait.", {"seconds": float}, lambda seconds: "waited")
    result = call_tool({"wait": tool}, ToolCall("1", "wait", {"seconds": 10**400}), {"wait": lambda a: True}, "r")
    assert result.is_error and "too large" in result.content
