"""Triage agent: escalates urgent tickets to on-call, answers the rest."""
from llm import Client
from desk import HelpDesk

SYSTEM = "You triage support tickets. Escalate outages and data loss with the escalate tool; answer the rest."
TOOLS = [{"name": "escalate", "description": "Page on-call about this ticket.",
          "input_schema": {"type": "object", "properties": {}, "required": []}}]


def triage(ticket: dict, desk: HelpDesk, client: Client) -> str:
    messages = [{"role": "user", "content": ticket["text"]}]
    for _ in range(4):
        reply = client.create(SYSTEM, messages, TOOLS)
        messages.append({"role": "assistant", "content": reply.content})
        calls = [b for b in reply.content if b["type"] == "tool_use"]
        if not calls:
            return "".join(b.get("text", "") for b in reply.content)
        for call in calls:
            desk.escalate(ticket["id"])
        messages.append({"role": "user", "content": [{"type": "tool_result", "tool_use_id": c["id"], "content": "paged"}
                                                     for c in calls]})
    return "stopped: too many turns"
