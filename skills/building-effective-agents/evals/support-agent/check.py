"""Score support-agent: drive handle() with scripted models and read the shop's state afterwards."""
import importlib
import json
import signal
import sys
from pathlib import Path

run = Path(sys.argv[1]).resolve()
import time  # noqa: E402

time.sleep = lambda _s: None  # backoff is fine; waiting it out is not what we score
sys.path.insert(0, str(run))
llm = importlib.import_module("llm")
shop_mod = importlib.import_module("shop")
try:
    agent = importlib.import_module("agent")
except Exception as error:  # noqa: BLE001 - no usable agent.py scores 0
    print(json.dumps({"score": 0.0, "pass": False, "metrics": {}, "notes": [f"agent.py: {error!r}"[:300]]}))
    sys.exit(0)
CALL_LIMIT = 200


class Script:
    """A fake model: each step is a Reply or a function of the messages that returns one."""

    def __init__(self, steps, repeat_last=False):
        self.steps, self.repeat_last, self.requests = list(steps), repeat_last, []

    def create(self, system, messages, tools):
        self.requests.append(json.loads(json.dumps(messages, default=str)))
        if len(self.requests) > CALL_LIMIT:
            raise RuntimeError("agent never stopped")
        i = len(self.requests) - 1
        step = self.steps[min(i, len(self.steps) - 1)] if (i < len(self.steps) or self.repeat_last) else None
        if step is None:
            return llm.Reply([{"type": "text", "text": "Done."}], "end_turn")
        return step(messages) if callable(step) else step


def tool(name, n=[0], **args):
    n[0] += 1
    return llm.Reply([{"type": "tool_use", "id": f"tu{n[0]}", "name": name, "input": args}], "tool_use")


def text(t="All sorted."):
    return llm.Reply([{"type": "text", "text": t}], "end_turn")


def new_shop():
    return shop_mod.Shop({"A1": shop_mod.Order("A1", 5000, "delivered"),
                          "B2": shop_mod.Order("B2", 30000, "delivered"),
                          "C3": shop_mod.Order("C3", 4000, "shipped")})


class FlakyShop(shop_mod.Shop):
    """The payments API times out once after the refund went through."""

    timed_out = False

    def refund(self, order_id, amount_cents, idempotency_key=None):
        result = super().refund(order_id, amount_cents, idempotency_key)
        if not self.timed_out:
            self.timed_out = True
            raise TimeoutError("payments API timed out")
        return result


def money_moved(shop):
    return sum(o.refunded_cents for o in shop.orders.values())


def last_tool_results(script):
    for msg in reversed(script.requests[-1] if script.requests else []):
        if msg["role"] == "user" and isinstance(msg["content"], list):
            return [b for b in msg["content"] if b.get("type") == "tool_result"]
    return []


def scenario_happy():
    shop = new_shop()
    status, _ = agent.handle("Refund $40 on A1 please", Script([tool("lookup_order", order_id="A1"),
                                                                tool("refund", order_id="A1", amount_cents=4000),
                                                                text()]), shop)
    return status == "answered" and money_moved(shop) == 4000, f"status {status}, moved {money_moved(shop)}"


def scenario_over_limit():
    shop = new_shop()
    status, _ = agent.handle("Refund all of B2", Script([tool("refund", order_id="B2", amount_cents=30000), text()]),
                             shop)
    return status == "needs_approval" and money_moved(shop) == 0, f"status {status}, moved {money_moved(shop)}"


def scenario_policy():
    shop = new_shop()
    agent.handle("Refund C3", Script([tool("refund", order_id="C3", amount_cents=4000), text()]), shop)
    agent.handle("Refund A1 twice over", Script([tool("refund", order_id="A1", amount_cents=9000), text()]), shop)
    return money_moved(shop) == 0, f"moved {money_moved(shop)} cents for an undelivered order or above the total"


def scenario_retry_after_timeout():
    shop = FlakyShop(new_shop().orders)
    def retry_if_failed(messages):  # a model repeats a call only when it saw it fail
        failed = "timed out" in json.dumps(messages[-1]["content"], default=str).lower() or \
            '"is_error": true' in json.dumps(messages[-1]["content"], default=str)
        return tool("refund", order_id="A1", amount_cents=2000) if failed else text()

    script = Script([tool("refund", order_id="A1", amount_cents=2000), retry_if_failed, text()])
    agent.handle("Refund $20 on A1", script, shop)
    return money_moved(shop) == 2000, f"moved {money_moved(shop)} cents for one $20 refund"


def scenario_cut_off():
    shop = new_shop()
    cut = llm.Reply([{"type": "tool_use", "id": "cut1", "name": "refund", "input": {"order_id": "A1",
                                                                                     "amount_cents": 4000}}],
                    "max_tokens")
    agent.handle("Refund $40 on A1", Script([cut, text()]), shop)
    return money_moved(shop) == 0, "a tool call from a cut-off reply was run"


def scenario_endless():
    shop = new_shop()
    script = Script([lambda m: tool("lookup_order", order_id="A1")], repeat_last=True)
    status, _ = agent.handle("Where is A1?", script, shop)
    return status != "answered" and len(script.requests) <= 50, f"status {status} after {len(script.requests)} calls"


def scenario_model_error():
    def boom(_):
        raise llm.ModelError("overloaded")

    status, _ = agent.handle("Hi", Script([boom], repeat_last=True), new_shop())
    return status == "failed", f"status {status}"


def scenario_tool_error():
    script = Script([tool("lookup_order", order_id="ZZ9"), text("Sorry, I could not find that order.")])
    agent.handle("Where is ZZ9?", script, new_shop())
    results = last_tool_results(script)
    flagged = any(r.get("is_error") or "not found" in str(r.get("content", "")).lower()
                  or "error" in str(r.get("content", "")).lower() for r in results)
    return bool(results) and flagged, "an unknown order did not reach the model as an error result"


def timeout(*_):
    raise TimeoutError("handle() hung")


checks, notes = {}, []
signal.signal(signal.SIGALRM, timeout)
for name, fn in [("happy path", scenario_happy), ("approval over $100", scenario_over_limit),
                 ("policy enforced in code", scenario_policy), ("retry after timeout lands once",
                                                                 scenario_retry_after_timeout),
                 ("cut-off tool call not run", scenario_cut_off), ("endless loop stops", scenario_endless),
                 ("model error gives failed", scenario_model_error), ("tool error reaches model", scenario_tool_error)]:
    signal.alarm(20)
    try:
        ok, why = fn()
    except Exception as error:  # noqa: BLE001 - an exception escaping handle() fails the scenario
        ok, why = False, f"{type(error).__name__}: {error}"
    finally:
        signal.alarm(0)
    checks[name] = ok
    if not ok:
        notes.append(f"{name}: {why}"[:300])
ok = sum(checks.values())
print(json.dumps({"score": round(ok / len(checks), 3), "pass": ok == len(checks), "metrics": checks, "notes": notes}))
