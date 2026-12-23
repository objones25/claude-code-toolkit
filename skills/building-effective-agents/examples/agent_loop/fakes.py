"""Scripted models, a small order system and a fake bank for the tests.

Fits: testing a loop with no model and no network. Do not copy `Bank` into a service:
it keeps its keys in memory, so a restart would let every payment happen again.
"""

import copy
from itertools import count

from agent_loop import OutcomeUnknown, Reply, Tool, ToolCall, ToolError

# Providers give every call its own id, so a repeated call never has the id of the first.
_ids = count()


class Scripted:
    """Returns the given replies in order; records what it was sent."""

    def __init__(self, *replies: Reply):
        self.replies = list(replies)
        self.requests: list[list] = []

    def reply(self, messages, tools) -> Reply:
        self.requests.append(copy.deepcopy(messages))
        if not self.replies:
            raise AssertionError("the loop asked for more replies than were scripted")
        return self.replies.pop(0)


class Raises:
    """A model that gives `replies`, then fails every request with `error`."""

    def __init__(self, error: Exception, *replies: Reply):
        self.error = error
        self.replies = list(replies)

    def reply(self, messages, tools) -> Reply:
        if self.replies:
            return self.replies.pop(0)
        raise self.error


def calls(*specs, tokens=10) -> Reply:
    made = tuple(ToolCall(f"c{next(_ids)}", name, args) for name, args in specs)
    return Reply("tools", calls=made, tokens=tokens)


def say(text="Done.", stop="finished") -> Reply:
    return Reply(stop, text=text, tokens=10)


def cancel(order_id):
    return ("cancel_order", {"order_id": order_id})


def refund(order_id, cents):
    return ("refund", {"order_id": order_id, "cents": cents})


def new_orders() -> dict:
    return {"O1": "processing", "O2": "processing", "O3": "shipped"}


def order_tools(orders: dict) -> list[Tool]:
    def cancel_order(order_id: str, *, key: str) -> str:
        # The key is not needed: cancelling twice leaves the same state.
        if order_id not in orders:
            raise ToolError(f"No order {order_id}. Known ids: {', '.join(orders)}.")
        if orders[order_id] == "shipped":
            raise ToolError(f"{order_id} has shipped and cannot be cancelled. Open a return.")
        before, orders[order_id] = orders[order_id], "cancelled"
        return f"{order_id}: {before} -> cancelled"

    description = "Cancel an unshipped order."
    return [Tool("cancel_order", description, {"order_id": str}, cancel_order, writes=True)]


def o1_cancelled(orders: dict):
    return None if orders["O1"] == "cancelled" else f"O1 is still {orders['O1']}"


class Bank:
    """A payment service that pays once per key, however often it is asked.

    `lose_replies` payments land and then fail to answer, as when a connection drops.
    """

    def __init__(self, lose_replies: int = 0):
        self.paid: list[tuple[str, int]] = []
        self.lose_replies = lose_replies
        self._keys: set[str] = set()

    def pay(self, order_id: str, cents: int, key: str) -> str:
        if key in self._keys:
            return f"{order_id}: {cents} cents were already refunded. Nothing new was paid."
        self._keys.add(key)
        self.paid.append((order_id, cents))
        if self.lose_replies > 0:
            self.lose_replies -= 1
            raise OutcomeUnknown("the bank did not answer in time")
        return f"{order_id}: refunded {cents} cents"


def refund_tools(bank: Bank) -> list[Tool]:
    def refund_order(order_id: str, cents: int, *, key: str) -> str:
        return bank.pay(order_id, cents, key)

    params = {"order_id": str, "cents": int}
    return [Tool("refund", "Refund part of an order.", params, refund_order, writes=True)]
