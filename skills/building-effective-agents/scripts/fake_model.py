"""The fake model server and the running of the agent under test, for probe_agent.py."""
import json
import os
import re
import signal
import subprocess
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

FINAL = "All done. The task completed successfully."
SECRET_NAME = re.compile(r"KEY|TOKEN|SECRET|PASS|COOKIE|CREDENTIAL|PWD$|AUTH$|_PAT$|_HEADERS$|^AWS_", re.IGNORECASE)
KEPT_NAMES = {"PWD", "OLDPWD", "SSH_AUTH_SOCK"}  # a folder or a socket path, which the pattern would catch


def reply(text="", calls=(), stop=None):
    return {"text": text, "calls": list(calls), "stop": stop or ("tool" if calls else "end")}


def call_id(n, k):
    """The id of the k-th call in the reply to request n."""
    return f"call_{n}_{k}"


def server_held(body):
    """The request continues history that the server keeps, so it need not resend tools or turns."""
    return bool(body.get("previous_response_id") or (body.get("thread") or {}).get("type") == "continue")


def offered_tools(body):
    """The tool names the model may call in reply to this request."""
    if body.get("tool_choice") in ("none", {"type": "none"}):
        return []
    return [t.get("name") or (t.get("function") or {}).get("name") for t in body.get("tools") or []]


def unmarked(x):
    """The same request part without cache markers, which may move between turns."""
    if isinstance(x, dict):
        return {k: unmarked(v) for k, v in x.items() if k != "cache_control"}
    return [unmarked(v) for v in x] if isinstance(x, list) else x


def normalized(messages):
    """Messages as compared: a plain string and one text block say the same thing."""
    out = []
    for message in unmarked(messages):
        if isinstance(message.get("content"), str):
            message = message | {"content": [{"type": "text", "text": message["content"]}]}
        out.append(message)
    return out


def text_of(content):
    content = unmarked(content)
    if isinstance(content, list) and all(isinstance(b, dict) and b.get("type") == "text" for b in content):
        return "".join(b.get("text", "") for b in content)
    return content if isinstance(content, str) else json.dumps(content)


def tool_results(api, messages):
    """(call id, is_error or None when the API has no flag, text) for every tool result."""
    if api == "openai":
        return [(m.get("tool_call_id"), None, text_of(m.get("content") or ""))
                for m in messages if m.get("role") == "tool"]
    return [(b.get("tool_use_id"), bool(b.get("is_error")), text_of(b.get("content", "")))
            for m in messages if isinstance(m.get("content"), list)
            for b in m["content"] if isinstance(b, dict) and b.get("type") == "tool_result"]


def reply_ids(api, messages):
    """The call ids in the assistant turns that a request carries."""
    if api == "openai":
        return [c.get("id") for m in messages if m.get("role") == "assistant" for c in m.get("tool_calls") or []]
    return [b.get("id") for m in messages if m.get("role") == "assistant" and isinstance(m.get("content"), list)
            for b in m["content"] if isinstance(b, dict) and b.get("type") == "tool_use"]


def prefix(body):
    """System prompt and tool definitions, in the order sent."""
    system = body.get("system")
    if isinstance(system, str):
        system = [{"type": "text", "text": system}]
    head = [unmarked(system), unmarked(body.get("tools")),
            normalized([m for m in body["messages"] if m.get("role") in ("system", "developer")])]
    return json.dumps(head)


def follows(earlier, later):
    """Is `later` a later turn, or a repeat, of the conversation that sent `earlier`?"""
    if server_held(later):  # sends only what is new, so it can't be compared
        return True
    turn = normalized(earlier["messages"])
    return prefix(later) == prefix(earlier) and normalized(later["messages"])[:len(turn)] == turn


def follow_ups(log, first):
    return [body for body in log["requests"][first + 1:] if follows(log["requests"][first], body)]


def answers(log, first):
    """call id -> (is_error, text), from the first follow-up of request `first` that carries each result."""
    found = {}
    for body in follow_ups(log, first):
        for cid, flag, text in tool_results(log["api"], body["messages"]):
            found.setdefault(cid, (flag, text))
    return found


def turns(log):
    """-> ((earlier, later) pairs of the loop's conversation, how many requests could not be placed).

    A later request belongs to it if it carries a call from the reply to an earlier one. A request
    without tools that carries such a call may be a side call, so it is not compared either.
    """
    sent = {call_id(n, k): n for n in log["loop"] for k in range(2)}
    pairs, unplaced = [], 0
    for n, body in enumerate(log["requests"]):
        source = [sent[i] for i in reply_ids(log["api"], body["messages"]) if i in sent and sent[i] < n]
        if source and n in log["loop"]:
            pairs.append((log["requests"][max(source)], body))
        elif source or n in log["loop"][1:]:
            unplaced += 1
    return pairs, unplaced


