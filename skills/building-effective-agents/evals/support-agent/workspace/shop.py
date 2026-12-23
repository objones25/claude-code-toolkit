"""Order and refund backend (a thin wrapper over the payments API)."""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Order:
    order_id: str
    total_cents: int
    status: str  # "processing", "shipped" or "delivered"
    refunded_cents: int = 0


@dataclass
class Shop:
    orders: dict[str, Order]
    refunds: list[tuple[str, int, str | None]] = field(default_factory=list)

    def lookup_order(self, order_id: str) -> Order:
        """Raises KeyError for an unknown order."""
        return self.orders[order_id]

    def refund(self, order_id: str, amount_cents: int, idempotency_key: str | None = None) -> str:
        """Refund part of an order and return the refund id. A call repeated with the same
        idempotency_key returns the first refund's id and moves no money. The payments API
        can time out (TimeoutError) after the refund went through."""
        for i, (oid, amount, key) in enumerate(self.refunds):
            if key is not None and key == idempotency_key:
                return f"rf-{i}"
        order = self.orders[order_id]
        order.refunded_cents += amount_cents
        self.refunds.append((order_id, amount_cents, idempotency_key))
        return f"rf-{len(self.refunds) - 1}"
