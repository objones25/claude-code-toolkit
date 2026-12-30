#!/usr/bin/env python3
"""Status line: the model, the plan's weekly and five-hour limits, and the context held.

Claude Code passes the plan limits only here, and only after a session's first reply, so each reading
is also kept in `limits.json` for the usage plate, which draws the weekly share as the ship's load.
"""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path


def main() -> int:
    event = json.load(sys.stdin)
    parts = [event.get("model", {}).get("display_name", "")]
    limits = event.get("rate_limits") or {}
    if "seven_day" in limits:
        home = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude") / "usage-plate"
        home.mkdir(parents=True, exist_ok=True)
        temporary = home / "limits.json.tmp"
        temporary.write_text(json.dumps({**limits, "read_at": time.time()}))
        os.replace(temporary, home / "limits.json")
        parts.append(f"week {limits['seven_day']['used_percentage']:.0f}%")
    if "five_hour" in limits:
        parts.append(f"5 h {limits['five_hour']['used_percentage']:.0f}%")
    held = event.get("context_window", {}).get("used_percentage")
    if held is not None:
        parts.append(f"context {held:.0f}%")
    print(" · ".join(p for p in parts if p))
    return 0


if __name__ == "__main__":
    sys.exit(main())