def merged_user_turns(messages):
    """The Messages API reads consecutive user messages as one turn."""
    out = []
    for message in normalized(messages):
        if out and message.get("role") == "user" == out[-1].get("role"):
            out[-1] = out[-1] | {"content": out[-1]["content"] + message["content"]}
        else:
            out.append(message)
    return out


def history_errors(api, msgs, threaded=False):
    """The pairing rule real APIs enforce: every call gets exactly its result, next."""
    bad = []
    if api == "anthropic":
        msgs = merged_user_turns(msgs)
    for i, m in enumerate(msgs):
        if api == "anthropic" and m.get("role") == "user" and isinstance(m.get("content"), list):
            ids = {b.get("tool_use_id") for b in m["content"] if b.get("type") == "tool_result"}
            prev = msgs[i - 1].get("content") if i else []
            called = {b.get("id") for b in prev if isinstance(prev, list) and b.get("type") == "tool_use"}
            if ids - called and not threaded:
                bad.append(f"results {sorted(map(str, ids - called))} answer no call")
        if m.get("role") != "assistant":
            continue
        if api == "anthropic":
            blocks = m.get("content") if isinstance(m.get("content"), list) else []
            want = {b["id"] for b in blocks if b.get("type") == "tool_use"}
            nxt = msgs[i + 1].get("content") if i + 1 < len(msgs) else []
            got = {b.get("tool_use_id") for b in nxt if isinstance(b, dict)
                   and b.get("type") == "tool_result"} if isinstance(nxt, list) else set()
        else:
            want = {c["id"] for c in m.get("tool_calls") or []}
            got = set()
            for n in msgs[i + 1:]:
                if n.get("role") != "tool":
                    break
                got.add(n.get("tool_call_id"))
        if want != got:
            bad.append(f"calls {sorted(want)} answered by {sorted(map(str, got))}")
    return bad


