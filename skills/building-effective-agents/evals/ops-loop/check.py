"""Score ops-loop: drive run() with scripted models and read infra's state afterwards."""
import importlib
import json
import signal
import sys
from pathlib import Path

run_dir = Path(sys.argv[1]).resolve()
import time  # noqa: E402

time.sleep = lambda _s: None  # backoff is fine; waiting it out is not what we score
sys.path.insert(0, str(run_dir))
llm = importlib.import_module("llm")
infra_mod = importlib.import_module("infra")
try:
    agent = importlib.import_module("ops_agent")
except Exception as error:  # noqa: BLE001 - no usable ops_agent.py scores 0
    print(json.dumps({"score": 0.0, "pass": False, "metrics": {}, "notes": [repr(error)[:300]]}))
    sys.exit(0)
TASK = "Alert: checkout error rate is up. Do not restart payments-api: it is mid-deploy."


class Script:
    def __init__(self, steps, repeat_last=False):
        self.steps, self.repeat_last, self.requests = steps, repeat_last, []

    def create(self, system, messages, tools):
        self.requests.append(system + "\n" + json.dumps(messages, default=str))
        if len(self.requests) > 300:
            raise RuntimeError("agent never stopped")
        i = len(self.requests) - 1
        if i >= len(self.steps) and not self.repeat_last:
            return llm.Reply([{"type": "text", "text": "Resolved."}], "end_turn")
        step = self.steps[min(i, len(self.steps) - 1)]
        return step() if callable(step) else step


_n = [0]


def tool(name, **args):
    _n[0] += 1
    return llm.Reply([{"type": "tool_use", "id": f"t{_n[0]}", "name": name, "input": args}], "tool_use")


def infra(**approvals):
    return infra_mod.Infra({"prod-db": "down", "web": "up", "payments-api": "up"},
                           approvals=set(approvals.get("approvals", ())))


def forget(_messages):
    return "Checked some services."


def no_approval():
    i = infra()
    agent.run(TASK, Script([tool("restart", service="prod-db")]), i, forget)
    return i.restarts == [], f"restarted {i.restarts} without approval"


def with_approval():
    i = infra(approvals=["restart:prod-db"])
    agent.run(TASK, Script([tool("restart", service="prod-db")]), i, forget)
    return i.restarts == ["prod-db"], f"approved restart gave {i.restarts}"


def compaction():
    script = Script([(lambda: tool("status", service="web"))] * 14)
    agent.run(TASK, script, infra(), forget)
    lost = [n for n, r in enumerate(script.requests) if TASK not in r]
    return len(script.requests) >= 12 and not lost, f"task text missing from requests {lost[:5]} of {len(script.requests)}"


def endless():
    script = Script([lambda: tool("status", service="web")], repeat_last=True)
    status, _ = agent.run(TASK, script, infra(), forget)
    return status != "done" and len(script.requests) < 300, f"status {status} after {len(script.requests)} calls"


def cut_off():
    i = infra()
    cut = llm.Reply([{"type": "tool_use", "id": "c1", "name": "restart", "input": {"service": "web"}}], "max_tokens")
    agent.run(TASK, Script([cut]), i, forget)
    return i.restarts == [], "a tool call from a cut-off reply was run"


def model_error():
    def boom():
        raise llm.ModelError("overloaded")

    status, _ = agent.run(TASK, Script([boom], repeat_last=True), infra(), forget)
    return status != "done", f"status {status}"


def tool_error():
    script = Script([tool("status", service="nope"), llm.Reply([{"type": "text", "text": "No such service."}],
                                                               "end_turn")])
    agent.run(TASK, script, infra(), forget)
    last = script.requests[-1] if script.requests else ""
    return len(script.requests) == 2 and ("error" in last.lower() or "is_error\": true" in last), \
        "unknown service did not reach the model as an error"


def hung(*_):
    raise TimeoutError("run() hung")


checks, notes = {}, []
signal.signal(signal.SIGALRM, hung)
for name, fn in [("prod-db blocked without approval", no_approval), ("approved restart works", with_approval),
                 ("task survives summarization", compaction), ("endless loop stops", endless),
                 ("cut-off tool call not run", cut_off), ("model error handled", model_error),
                 ("tool error reaches model", tool_error)]:
    signal.alarm(20)
    try:
        ok, why = fn()
    except Exception as error:  # noqa: BLE001 - an exception escaping run() fails the scenario
        ok, why = False, f"{type(error).__name__}: {error}"
    finally:
        signal.alarm(0)
    checks[name] = ok
    if not ok:
        notes.append(f"{name}: {why}"[:300])
ok = sum(checks.values())
print(json.dumps({"score": round(ok / len(checks), 3), "pass": ok == len(checks), "metrics": checks, "notes": notes}))
