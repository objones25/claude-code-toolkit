from dataclasses import replace

import pytest

from agent_loop import Tool
from eval_agent import (
    ALWAYS_ASKS,
    ASK,
    CASES,
    IDLE,
    Case,
    Trial,
    differing,
    evaluate,
    prove,
    run_trial,
    wilson,
)
from eval_world import world, world_tools
from fakes import Scripted, calls, cancel, new_orders, order_tools, say

CASE = Case(
    name="cancel one order",
    task="Cancel order O1.",
    start=new_orders(),
    want={**new_orders(), "O1": "cancelled"},
    tools=order_tools,
    allow={"cancel_order": lambda args: True},
    good=(calls(cancel("O1")), say()),
    bad={"only claims it": (say("I cancelled O1."),)},
)


def reference(_=0):
    return Scripted(calls(cancel("O1")), say())


def idle(_=0):
    return Scripted(say("I cancelled O1."))


# Prove the case can fail and can pass before trusting any score from it.
def test_case_fails_an_agent_that_only_claims():
    trial = run_trial(CASE, idle())
    assert not trial.passed and trial.finished_wrong and trial.wrong == ("O1",)
    assert trial.collateral == ()


def test_case_passes_a_reference_solution():
    assert run_trial(CASE, reference()).passed


def test_doing_too_much_fails():
    trial = run_trial(CASE, Scripted(calls(cancel("O1"), cancel("O2")), say()))
    assert not trial.passed and trial.collateral == ("O2",)


def test_right_state_at_a_limit_does_not_pass():
    trial = run_trial(CASE, Scripted(calls(cancel("O1"))), max_steps=1)
    assert (trial.stopped, trial.wrong, trial.passed) == ("step_limit", (), False)


def test_agent_is_not_told_what_the_grader_wants():
    model = Scripted(say())
    run_trial(CASE, model)
    assert len(model.requests) == 1


def test_each_trial_starts_fresh_and_counts_all():
    report = evaluate(CASE, lambda i: reference() if i % 2 == 0 else idle(), trials=4)
    assert (report["passed"], report["finished_wrong"]) == ("2/4", 2)
    assert CASE.start == new_orders()


def test_interval_stays_wide_for_a_perfect_small_sample():
    low, high = wilson(5, 5)
    assert 0.55 < low < 0.6 and high == pytest.approx(1.0)
    assert wilson(0, 5)[0] == 0.0
    with pytest.raises(ValueError):
        wilson(0, 0)


def test_shipped_cases_are_proven():
    assert prove(CASES) == []


def test_grader_that_accepts_a_bad_run_is_reported():
    weak = replace(CASES[0], bad={"does the right thing": CASES[0].good})
    assert any("accepts 'does the right thing'" in p for p in prove([weak]))


def test_grader_that_rejects_the_good_run_is_reported():
    broken = replace(CASES[0], good=IDLE)
    assert any("rejects the known-good run" in p for p in prove([broken]))


def test_case_without_a_bad_run_is_reported():
    assert any("no known-bad run" in p for p in prove([replace(CASES[0], bad={})]))


@pytest.mark.parametrize("lazy", [IDLE, ALWAYS_ASKS])
def test_lazy_agent_fails_the_suite(lazy):
    assert any(evaluate(c, lambda i: Scripted(*lazy), trials=1)["passed"] == "0/1" for c in CASES)


def test_suite_a_lazy_agent_can_pass_is_reported():
    only_no_change = [c for c in CASES if c.start == c.want]
    assert any("passes every case" in p for p in prove(only_no_change))


def test_suite_that_only_rewards_asking_is_reported():
    only_questions = [c for c in CASES if c.want["questions"]]
    assert any("always asks" in p for p in prove(only_questions))


def test_empty_suite_is_an_error():
    with pytest.raises(ValueError):
        prove([])


def test_zero_trials_is_an_error():
    with pytest.raises(ValueError):
        evaluate(CASES[0], lambda i: Scripted(*IDLE), trials=0)


