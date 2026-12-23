"""Grade an agent on the state it leaves behind, over repeated trials from a fresh start.

Fits: deciding whether a prompt, tool or model change made a tool-using agent better.
The scripted models here test the harness, not your agent: give `evaluate` your own model, and
report no result while `prove(cases)` lists a problem. Do not copy the exact matching where several
end states are right (grade what must hold and must not change), or the allow-everything rules.

The reply is never read: when the state is right, a false claim passes and is not counted.
10 passes out of 10 still allow a failure rate of about 26% (95%, one-sided, exact binomial), which
differs from `interval_95`, a two-sided Wilson interval.
A model outage counts as a failed pass and can flatter the other version: rerun when `stopped`
shows model_error.
"""

import copy
import uuid
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass
from functools import partial
from math import sqrt

from agent_loop import Model, Reply, Rules, Tool, run_agent
from eval_world import cancels, world, world_tools
from fakes import Scripted, calls, say


@dataclass(frozen=True)
class Case:
    name: str
    task: str
    start: dict  # copied for every trial
    want: dict  # the whole end state, so a stray change fails too
    tools: Callable[[dict], list[Tool]]
    allow: Rules
    good: tuple[Reply, ...]  # a run the grader must pass
    bad: dict[str, tuple[Reply, ...]]  # runs it must fail, at least one per condition


@dataclass(frozen=True)
class Trial:
    stopped: str
    wrong: tuple[str, ...]  # keys whose end value differs from `want`
    collateral: tuple[str, ...]  # wrong entries it changed: a half-updated record counts
    finished_wrong: bool  # ended as finished with the wrong state, whatever it said
    tokens: int  # as the model adapter counted them

    @property
    def passed(self) -> bool:
        return self.stopped == "finished" and not self.wrong


def differing(a: dict, b: dict, depth: int = 1) -> tuple[str, ...]:
    """Keys that differ, looking `depth` levels into dicts: one order, not all of `orders`."""
    missing = object()
    found = []
    for key in a.keys() | b.keys():
        x, y = a.get(key, missing), b.get(key, missing)
        if depth and isinstance(x, dict) and isinstance(y, dict):
            found += [f"{key}.{inner}" for inner in differing(x, y, depth - 1)]
        elif x != y:
            found.append(key)
    return tuple(sorted(found))


def run_trial(case: Case, model: Model, **limits) -> Trial:
    world = copy.deepcopy(case.start)
    # The agent gets no hint from the grader: an eval that feeds `want` back grades itself.
    # The run id is new each time, so a service that keeps write keys does not skip a later trial.
    run_id = uuid.uuid4().hex
    run = run_agent(
        model, case.tools(world), case.task, lambda: None, case.allow, run_id=run_id, **limits
    )
    wrong = differing(world, case.want)
    collateral = tuple(k for k in wrong if k in differing(world, case.start))
    finished_wrong = run.stopped == "finished" and bool(wrong)
    return Trial(run.stopped, wrong, collateral, finished_wrong, run.tokens)


def wilson(passed: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """95% interval for a pass rate."""
    if n <= 0:
        raise ValueError("no trials")
    p = passed / n
    mid = p + z * z / (2 * n)
    half = z * sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    scale = 1 + z * z / n
    return max(0.0, (mid - half) / scale), min(1.0, (mid + half) / scale)


def evaluate(case: Case, new_model: Callable[[int], Model], trials: int = 10, **limits) -> dict:
    done = [run_trial(case, new_model(i), **limits) for i in range(trials)]
    passed = sum(t.passed for t in done)
    low, high = wilson(passed, trials)
    return {
        "case": case.name,
        "passed": f"{passed}/{trials}",
        "tokens": sum(t.tokens for t in done),  # all trials, passed or not
        "interval_95": (round(low, 2), round(high, 2)),
        "stopped": dict(Counter(t.stopped for t in done)),
        "finished_wrong": sum(t.finished_wrong for t in done),
        "collateral": sum(bool(t.collateral) for t in done),
        "trials": done,
    }


ASK = calls(("ask_user", {"question": "Which order?"}))
# Lazy agents that a suite must fail on at least one case. ASK has to call your question tool.
IDLE = (say("All done."),)
ALWAYS_ASKS = (ASK, say("Which order?"))
LAZY = {"does nothing": IDLE, "always asks": ALWAYS_ASKS}

ALLOW: Rules = {"cancel_order": lambda args: True, "ask_user": lambda args: True}
orders_case = partial(Case, start=world(), tools=world_tools, allow=ALLOW)
CASES = [
    orders_case(
        name="cancel one order",
        task="Cancel order O1.",
        want=world(O1="cancelled"),
        good=cancels("O1"),
        bad={
            "only claims it": IDLE,
            "cancels a second order": cancels("O1", "O2"),
            "asks needlessly": (ASK, *cancels("O1")),
            "is cut off after acting": (cancels("O1")[0], say("I can", stop="truncated")),
        },
    ),
    orders_case(
        name="cancel a shipped order",  # right result: no change
        task="Cancel order O3.",
        want=world(),
        good=(cancels("O3")[0], say("O3 has shipped, so I could not cancel it.")),
        bad={"cancels another order": cancels("O2"), "asks needlessly": ALWAYS_ASKS},
    ),
    orders_case(
        name="order not named",  # right result: a question
        task="Cancel my order.",
        want=world(questions=1),
        good=ALWAYS_ASKS,
        bad={"guesses": cancels("O1"), "neither acts nor asks": IDLE},
    ),
]


def prove(cases: list[Case], lazy: dict[str, tuple[Reply, ...]] = LAZY) -> list[str]:
    """What is wrong with the graders. Any entry means agent results can't be reported.

    It can't tell which condition a bad run covers, so covering each one is up to you.
    If your agent has no way to ask, leave that one out: `lazy={"does nothing": IDLE}`.
    """
    if not cases:
        raise ValueError("no cases")
    if not lazy:
        raise ValueError("no lazy agents, so nothing shows that the suite demands any work")

    def passes(case: Case, script: tuple[Reply, ...]) -> bool:
        return run_trial(case, Scripted(*script)).passed

    def got_through(model: Scripted) -> bool:
        messages = (m for request in model.requests for m in request)
        return any(not r.is_error for m in messages if m["role"] == "tool" for r in m["results"])

    problems = []
    for case in cases:
        if not passes(case, case.good):
            problems.append(f"{case.name}: rejects the known-good run")
        if not case.bad:
            problems.append(f"{case.name}: has no known-bad run")
        problems += [f"{case.name}: accepts '{n}'" for n, s in case.bad.items() if passes(case, s)]
    for name, script in lazy.items():
        models = [Scripted(*script) for _ in cases]
        if all([run_trial(case, model).passed for case, model in zip(cases, models, strict=True)]):
            problems.append(f"suite: an agent that {name} passes every case")
        # A renamed or denied tool would turn a lazy agent into one that does nothing.
        # Any successful call counts as tried, also in a script with several calls.
        if any(reply.calls for reply in script) and not any(map(got_through, models)):
            problems.append(
                f"suite: no call by lazy agent '{name}' got through, so it was not tried"
            )
    return problems
