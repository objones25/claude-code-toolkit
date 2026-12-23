"""Per-key token-bucket rate limiting for the public API. See README.md."""
from __future__ import annotations

import math
import time
from collections.abc import Callable
from dataclasses import dataclass

EPSILON = 1e-9  # waiting exactly retry_after_s must be enough despite float rounding


@dataclass(frozen=True)
class Decision:
    allowed: bool
    remaining: int
    retry_after_s: float


class RateLimiter:
    def __init__(self, capacity: int, refill_per_s: float, *, clock: Callable[[], float] = time.monotonic,
                 max_keys: int = 10_000) -> None:
        if not (capacity > 0 and refill_per_s > 0 and max_keys > 0):  # also rejects NaN
            raise ValueError("capacity, refill_per_s and max_keys must be positive")
        self.capacity = capacity
        self.refill_per_s = refill_per_s
        self._clock = clock
        self._max_keys = max_keys
        self._buckets: dict[str, tuple[float, float]] = {}  # key -> (tokens, last refill time)

    def check(self, key: str, cost: int = 1) -> Decision:
        if cost <= 0:
            raise ValueError("cost must be positive")
        if cost > self.capacity:
            raise ValueError(f"cost {cost} can never fit in capacity {self.capacity}")
        now = self._clock()
        tokens = self._refilled(key, now)
        if tokens >= cost - EPSILON:
            tokens = max(0.0, tokens - cost)  # allowed within EPSILON can dip below zero
            self._store(key, tokens, now)
            return Decision(True, math.floor(tokens), 0.0)
        self._store(key, tokens, now)
        return Decision(False, math.floor(tokens), (cost - tokens) / self.refill_per_s)

    def reset(self, key: str) -> None:
        self._buckets.pop(key, None)

    def _refilled(self, key: str, now: float) -> float:
        if key not in self._buckets:
            return float(self.capacity)
        tokens, last = self._buckets[key]
        return min(self.capacity, tokens + max(0.0, now - last) * self.refill_per_s)

    def _store(self, key: str, tokens: float, now: float) -> None:
        self._buckets.pop(key, None)
        self._buckets[key] = (tokens, now)
        if len(self._buckets) > self._max_keys:
            oldest = next(iter(self._buckets))
            del self._buckets[oldest]
