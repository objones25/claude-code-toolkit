"""Test fixture for the fault probe: its bugs are planted on purpose.

MODE unset: dies before calling a model. MODE=after_request: a clean run exits 1.
MODE=silent_repeat: every start after the first exits without calling a model.
"""
import json, os, pathlib, sys, urllib.request

MODE = os.environ.get("MODE", "")
if not MODE:
    1 / 0
if MODE == "silent_repeat":
    mark = pathlib.Path(os.environ["MARK_FILE"])
    if mark.exists():
        sys.exit(0)
    mark.touch()
request = urllib.request.Request(os.environ["OPENAI_BASE_URL"] + "/chat/completions",
                                 json.dumps({"model": "m", "messages": []}).encode(),
                                 {"content-type": "application/json"})
with urllib.request.urlopen(request, timeout=5):
    pass
sys.exit(1 if MODE == "after_request" else 0)
