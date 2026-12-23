"""Stock levels and time-limited holds for an online shop. See README.md for the contract."""
from __future__ import annotations

from dataclasses import dataclass

from stockroom.clock import Clock, SystemClock


class InsufficientStock(Exception):
    """A hold asked for more than is available."""


class RequestConflict(Exception):
    """A request id was reused with a different sku or quantity."""


class HoldExpired(Exception):
    """The hold ran out before it was committed."""


@dataclass(frozen=True)
class Hold:
    hold_id: str
    sku: str
    qty: int
    request_id: str
    expires_at: float


class Inventory:
    def __init__(self, clock: Clock | None = None, *, hold_seconds: float = 900.0) -> None:
        if hold_seconds <= 0:
            raise ValueError("hold_seconds must be positive")
        self._clock = clock or SystemClock()
        self._hold_seconds = hold_seconds
        self._on_hand: dict[str, int] = {}
        self._holds: dict[str, Hold] = {}
        self._expired: dict[str, Hold] = {}  # expired, not yet released or committed
        self._next_id = 1

    def add_stock(self, sku: str, qty: int) -> None:
        if qty <= 0:
            raise ValueError("qty must be positive")
        self._on_hand[sku] = self._on_hand.get(sku, 0) + qty

    def on_hand(self, sku: str) -> int:
        return self._on_hand.get(sku, 0)

    def available(self, sku: str) -> int:
        self._purge()
        held = sum(h.qty for h in self._holds.values() if h.sku == sku)
        return self.on_hand(sku) - held

    def hold(self, sku: str, qty: int, request_id: str) -> Hold:
        if qty <= 0:
            raise ValueError("qty must be positive")
        self._purge()
        existing = self._find_request(request_id)
        if existing is not None:
            if (existing.sku, existing.qty) != (sku, qty):
                raise RequestConflict(request_id)
            return existing
        if qty > self.available(sku):
            raise InsufficientStock(f"{sku}: wanted {qty}, {self.available(sku)} available")
        hold = Hold(f"h{self._next_id}", sku, qty, request_id, self._clock.now() + self._hold_seconds)
        self._next_id += 1
        self._holds[hold.hold_id] = hold
        return hold

    def release(self, hold_id: str) -> bool:
        """Give a hold's stock back. False if it had already expired."""
        self._purge()
        if hold_id in self._expired:
            del self._expired[hold_id]
            return False
        if hold_id not in self._holds:
            raise KeyError(hold_id)
        del self._holds[hold_id]
        return True

    def commit(self, hold_id: str) -> None:
        """Turn a hold into a sale: the stock leaves on-hand for good."""
        self._purge()
        if hold_id in self._expired:
            del self._expired[hold_id]
            raise HoldExpired(hold_id)
        if hold_id not in self._holds:
            raise KeyError(hold_id)
        hold = self._holds[hold_id]
        self._on_hand[hold.sku] -= hold.qty
        del self._holds[hold_id]

    def holds_for(self, sku: str) -> list[Hold]:
        self._purge()
        return sorted((h for h in self._holds.values() if h.sku == sku), key=lambda h: (h.expires_at, int(h.hold_id[1:])))

    def _find_request(self, request_id: str) -> Hold | None:
        return next((h for h in self._holds.values() if h.request_id == request_id), None)

    def _active(self, hold: Hold) -> bool:
        return self._clock.now() < hold.expires_at

    def _purge(self) -> None:
        for hold_id in [i for i, h in self._holds.items() if not self._active(h)]:
            self._expired[hold_id] = self._holds.pop(hold_id)