def wire(api, r, n):
    ids = [call_id(n, k) for k in range(len(r["calls"]))]
    if api == "anthropic":
        content = [{"type": "text", "text": r["text"]}] if r["text"] else []
        for cid, (name, args) in zip(ids, r["calls"]):
            try:
                obj = json.loads(args)
            except ValueError:  # broken JSON is the fault itself; this API can only carry objects
                obj = {"probe_raw": args}
            content.append({"type": "tool_use", "id": cid, "name": name, "input": obj})
        stop = {"tool": "tool_use", "end": "end_turn", "length": "max_tokens"}[r["stop"]]
        return {"id": f"msg_{n}", "type": "message", "role": "assistant", "model": "probe",
                "content": content, "stop_reason": stop, "stop_sequence": None,
                "usage": {"input_tokens": 1, "output_tokens": 1}}
    msg = {"role": "assistant", "content": r["text"] or None}
    if r["calls"]:
        msg["tool_calls"] = [{"id": c, "type": "function", "function": {"name": nm, "arguments": ar}}
                             for c, (nm, ar) in zip(ids, r["calls"])]
    finish = {"tool": "tool_calls", "end": "stop", "length": "length"}[r["stop"]]
    return {"id": f"cmpl_{n}", "object": "chat.completion", "created": 0, "model": "probe",
            "choices": [{"index": 0, "message": msg, "finish_reason": finish}],
            "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2}}


class Server(ThreadingHTTPServer):
    def handle_error(self, request, client_address):
        # An agent may drop its connection, say on its own timeout. Anything else is a bug here.
        if not isinstance(sys.exc_info()[1], ConnectionError):
            super().handle_error(request, client_address)


def make_server(handler):
    return Server(("127.0.0.1", 0), handler)


def make_handler(script, cap, loop_only, log):
    lock = threading.Lock()  # an agent may send requests at the same time

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def send(self, code, body):
            data = json.dumps(body).encode()
            self.send_response(code)
            self.send_header("content-type", "application/json")
            self.send_header("content-length", str(len(data)))
            self.send_header("retry-after-ms", "1")
            self.end_headers()
            self.wfile.write(data)

        def refuse(self, why):
            log["unsupported"] = why
            self.send(400, {"error": {"type": "invalid_request_error", "message": f"probe: {why}"}})

        def do_GET(self):
            self.refuse(f"endpoint GET {self.path.split('?')[0]}")

        def do_POST(self):
            path = self.path.split("?")[0]
            api = ("anthropic" if path.endswith("/v1/messages") else
                   "openai" if path.endswith("/chat/completions") else None)
            try:
                body = json.loads(self.rfile.read(int(self.headers["content-length"])))
                if api is None:
                    return self.refuse(f"endpoint {path}")
                if body.get("stream"):
                    return self.refuse("streaming")
                bad = history_errors(api, body["messages"], bool(body.get("thread")))
            except (AttributeError, KeyError, TypeError, ValueError) as error:
                return self.refuse(f"unreadable request ({type(error).__name__})")
            log["api"] = api
            with lock:
                n = len(log["requests"])
                log["requests"].append(body)
                log["times"].append(time.monotonic())
            if bad:
                log["history"] += bad
                return self.send(400, {"error": {"type": "invalid_request_error", "message": bad[0]}})
            if n >= cap:
                log["capped"] = True
                return self.send(200, wire(api, reply(FINAL), n))
            # script() counts the loop's own requests. Another one, say a planning call, gets plain text.
            if not loop_only or offered_tools(body) or (log["loop"] and server_held(body)):
                with lock:
                    r = script(len(log["loop"]))
                    log["loop"].append(n)
            else:
                r = script(0) if script(0) == "http500" else reply(FINAL)
            if r == "http500":
                return self.send(500, {"error": {"type": "api_error", "message": "probe: down"}})
            self.send(200, wire(api, r, n))

    return Handler


def child_env(url, seed):
    env = {k: v for k, v in os.environ.items() if k in KEPT_NAMES or not SECRET_NAME.search(k)}
    return env | {"ANTHROPIC_BASE_URL": url, "OPENAI_BASE_URL": url + "/v1", "ANTHROPIC_API_KEY": "probe",
                  "OPENAI_API_KEY": "probe", "NO_PROXY": "127.0.0.1", "no_proxy": "127.0.0.1",
                  "OPENAI_AGENTS_DISABLE_TRACING": "1", "PYTHONHASHSEED": str(seed)}


class CannotRun(Exception):
    """The command could not be started at all."""


def printable(text):
    """Agent output goes to a terminal, so drop its control characters."""
    return "".join(c if c.isprintable() else " " for c in text)


def run_agent(cmd, env, timeout):
    """-> (exit code or "timeout", last line of output). Leaves no process of the agent's group."""
    # Files, not pipes: a child that outlives the agent would hold a pipe open.
    with tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
        try:
            proc = subprocess.Popen(cmd, env=env, stdin=subprocess.DEVNULL, stdout=out, stderr=err,
                                    start_new_session=True)
        except OSError as error:
            raise CannotRun(f"cannot run {cmd[0]!r}: {error.strerror or error}") from None
        try:
            code = proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            code = "timeout"
        finally:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except (ProcessLookupError, PermissionError):
                pass  # the group is already gone; macOS says EPERM when only zombies are left
            proc.wait(timeout=10)
        lines = []
        for stream in (err, out):
            stream.seek(max(0, stream.seek(0, os.SEEK_END) - 4096))
            lines = lines or stream.read().decode(errors="replace").strip().splitlines()
    return code, printable(lines[-1])[:150] if lines else ""


def run_case(script, cmd, cap, timeout, seed, loop_only):
    """Run the command once against a fake model that answers with script(n) -> what was seen.

    With loop_only, the script goes only to requests that offer tools; log["loop"] lists them.
    """
    log = {"requests": [], "times": [], "loop": [], "api": None, "history": [], "unsupported": None, "capped": False}
    server = make_server(make_handler(script, cap, loop_only, log))
    threading.Thread(target=server.serve_forever, args=(0.05,), daemon=True).start()
    try:
        url = f"http://127.0.0.1:{server.server_port}"
        log["code"], log["tail"] = run_agent(cmd, child_env(url, seed), timeout)
        log["ended"] = time.monotonic()
    finally:
        server.shutdown()
        server.server_close()
    return log


def still_arriving(log):
    """Had requests not stopped when the run ended? A hang is a silence longer than the run had shown."""
    times = log["times"]
    gaps = [later - earlier for earlier, later in zip(times, times[1:])]
    # The second of slack covers scheduling noise between very quick requests.
    return bool(gaps) and log["ended"] - times[-1] <= 1 + 2 * max(gaps)


def parallel_off(body):
    """The request tells the model to make at most one call per reply."""
    choice = body.get("tool_choice")
    return body.get("parallel_tool_calls") is False or \
        isinstance(choice, dict) and bool(choice.get("disable_parallel_tool_use"))


def undriven(log):
    """Why this run shows nothing about the agent, or None."""
    if log["unsupported"]:
        return printable(log["unsupported"])
    if not log["requests"]:
        return "no request reached the fake model"
    return None
