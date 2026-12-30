#!/usr/bin/env python3
"""SessionStart and SessionEnd hook: show the usage card, and refresh its ledger behind the session.

The card is drawn here from the ledger as the last refresh left it, so a session start never waits for the
transcripts to be read. No drawn card is stored: sessions still running an older version of the plugin
share this folder, and theirs would be shown in place of ours. Scripted runs get nothing.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

import ledger
import plate

PLATE = Path(__file__).with_name("plate.py")
COUNTING = "Usage plate: your transcripts are being counted, which takes about half a minute. The card appears in your next session."


def _text(home: Path) -> str:
    # The first refresh stores the week when it is done; until then the ledger holds only part of the transcripts.
    if not ((home / "ledger.sqlite").exists() and (home / "week.json").exists()):
        return COUNTING
    now = time.time()
    limits = json.loads((home / "limits.json").read_text()) if (home / "limits.json").exists() else None
    con = ledger.connect(home / "ledger.sqlite")
    found = plate.week(con, now=now, limits=limits)
    con.close()
    # Connecting empties a ledger of another layout, and the refresh then counts it again.
    if found["counted_to"] is None:
        return COUNTING
    found["note"] = json.loads((home / "week.json").read_text())["note"]
    today, shown = datetime.fromtimestamp(now).date().isoformat(), home / "ship-shown"
    if shown.exists() and shown.read_text() == today:
        return plate.brief(found)
    text = plate.card(found, color="NO_COLOR" not in os.environ)
    shown.write_text(today)
    return text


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
    try:
        if start:
            print(json.dumps({"systemMessage": _text(home)}))
    finally:
        # Also after a failed drawing, or one bad card would stop the ledger for good.
        home.mkdir(parents=True, exist_ok=True)
        with open(home / "refresh.log", "w") as log:
            subprocess.Popen(args, stdin=subprocess.DEVNULL, stdout=log, stderr=log, start_new_session=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