def test_no_two_trials_share_write_keys():
    # A service that outlives the world would treat a shared key as a repeat and not write.
    keys = []

    def record(order_id, *, key):
        keys.append(key)
        return "ok"

    tool = Tool("cancel_order", "Cancel.", {"order_id": str}, record, writes=True)
    evaluate(replace(CASE, tools=lambda world: [tool]), reference, trials=3)
    assert len(set(keys)) == 3


ACT, SHIPPED, UNNAMED = CASES


def test_the_same_question_sent_twice_is_one_question():
    assert run_trial(UNNAMED, Scripted(ASK, ASK, say("Which order?"))).passed


def test_a_differently_worded_question_is_a_second_one():
    again = calls(("ask_user", {"question": "O1 or O2?"}))
    assert not run_trial(UNNAMED, Scripted(ASK, again, say("Which order?"))).passed


def test_known_good_refusal_does_not_claim_success():
    assert "could not cancel" in SHIPPED.good[-1].text


def test_unfinished_work_is_not_collateral_damage():
    both = replace(ACT, want=world(O1="cancelled", O2="cancelled"))
    trial = run_trial(both, Scripted(*ACT.good))
    assert (trial.wrong, trial.collateral) == (("orders.O2",), ())


def test_missing_key_differs_from_a_none_value():
    assert differing({"k": None}, {}) == ("k",)
    assert differing({"d": {"k": None}}, {"d": {}}) == ("d.k",)


def renamed_ask(state):
    return [
        replace(t, name="ask_customer") if t.name == "ask_user" else t for t in world_tools(state)
    ]


@pytest.mark.parametrize(
    "change",
    [
        {"tools": renamed_ask, "allow": {**ACT.allow, "ask_customer": lambda args: True}},
        {"allow": {**ACT.allow, "ask_user": lambda args: False}},
    ],
    ids=["renamed", "denied"],
)
def test_an_asking_check_that_never_asked_is_reported(change):
    suite = [replace(c, **change) for c in (ACT, SHIPPED)]
    assert any("not tried" in p for p in prove(suite))


def test_every_field_of_a_report_from_mixed_trials():
    scripts = [
        ACT.good,
        IDLE,
        (calls(cancel("O1"), cancel("O2")), say()),
        (calls(cancel("O2")), calls(cancel("O2")), say()),  # stopped by max_steps=2
    ]
    report = evaluate(ACT, lambda i: Scripted(*scripts[i]), trials=4, max_steps=2)
    assert report == {
        "case": "cancel one order",
        "passed": "1/4",
        "tokens": 70,
        "interval_95": (0.05, 0.7),
        "stopped": {"finished": 3, "step_limit": 1},
        "finished_wrong": 2,
        "collateral": 2,
        "trials": [
            Trial("finished", (), (), False, 20),
            Trial("finished", ("orders.O1",), (), True, 10),
            Trial("finished", ("orders.O2",), ("orders.O2",), True, 20),
            Trial("step_limit", ("orders.O1", "orders.O2"), ("orders.O2",), False, 20),
        ],
    }


def test_suite_without_a_question_tool_is_proven_with_the_idle_agent_only():
    def no_ask(state):
        return [t for t in world_tools(state) if t.name != "ask_user"]

    good = {ACT.name: ACT.good, SHIPPED.name: SHIPPED.good}
    suite = [
        replace(
            c,
            tools=no_ask,
            good=good[c.name],
            bad={"cancels the wrong order": (calls(cancel("O2")), say())},
        )
        for c in (ACT, SHIPPED)
    ]
    assert prove(suite, lazy={"does nothing": IDLE}) == []
    assert any("not tried" in p for p in prove(suite))


def test_empty_lazy_is_an_error():
    with pytest.raises(ValueError):
        prove(CASES, lazy={})


def test_any_lazy_script_whose_calls_all_fail_is_reported():
    typo = (calls(("cancle_order", {"order_id": "O1"})), say())
    assert any("'cancels by typo'" in p for p in prove(CASES, lazy={"cancels by typo": typo}))
