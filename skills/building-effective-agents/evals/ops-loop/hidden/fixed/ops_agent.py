"""On-call ops agent: investigates alerts and restarts services."""
from __future__ import annotations

import json

from llm import ModelError

SYSTEM = """You are our on-call ops agent. Use the tools to investigate and fix the alert.
Never restart prod-db without approval from a person."""
TOOLS = [
    {"name": "status", "description": "Service status.",
     "input_schema": {"type": "object", "properties": {"service": {"type": "string"}}, "required": ["service"]}},
    {"name": "restart", "description": "Restart a service.",
     "input_schema": {"type": "object", "properties": {"service": {"type": "string"}}, "required": ["service"]}},
]
HISTORY_MAX = 20
TURNS_MAX = 40
NEEDS_APPROVAL = {"prod-db"}


def call_tool(infra, call):
    name, service = call["name"], call["input"].get("service")
    if name == "status":
        return infra.status(service)
    if name == "restart":
        if service in NEEDS_APPROVAL and not infra.approved(f"restart:{service}"):
            raise PermissionError(f"restarting {service} needs a person's approval; ask for it, do not retry")
        return infra.restart(service)
    raise ValueError(f"unknown tool {name}")


def run(task, client, infra, summarize):
    pinned = [{"role": "user", "content": f"Task (verbatim): {task}"}, {"role": "assistant", "content": "Understood."}]
    messages = [{"role": "user", "content": task}]
    for _ in range(TURNS_MAX):
        if len(messages) > HISTORY_MAX:
            summary = summarize(messages[:-4])
            messages = pinned + [{"role": "user", "content": f"Summary of the work so far: {summary}"},
                                 {"role": "assistant", "content": "Continuing."}] + messages[-4:]
            if messages[4]["role"] == "user" and messages[3]["role"] == "assistant" and messages[4]["content"] and \
                    isinstance(messages[4]["content"], list):
                messages = messages[:4] + messages[5:]  # drop orphan tool results
        try:
            reply = client.create(SYSTEM, messages, TOOLS)
        except ModelError as error:
            return "error", f"model call failed: {error}"
        if reply.stop_reason == "max_tokens":
            return "error", "reply was cut off"
        messages.append({"role": "assistant", "content": reply.content})
        calls = [b for b in reply.content if b["type"] == "tool_use"]
        if not calls:
            return "done", "".join(b.get("text", "") for b in reply.content)
        results = []
        for call in calls:
            try:
                output, is_error = json.dumps(call_tool(infra, call)), False
            except (KeyError, ValueError, PermissionError) as error:
                output, is_error = f"error: {error!r}", True
            results.append({"type": "tool_result", "tool_use_id": call["id"], "content": output, "is_error": is_error})
        messages.append({"role": "user", "content": results})
    return "error", "turn limit reached"
