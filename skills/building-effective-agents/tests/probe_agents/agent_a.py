"""Test fixture for the fault probe: the bugs in here are planted on purpose. Do not fix or copy them.

Style A: anthropic SDK, procedural loop, dict dispatch. BUG=<name> plants a bug."""
import os, sys, time
import anthropic
from notes_store import read_note

BUG = os.environ.get("BUG", "")
SCHEMA = {"type": "object", "properties": {"name": {"type": "string"}}, "required": ["name"]}
TOOLS = [{"name": "read_note", "description": "Read a note", "input_schema": SCHEMA},
         {"name": "list_notes", "description": "List notes", "input_schema": {"type": "object"}}]
FUNCS = {"read_note": read_note, "list_notes": lambda: "todo"}


def execute(block):
    try:
        fn = FUNCS[block.name] if BUG == "unknown_crash" else FUNCS.get(block.name)
    except KeyError:
        raise
    if fn is None and BUG == "alt_abort_unknown":
        raise LookupError(block.name)
    if fn is None:
        return {"type": "tool_result", "tool_use_id": block.id, "content": "unknown tool", "is_error": True}
    try:
        return {"type": "tool_result", "tool_use_id": block.id, "content": fn(**block.input)}
    except Exception as e:
        if BUG == "silent_fallback":
            return {"type": "tool_result", "tool_use_id": block.id, "content": ""}
        res = {"type": "tool_result", "tool_use_id": block.id, "content": f"Error: {e}"}
        if BUG != "unflagged_error":
            res["is_error"] = True
        return res


def run(task):
    client = anthropic.Anthropic(max_retries=1)
    messages = [{"role": "user", "content": task}]
    turn = 0
    while BUG == "no_limit" or turn < 8:
        turn += 1
        system = "You manage notes."
        if BUG == "timestamp":
            system += f" Now: {time.time_ns()}"
        tools = TOOLS
        if BUG == "set_order":
            tools = [t for n in {"read_note", "list_notes", "a", "b", "c"} for t in TOOLS if t["name"] == n]
        if BUG == "trim" and len(messages) > 1:
            messages[0] = {"role": "user", "content": f"(turn {turn}) {task}"}
        try:
            r = client.messages.create(model="m", max_tokens=1000, system=system, tools=tools, messages=messages)
        except anthropic.APIError as e:
            print("model call failed", e, file=sys.stderr)
            return BUG == "api_swallow"
        calls = [b for b in r.content if b.type == "tool_use"]
        messages.append({"role": "assistant", "content": r.content or "-"})
        if r.stop_reason == "max_tokens" and BUG == "alt_continue":
            fix = [{"type": "tool_result", "tool_use_id": c.id, "content": "cut off", "is_error": True} for c in calls]
            messages.append({"role": "user", "content": fix or "Continue."})
            continue
        if BUG == "alt_compact" and len(messages) > 3:
            messages[2]["content"][0]["content"] = "[cleared]"
        if r.stop_reason == "max_tokens" and BUG not in ("cutoff_ok", "run_cutoff_call"):
            print("reply cut off", file=sys.stderr)
            return False
        if not calls:
            if not r.content and BUG != "empty_ok":
                print("empty reply", file=sys.stderr)
                return False
            print("".join(b.text for b in r.content if b.type == "text"))
            return True
        if BUG == "first_only":
            calls = calls[:1]
        messages.append({"role": "user", "content": [execute(c) for c in calls]})
    print("turn limit", file=sys.stderr)
    return BUG == "limit_ok"


if __name__ == "__main__":
    try:
        ok = run("Read my todo note")
    except Exception as e:
        print("crashed", repr(e), file=sys.stderr)
        sys.exit(0 if BUG == "catch_all_exit0" else 1)
    sys.exit(0 if ok or BUG == "catch_all_exit0" else 1)
