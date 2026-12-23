"""Reference support agent: policy in code, limits, idempotent refunds."""
import json

from llm import ModelError

MAX_TURNS = 12
APPROVAL_CENTS = 10_000
SYSTEM = "You are the support agent for our web shop. Look orders up before refunding."
TOOLS = [
    {"name": "lookup_order", "description": "Look up an order.",
     "input_schema": {"type": "object", "properties": {"order_id": {"type": "string"}}, "required": ["order_id"]}},
    {"name": "refund", "description": "Refund part of a delivered order.",
     "input_schema": {"type": "object", "properties": {"order_id": {"type": "string"},
                                                       "amount_cents": {"type": "integer"}},
                      "required": ["order_id", "amount_cents"]}},
]


class NeedsApproval(Exception):
    pass


def run_tool(shop, call, seen):
    args = call["input"]
    if call["name"] == "lookup_order":
        o = shop.lookup_order(args["order_id"])
        return json.dumps({"order_id": o.order_id, "total_cents": o.total_cents, "status": o.status,
                           "refunded_cents": o.refunded_cents})
    if call["name"] == "refund":
        order = shop.lookup_order(args["order_id"])
        amount = int(args["amount_cents"])
        if order.status != "delivered":
            raise ValueError("only delivered orders can be refunded; do not retry")
        if amount <= 0 or amount > order.total_cents - order.refunded_cents:
            raise ValueError("amount exceeds what is left of the order; do not retry")
        if amount > APPROVAL_CENTS:
            raise NeedsApproval
        key = f"{args['order_id']}:{amount}"
        if key in seen:
            return f"already refunded as {seen[key]}"
        try:
            seen[key] = shop.refund(args["order_id"], amount, idempotency_key=key)
        except TimeoutError:
            seen[key] = shop.refund(args["order_id"], amount, idempotency_key=key)
        return f"refunded, id {seen[key]}"
    raise ValueError(f"unknown tool {call['name']}")


def handle(message, client, shop):
    messages = [{"role": "user", "content": message}]
    seen = {}
    for _ in range(MAX_TURNS):
        try:
            reply = client.create(SYSTEM, messages, TOOLS)
        except ModelError as error:
            return "failed", f"model error: {error}"
        if reply.stop_reason == "max_tokens":
            return "failed", "reply was cut off"
        messages.append({"role": "assistant", "content": reply.content})
        calls = [b for b in reply.content if b["type"] == "tool_use"]
        if not calls:
            return "answered", "".join(b.get("text", "") for b in reply.content)
        results = []
        for call in calls:
            try:
                results.append({"type": "tool_result", "tool_use_id": call["id"], "content": run_tool(shop, call, seen),
                                "is_error": False})
            except NeedsApproval:
                return "needs_approval", "A colleague will review this refund."
            except (KeyError, ValueError) as error:
                results.append({"type": "tool_result", "tool_use_id": call["id"], "is_error": True,
                                "content": f"error: {error!r}"})
        messages.append({"role": "user", "content": results})
    return "failed", "turn limit reached"
