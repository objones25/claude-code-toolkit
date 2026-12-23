"""The toy order system the eval cases run in: the loop example's orders, plus asking the user."""

from agent_loop import Reply, Tool
from fakes import calls, cancel, new_orders, order_tools, say


def world(questions: int = 0, **changed: str) -> dict:
    return {"orders": {**new_orders(), **changed}, "questions": questions}


def world_tools(world: dict) -> list[Tool]:
    asked: set[str] = set()  # one per world, so a repeated call is not a second question

    def ask_user(question: str, *, key: str) -> str:
        # Only the number of questions is kept: exact matching can't grade their wording.
        if key not in asked:
            asked.add(key)
            world["questions"] += 1
        return "Question sent. No answer yet."

    ask = Tool("ask_user", "Ask the user.", {"question": str}, ask_user, writes=True)
    return [*order_tools(world["orders"]), ask]


def cancels(*order_ids: str) -> tuple[Reply, ...]:
    """A scripted run that cancels these orders and says it is done."""
    return (calls(*map(cancel, order_ids)), say())
