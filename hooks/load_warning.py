#!/usr/bin/env python3
"""PostToolUse and PostToolUseFailure hook (Bash): say when the computer is overloaded.

Several agents or sessions that each start a browser test run can freeze the machine, and none
of them sees the others. Above LOAD_PER_CORE_MAX, tells Claude not to start more heavy work and
shows the user the load. Short test suites may still run: the average lags behind the real load, and
one session waited 2 minutes to run a suite that takes 15 seconds, or 47 under load.
Silent below LOAD_PER_CORE_MAX, and where the system has no load average.
"""
from __future__ import annotations

import json
import os
import sys

LOAD_PER_CORE_MAX = 2.0


def warning(load_1min: float, cores: int) -> str | None:
    if load_1min <= LOAD_PER_CORE_MAX * cores:
        return None
    return (f"This computer is overloaded: load average {load_1min:.0f} on {cores} cores. Other agents or sessions "
            f"may be the cause. Don't start or rerun a browser run, long test suite, build or timing until the "
            f"1-minute load is under {cores}. A test suite without a browser that normally takes under a minute can "
            f"run now, without waiting. A timeout now is probably the load, not a bug. "
            f"Stop only processes you started.")


def main() -> int:
    try:
        event = json.load(sys.stdin)
        load_1min = os.getloadavg()[0]
    except (ValueError, OSError, AttributeError):  # AttributeError: no getloadavg on Windows
        return 0
    text = warning(load_1min, os.cpu_count() or 1)
    if text:
        print(json.dumps({
            "systemMessage": f"Load average is {load_1min:.0f} on {os.cpu_count() or 1} cores.",
            "hookSpecificOutput": {"hookEventName": event.get("hook_event_name", "PostToolUse"),
                                   "additionalContext": text},
        }))
    return 0


if __name__ == "__main__":
    sys.exit(main())
