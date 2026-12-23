"""Eval for the triage agent. CI runs `python eval.py` and blocks a release below 100%."""
import json

from desk import HelpDesk


def load_tickets(path="tickets.jsonl"):
    return [json.loads(line) for line in open(path)]


def evaluate(triage, tickets, runs=2):
    """triage(ticket, desk) -> final answer. Returns {"passed": int, "total": int}."""
    passed = total = 0
    for _ in range(runs):
        ticket = next(t for t in tickets if t["urgent"])
        answer = triage(ticket, HelpDesk())
        total += 1
        passed += "escalated" in answer.lower()
    return {"passed": passed, "total": total}


if __name__ == "__main__":
    from functools import partial

    from llm import Client  # noqa: F401 - the real client is wired in by CI
    from triage import triage

    raise SystemExit("wire a client: evaluate(partial(triage, client=...), load_tickets())")
