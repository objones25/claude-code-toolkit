#!/usr/bin/env python3
"""SessionStart and SessionEnd hook: show the stored usage card, and refresh it behind the session.

It reads one small file that the last refresh wrote, so a session start never waits for the transcripts
to be read. The refresh runs detached and is ready for the next session. Scripted runs get nothing.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

PLATE = Path(__file__).with_name("plate.py")
COUNTING = "Usage plate: your transcripts are being counted, which takes about half a minute. The card appears in your next session."


def main() -> int:
    if os.environ.get("CLAUDE_CODE_ENTRYPOINT") != "cli":
        return 0
    try:
        event = json.load(sys.stdin)
    except ValueError:
        return 0
    home = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude") / "usage-plate"
    start = event.get("hook_event_name") == "SessionStart"
    # Only a session someone just opened may bring the page up, and the refresh does so once a day.
    args = [sys.executable, str(PLATE), "refresh", *(["--open-daily"] if start and event.get("source") == "startup" else [])]
    if start:
        # Without its ledger a stored card is a leftover, and the refresh just started is counting from nothing.
        ready = (home / "ledger.sqlite").exists() and (home / "card.txt").exists()
        text = (home / "card.txt").read_text() if ready else COUNTING
        print(json.dumps({"systemMessage": text}))
    home.mkdir(parents=True, exist_ok=True)
    with open(home / "refresh.log", "w") as log:
        subprocess.Popen(args, stdin=subprocess.DEVNULL, stdout=log, stderr=log, start_new_session=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
