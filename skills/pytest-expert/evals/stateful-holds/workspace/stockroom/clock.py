"""Time source, so holds can be tested without waiting."""
from __future__ import annotations

import time
from typing import Protocol


class Clock(Protocol):
    def now(self) -> float:
        """Seconds since some fixed point; only differences matter."""
        ...


class SystemClock:
    def now(self) -> float:
        return time.monotonic()
