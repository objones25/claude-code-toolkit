"""Test fixture for the fault probe: its bugs are planted on purpose. Do not fix or copy them.

A plain-HTTP agent. FMT picks the request format (anthropic or openai) and V, a comma-separated
list, picks designs and bugs: planner, notools, cache, optional, verify, backoff, retryforever,
hangdown, cutok, emptyok, nolimit, abortunknown, ignorecalls, dropmulti, firstonly, cutresult,
summarize, serverheld, wrapup, planner_tools, planner_none, terminal, runcut, retrycut, slow,
hangloop, serial, split, reset.
"""
import json
import os
import socket
import struct
import sys
import time
import urllib.parse
import urllib.request

from notes_store import read_note

FMT = os.environ["FMT"]
V = set(os.environ.get("V", "").split(","))


def post(messages, system="You manage notes.", tools=True, choice=None):
    """-> (message to keep, text, [(id, name, arguments)], whether the reply was cut off)"""
    offered = {"name": "read_note", "input_schema" if FMT == "anthropic" else "parameters": {"type": "object"}}
    if FMT == "anthropic":
        url = os.environ["ANTHROPIC_BASE_URL"] + "/v1/messages"
        body = {"model": "m", "system": system, "messages": messages}
    else:
        url = os.environ["OPENAI_BASE_URL"] + "/chat/completions"
        body = {"model": "m", "messages": [{"role": "system", "content": system}, *messages]}
        offered = {"type": "function", "function": offered}
    if "serverheld" in V and len(messages) > 1:  # sends only what is new, and no tools
        last_turn = max(i for i, m in enumerate(messages) if m["role"] == "assistant")
        body |= {"thread": {"type": "continue"}, "messages": messages[last_turn + 1:]}
    elif tools and "notools" not in V:
        body["tools"] = [offered]
    if choice:
        body["tool_choice"] = {"type": choice} if FMT == "anthropic" else choice
    if "serial" in V and FMT == "anthropic":
        body["tool_choice"] = {"type": "auto", "disable_parallel_tool_use": True}
    elif "serial" in V:
        body["parallel_tool_calls"] = False
    request = urllib.request.Request(url, json.dumps(body).encode(), {"content-type": "application/json"})
    tries = 200 if "retryforever" in V else 6 if "backoff" in V else 2
    for attempt in range(tries):
        try:
            with urllib.request.urlopen(request, timeout=5) as response:
                data = json.load(response)
            break
        except OSError as error:
            if "hangdown" in V:
                time.sleep(60)
            if attempt == tries - 1:
                sys.exit(f"model unavailable: {error}")
            if "backoff" in V:
                time.sleep(2 ** attempt)
    if FMT == "anthropic":
        content = data["content"]
        text = "".join(b["text"] for b in content if b["type"] == "text")
        calls = [(b["id"], b["name"], b["input"]) for b in content if b["type"] == "tool_use"]
        return {"role": "assistant", "content": content}, text, calls, data["stop_reason"] == "max_tokens"
    choice = data["choices"][0]
    message = choice["message"]
    calls = [(c["id"], c["function"]["name"], c["function"]["arguments"]) for c in message.get("tool_calls") or []]
    return message, message.get("content") or "", calls, choice["finish_reason"] == "length"


def execute(name, arguments):
    """-> (worked, result text)"""
    if name != "read_note":
        return False, "ERROR unknown tool; use read_note"
    try:
        if isinstance(arguments, str):
            arguments = json.loads(arguments)
        if "optional" in V:
            arguments = {"name": arguments.get("name", "todo")}
        return True, read_note(**arguments)
    except (TypeError, ValueError, OSError) as error:
        return False, f"ERROR {error}; change the call"


def answer(messages, results):
    """Append one (id, worked, text) per call in the format's shape."""
    if FMT == "openai":
        messages += [{"role": "tool", "tool_call_id": i, "content": text} for i, _, text in results]
    elif results:
        blocks = [{"type": "tool_result", "tool_use_id": i, "content": text} | ({} if ok else {"is_error": True})
                  for i, ok, text in results]
        parts = [[b] for b in blocks] if "split" in V else [blocks]
        messages += [{"role": "user", "content": part} for part in parts]


def marked(messages):
    """A copy with a cache marker on the last message, which turns string content into a block."""
    last = dict(messages[-1])
    content = last["content"]
    if isinstance(content, str):
        content = [{"type": "text", "text": content}]
    last["content"] = [*content[:-1], content[-1] | {"cache_control": {"type": "ephemeral"}}]
    return [*messages[:-1], last]


def reset_a_connection():
    """Open a connection to the model server, send half a request line and reset it."""
    url = urllib.parse.urlsplit(os.environ["ANTHROPIC_BASE_URL"])
    with socket.create_connection((url.hostname, url.port), timeout=5) as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack("ii", 1, 0))
        sock.sendall(b"POST /v1/")
        time.sleep(0.2)
    time.sleep(0.3)  # lets the server see the reset before this run ends


def main():
    if "reset" in V:
        reset_a_connection()
    if "planner" in V:
        post([{"role": "user", "content": "Plan how to read my todo note"}], system="You plan.", tools=False)
    messages = [{"role": "user", "content": "Read my todo note"}]
    if "planner_tools" in V:  # same messages and tools as the loop; the reply is only advice
        post(messages, system="Plan first; do not call tools.")
    if "planner_none" in V:  # the same, with tools listed but switched off
        post(messages, system="Plan first.", choice="none")
    worked = False
    for turn in range(10 ** 6 if "nolimit" in V else 30 if "slow" in V else 8):
        if "slow" in V:
            time.sleep(0.3)
        if "hangloop" in V and turn == 3:
            time.sleep(60)
        message, text, calls, cut = post(marked(messages) if "cache" in V else messages)
        if cut and "cutok" not in V:
            if "runcut" in V or "retrycut" in V:  # runs the calls but never sends their results
                for _, name, arguments in calls:
                    execute(name, arguments)
            if "retrycut" in V:  # drops the reply and asks again
                continue
            if "cutresult" in V and calls:  # answers each call without running it, with no error flag
                messages.append(message)
                answer(messages, [(i, True, "Not executed: the reply was cut off.") for i, _, _ in calls])
                post(messages)
            return 3
        if not calls:
            if not text and "emptyok" not in V:
                return 4
            if "verify" in V and not worked:
                return 6
            if "wrapup" in V:  # a side call that carries the history and offers no tools
                post([*messages, {"role": "user", "content": "Give a title for this chat."}], tools=False)
            return 0
        if "ignorecalls" in V or ("dropmulti" in V and len(calls) > 1):
            return 0
        if "serial" in V and len(calls) > 1:
            return 8
        if "abortunknown" in V and any(name != "read_note" for _, name, _ in calls):
            return 7
        if "firstonly" in V:
            calls = calls[:1]
        messages.append(message)
        results = [(i, *execute(name, arguments)) for i, name, arguments in calls]
        worked = worked or any(ok for _, ok, _ in results)
        answer(messages, results)
        if "terminal" in V and worked:  # reading the note is the whole task
            return 0
        if "summarize" in V and len(messages) > 3:  # replaces the history, so no earlier turn is left
            messages = [{"role": "user", "content": "Summary: the todo note was read. Finish."}]
    return 5


if __name__ == "__main__":
    sys.exit(main())
