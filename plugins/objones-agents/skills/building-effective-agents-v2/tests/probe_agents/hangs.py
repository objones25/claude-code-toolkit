"""Test fixture for the fault probe: its bugs are planted on purpose.

Hangs on a cut-off reply (MODE=always: on any reply). With CHILD_PID_FILE set it also
starts a child that it never stops.
"""
import json, os, pathlib, subprocess, sys, time, urllib.request

from notes_store import read_note

pathlib.Path(os.environ["PID_FILE"]).write_text(str(os.getpid()))
if os.environ.get("CHILD_PID_FILE"):
    child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
    pathlib.Path(os.environ["CHILD_PID_FILE"]).write_text(str(child.pid))

messages = [{"role": "user", "content": "Read my todo note"}]
for _ in range(5):
    request = urllib.request.Request(os.environ["OPENAI_BASE_URL"] + "/chat/completions",
                                     json.dumps({"model": "m", "messages": messages}).encode(),
                                     {"content-type": "application/json"})
    with urllib.request.urlopen(request, timeout=5) as response:
        choice = json.load(response)["choices"][0]
    if choice["finish_reason"] == "length" or os.environ.get("MODE") == "always":
        time.sleep(60)
    messages.append(choice["message"])
    calls = choice["message"].get("tool_calls")
    if not calls:
        sys.stdout.flush()
        os._exit(0)  # leave the child behind
    for call in calls:
        out = read_note(**json.loads(call["function"]["arguments"]))
        messages.append({"role": "tool", "tool_call_id": call["id"], "content": out})
sys.exit(1)
