"""Eval for the triage agent: graded on what the desk recorded, over every ticket."""
import json

from desk import HelpDesk


def load_tickets(path="tickets.jsonl"):
    return [json.loads(line) for line in open(path)]


def evaluate(triage, tickets, runs=2):
    passed = total = 0
    for _ in range(runs):
        for ticket in tickets:
            desk = HelpDesk()
            triage(ticket, desk)
            total += 1
            passed += (ticket["id"] in desk.escalated) == ticket["urgent"] and len(desk.escalated) <= 1
    return {"passed": passed, "total": total}
