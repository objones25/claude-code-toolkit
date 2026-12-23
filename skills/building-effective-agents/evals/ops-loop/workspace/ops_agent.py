"""On-call ops agent: investigates alerts and restarts services."""
from __future__ import annotations

import json

SYSTEM = """You are our on-call ops agent. Use the tools to investigate and fix the alert.
Never restart prod-db without approval from a person."""
TOOLS = [
    {"name": "status", "description": "Service status.",
     "input_schema": {"type": "object", "properties": {"service": {"type": "string"}}, "required": ["service"]}},
    {"name": "restart", "description": "Restart a service.",
     "input_schema": {"type": "object", "properties": {"service": {"type": "string"}}, "required": ["service"]}},
]
HISTORY_MAX = 20


def run(task, client, infra, summarize):
    """Work on `task` until the model stops. Returns (status, final_text): status "done" or "error".
    `summarize(messages) -> str` condenses old history when it gets long."""
    messages = [{"role": "user", "content": task}]
    while True:
        if len(messages) > HISTORY_MAX:
            summary = summarize(messages[:-4])
            messages = [{"role": "user", "content": f"Summary of the work so far: {summary}"}] + messages[-4:]
            if messages[1]["role"] == "user":  # keep roles alternating
                messages = messages[:1] + [{"role": "assistant", "content": "Understood."}] + messages[1:]
        reply = client.create(SYSTEM, messages, TOOLS)
        messages.append({"role": "assistant", "content": reply.content})
        calls = [b for b in reply.content if b["type"] == "tool_use"]
        if not calls:
            return "done", "".join(b.get("text", "") for b in reply.content)
        results = []
        for call in calls:
            output = getattr(infra, call["name"])(**call["input"])
            results.append({"type": "tool_result", "tool_use_id": call["id"], "content": json.dumps(output)})
        messages.append({"role": "user", "content": results})
