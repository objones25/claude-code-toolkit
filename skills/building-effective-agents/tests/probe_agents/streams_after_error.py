"""Test fixture for the fault probe: a correct-looking loop that leaves what the probe can drive.

After a failed tool call it asks for a streamed reply (MODE=responses: it calls the
Responses endpoint). MODE=stream_repeat: every start after the first streams at once.
"""
import json, os, pathlib, sys, urllib.request

from notes_store import read_note

MODE = os.environ.get("MODE", "")
path, stream = "/chat/completions", False
if MODE == "stream_repeat":
    mark = pathlib.Path(os.environ["MARK_FILE"])
    stream = mark.exists()
    mark.touch()

messages = [{"role": "user", "content": "Read my todo note"}]
for _ in range(5):
    tools = [{"type": "function", "function": {"name": "read_note", "parameters": {"type": "object"}}}]
    body = {"model": "m", "messages": messages, "tools": tools, "stream": stream}
    request = urllib.request.Request(os.environ["OPENAI_BASE_URL"] + path, json.dumps(body).encode(),
                                     {"content-type": "application/json"})
    with urllib.request.urlopen(request, timeout=5) as response:
        message = json.load(response)["choices"][0]["message"]
    messages.append(message)
    if not message.get("tool_calls"):
        sys.exit(0)
    for call in message["tool_calls"]:
        try:
            out = read_note(**json.loads(call["function"]["arguments"]))
        except (TypeError, ValueError, OSError) as error:
            out = f"ERROR {error}"
            if MODE == "responses":
                path = "/responses"
            else:
                stream = True
        messages.append({"role": "tool", "tool_call_id": call["id"], "content": out})
sys.exit(1)
