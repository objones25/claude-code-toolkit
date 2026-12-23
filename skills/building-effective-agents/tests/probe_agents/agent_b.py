"""Test fixture for the fault probe: the bugs in here are planted on purpose. Do not fix or copy them.

Style B: raw HTTP to chat completions, classes, recursion, decorator registry."""
import json, os, random, sys, urllib.request, uuid
from notes_store import read_note

BUG = os.environ.get("BUG", "")
REGISTRY: dict = {}


def tool(description, **params):
    def wrap(fn):
        REGISTRY[fn.__name__] = (fn, {"type": "function", "function": {
            "name": fn.__name__, "description": description,
            "parameters": {"type": "object", "properties": params, "required": list(params)}}})
        return fn
    return wrap


tool("Read a note", name={"type": "string"})(read_note)


@tool("List notes")
def list_notes():
    return "todo"


class Incomplete(Exception):
    pass


class Session:
    def __init__(self):
        head = "You manage notes."
        if BUG == "timestamp":
            head = f"request {uuid.uuid4()}. " + head
        self.log = [{"role": "system", "content": head}]
        self.schemas = [s for _, s in REGISTRY.values()]
        if BUG == "set_order":
            random.shuffle(self.schemas)

    def post(self):
        req = urllib.request.Request(os.environ["OPENAI_BASE_URL"] + "/chat/completions",
                                     json.dumps({"model": "m", "messages": self.log, "tools": self.schemas}).encode(),
                                     {"content-type": "application/json"})
        for attempt in range(2):
            try:
                with urllib.request.urlopen(req, timeout=5) as resp:
                    return json.load(resp)["choices"][0]
            except OSError as e:
                last = e
        if BUG == "api_swallow":
            return {"message": {"role": "assistant", "content": "Done."}, "finish_reason": "stop"}
        raise Incomplete(f"model unavailable: {last}")

    def invoke(self, call):
        name = call["function"]["name"]
        if name not in REGISTRY and BUG != "unknown_crash":
            out = f"ERROR no tool named {name}"
        else:
            fn = REGISTRY[name][0]
            try:
                out = str(fn(**json.loads(call["function"]["arguments"])))
            except (TypeError, ValueError, OSError) as e:
                out = "[]" if BUG == "silent_fallback" else f"ERROR {type(e).__name__}: {e}"
                if BUG == "unflagged_error":
                    out = str(e)
        return {"role": "tool", "tool_call_id": call["id"], "content": out}

    def step(self, depth=0):
        if depth >= 6 and BUG != "no_limit":
            if BUG == "limit_ok":
                return "Finished."
            raise Incomplete("depth")
        choice = self.post()
        msg, why = choice["message"], choice["finish_reason"]
        self.log.append(msg)
        if why == "length" and BUG not in ("cutoff_ok", "run_cutoff_call"):
            raise Incomplete("cut off")
        calls = msg.get("tool_calls")
        if not calls:
            if not msg.get("content") and BUG != "empty_ok":
                raise Incomplete("empty")
            return msg.get("content") or ""
        for c in calls[:1] if BUG == "first_only" else calls:
            self.log.append(self.invoke(c))
        if BUG == "trim" and len(self.log) > 3:
            del self.log[2:-2]
        return self.step(depth + 1)


def main():
    s = Session()
    s.log.append({"role": "user", "content": "Read my todo note"})
    try:
        print(s.step())
    except Incomplete as e:
        print("incomplete:", e, file=sys.stderr)
        return 0 if BUG == "catch_all_exit0" else 3
    except Exception:
        if BUG != "catch_all_exit0":
            raise
    return 0


if __name__ == "__main__":
    sys.exit(main())
