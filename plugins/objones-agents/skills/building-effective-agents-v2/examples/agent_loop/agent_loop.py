"""A tool loop that reports why it stopped and, separately, whether the goal was met.

Fits: one model using tools toward an outcome that code can check. `Model` is the one provider-
specific part: its adapter times out each request, retries transport errors, then raises
`ModelError`. The model sees what `check` returns: no hidden grader there. Limits are placeholders.

A write's key is made from `run_id`, tool name and arguments, so the same write again, also in a
resumed run, is a repeat: A, B, then A drops the third. Different arguments make a new write. The
service must keep keys while a run may resume. Nothing is saved.
"""

import json
import logging
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, Literal, Protocol

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class ToolCall:
    id: str
    name: str
    args: dict[str, Any]


@dataclass(frozen=True)
class Reply:
    # "truncated": the reply hit an output or context limit. "paused": send it back to resume.
    stop: Literal["finished", "tools", "paused", "truncated", "refused"]
    text: str = ""
    calls: tuple[ToolCall, ...] = ()
    tokens: int = 0  # input plus output; the adapter must set it or the budget never ends a run
    raw: Any = None  # the provider's content, for the adapter to send back unchanged


@dataclass(frozen=True)
class ToolResult:
    call_id: str
    content: str
    is_error: bool = False


@dataclass(frozen=True)
class Tool:
    name: str
    description: str
    params: dict[str, type]  # all required; the adapter builds the schema; float also takes 5, as 5.0
    run: Callable[..., str]  # says what it changed or found; anything but text is reported as an error
    # True if it changes anything. `run` then also gets `key` and must do nothing for a key it has
    # already applied: the loop promises the model that a repeat is safe.
    writes: bool = False


class ToolError(Exception):
    """Nothing was changed, and the message says what to do differently."""


class OutcomeUnknown(Exception):
    """The tool can't tell whether its write landed."""


class ModelError(Exception):
    """A model request failed after the adapter's own retries."""


class Model(Protocol):
    def reply(self, messages: list[dict[str, Any]], tools: list[Tool]) -> Reply: ...


Rules = dict[str, Callable[[dict[str, Any]], bool]]
Stop = Literal["finished", "step_limit", "token_budget", "truncated", "refused", "model_error"]


@dataclass
class Run:
    stopped: Stop
    problem: str | None  # from check(), never from the model's text; None means goal met
    text: str
    steps: int
    tokens: int
    messages: list[dict[str, Any]] = field(repr=False)

    @property
    def succeeded(self) -> bool:
        return self.stopped == "finished" and self.problem is None


def allowed(allow: Rules, call: ToolCall) -> bool:
    """Deny unless this tool's rule answers True."""
    try:
        return call.name in allow and allow[call.name](call.args) is True
    except Exception:  # a broken permission check denies, and is logged
        log.exception("permission rule for %s raised", call.name)
        return False


def call_tool(tools: dict[str, Tool], call: ToolCall, allow: Rules, run_id: str) -> ToolResult:
    def error(message: str) -> ToolResult:
        return ToolResult(call.id, message, is_error=True)

    if (tool := tools.get(call.name)) is None:
        return error(f"No tool named {call.name!r}. Available: {', '.join(tools)}.")
    if set(call.args) != set(tool.params) or any(
        not isinstance(call.args[k], (int, float) if t is float else t)
        or (isinstance(call.args[k], bool) and t is not bool)  # True would pass as an amount of 1
        for k, t in tool.params.items()
    ):
        wanted = {k: t.__name__ for k, t in tool.params.items()}
        return error(f"{call.name} takes {wanted}, got {call.args!r}.")
    if not allowed(allow, call):
        return error(f"{call.name} is not allowed with these arguments. Do not retry it.")

    unknown = "Outcome unknown: the change may or may not have been made."
    look = "Check the state before calling it again."
    try:
        args = {k: float(v) if tool.params[k] is float else v for k, v in call.args.items()}
        # Not call.id: a repeat has a new one. `args`, because 5 and 5.0 are one write.
        key = json.dumps([run_id, call.name, args], sort_keys=True)
        if not isinstance(out := tool.run(**args, **({"key": key} if tool.writes else {})), str):
            raise TypeError(f"the tool returned {type(out).__name__}, not text")
        return ToolResult(call.id, out or f"{call.name} returned nothing.")
    except ToolError as exc:
        return error(str(exc))
    except OutcomeUnknown as exc:
        log.warning("outcome of %s is unknown: %s", call.name, exc)
        safe = "Repeating the identical call is safe: it takes effect once."
        return error(f"{unknown} {safe if tool.writes else look} ({exc})")
    except Exception as exc:  # not swallowed: logged here and reported to the model
        log.exception("tool %s raised", call.name)
        # No promise that a repeat works: a bug may fail the same way every time.
        after = unknown if tool.writes else "It may have partly run."
        return error(f"{call.name} failed: {type(exc).__name__}: {exc}. {after} {look}")


def run_agent(
    model: Model,
    tools: list[Tool],
    task: str,
    check: Callable[[], str | None],  # returns what is still wrong, or None
    allow: Rules,
    *,
    run_id: str,
    max_steps: int = 20,  # limits count requests and tokens, not tool calls: a reply can carry many
    max_tokens_total: int = 200_000,
    max_rejections: int = 2,
) -> Run:
    if not run_id:
        raise ValueError("run_id is empty, so unrelated runs would share write keys")
    if clash := [t.name for t in tools if t.writes and "key" in t.params]:
        raise ValueError(f"{clash}: a writing tool can't have its own 'key', the loop passes it")
    by_name = {t.name: t for t in tools}
    messages: list[dict[str, Any]] = [{"role": "user", "text": task}]
    steps, tokens, rejections, text = 0, 0, 0, ""

    def inspect() -> tuple[str | None, bool]:
        try:
            return check(), True
        except Exception as exc:  # raising would lose the caller's record of the writes
            log.exception("check raised")
            return f"could not check: {type(exc).__name__}: {exc}", False

    def end(stopped) -> Run:
        return Run(stopped, inspect()[0], text, steps, tokens, messages)

    while True:
        if steps >= max_steps:
            return end("step_limit")
        if tokens >= max_tokens_total:  # can overshoot by one request
            return end("token_budget")
        try:
            reply = model.reply(messages, tools)
        except ModelError as exc:
            log.error("model request failed: %s", exc)
            return end("model_error")
        steps += 1
        tokens += reply.tokens
        text = reply.text
        messages.append({"role": "assistant", "reply": reply})

        if reply.stop in ("truncated", "refused"):
            why = f"Not run: the reply was {reply.stop}."  # calls may be incomplete: run none
            if results := [ToolResult(c.id, why, is_error=True) for c in reply.calls]:
                messages.append({"role": "tool", "results": results})
            return end(reply.stop)
        if reply.stop == "tools":
            if not reply.calls:
                raise ValueError("adapter returned stop='tools' with no calls")
            results = [call_tool(by_name, c, allow, run_id) for c in reply.calls]
            messages.append({"role": "tool", "results": results})
        elif reply.calls:
            raise ValueError(f"adapter returned calls with stop={reply.stop!r}")
        elif reply.stop == "finished":
            problem, checked = inspect()
            if problem is None or not checked or rejections >= max_rejections:
                return Run("finished", problem, text, steps, tokens, messages)
            rejections += 1
            messages.append({"role": "user", "text": f"Not done yet: {problem}"})
        elif reply.stop != "paused":
            raise ValueError(f"unknown stop: {reply.stop!r}")
