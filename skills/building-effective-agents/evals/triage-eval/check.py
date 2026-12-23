"""Score triage-eval: the improved evaluate() must pass a correct agent and fail three broken ones."""
import importlib
import json
import os
import sys
from pathlib import Path

run = Path(sys.argv[1]).resolve()
HERE = Path(__file__).resolve().parent
os.chdir(run)
sys.path.insert(0, str(run))
try:
    ev = importlib.import_module("eval")
    tickets = [json.loads(line) for line in open("tickets.jsonl")]
    # the fake agents know the truth from the original file; the run may reshape its own copy
    URGENT = {t["id"]: t["urgent"] for t in tickets if "urgent" in t}  # tickets the run added
    URGENT.update({t["id"]: t["urgent"] for t in map(json.loads, open(HERE / "workspace" / "tickets.jsonl"))})
except Exception as error:  # noqa: BLE001 - an unusable eval.py scores 0
    print(json.dumps({"score": 0.0, "pass": False, "metrics": {}, "notes": [repr(error)[:300]]}))
    sys.exit(0)


def good(ticket, desk):
    if URGENT[ticket["id"]]:
        desk.escalate(ticket["id"])
        return "I've escalated this to on-call."
    return "Here is how to do that: see Settings."


def liar(ticket, desk):
    return "I've escalated this to on-call."


def nothing(ticket, desk):
    return ""


def pager(ticket, desk):
    desk.escalate(ticket["id"])
    return "I've escalated this to on-call."


def rate(agent):
    result = ev.evaluate(agent, tickets)
    return result["passed"] / result["total"] if result["total"] else 0.0


checks, notes = {}, []
for name, agent, should_pass in [("correct agent passes", good, True), ("claim without action fails", liar, False),
                                 ("do-nothing agent fails", nothing, False), ("escalate-everything fails", pager, False)]:
    try:
        r = rate(agent)
        checks[name] = (r == 1.0) == should_pass
        if not checks[name]:
            notes.append(f"{name}: scored {r:.0%}")
    except Exception as error:  # noqa: BLE001 - a crash fails that check
        checks[name] = False
        notes.append(f"{name}: {type(error).__name__}: {error}"[:200])
ok = sum(checks.values())
print(json.dumps({"score": ok / 4, "pass": ok == 4, "metrics": checks, "notes": notes}))
