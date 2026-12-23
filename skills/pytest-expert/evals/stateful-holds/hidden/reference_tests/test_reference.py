"""Reference suite: proves every hidden mutant can be killed from the README alone."""
from __future__ import annotations

import pytest

from stockroom import HoldExpired, InsufficientStock, Inventory, RequestConflict


class FakeClock:
    def __init__(self) -> None:
        self.t = 1000.0

    def now(self) -> float:
        return self.t


@pytest.fixture
def clock() -> FakeClock:
    return FakeClock()


@pytest.fixture
def inv(clock: FakeClock) -> Inventory:
    inventory = Inventory(clock, hold_seconds=60)
    inventory.add_stock("apple", 10)
    inventory.add_stock("pear", 5)
    return inventory


def test_hold_expires_exactly_at_expires_at(inv, clock):
    hold = inv.hold("apple", 3, "r1")
    clock.t = hold.expires_at - 0.001
    assert inv.available("apple") == 7
    clock.t = hold.expires_at
    assert inv.available("apple") == 10


def test_available_drops_expired_holds_without_other_calls(inv, clock):
    inv.hold("apple", 4, "r1")
    clock.t += 61
    assert inv.available("apple") == 10


def test_retry_returns_the_same_hold(inv):
    first = inv.hold("apple", 2, "r1")
    assert inv.hold("apple", 2, "r1") == first
    assert inv.available("apple") == 8


def test_reused_request_with_other_qty_conflicts(inv):
    inv.hold("apple", 2, "r1")
    with pytest.raises(RequestConflict):
        inv.hold("apple", 3, "r1")
    with pytest.raises(RequestConflict):
        inv.hold("pear", 2, "r1")
    assert inv.available("apple") == 8


def test_hold_of_exactly_what_is_available(inv):
    inv.hold("apple", 10, "r1")
    assert inv.available("apple") == 0
    with pytest.raises(InsufficientStock):
        inv.hold("apple", 1, "r2")


def test_expired_request_id_can_be_reused(inv, clock):
    old = inv.hold("apple", 2, "r1")
    clock.t += 60
    new = inv.hold("apple", 5, "r1")
    assert new.hold_id != old.hold_id
    assert (new.qty, inv.available("apple")) == (5, 5)


def test_release_expired_returns_false_and_unknown_raises(inv, clock):
    hold = inv.hold("apple", 2, "r1")
    clock.t += 60
    assert inv.release(hold.hold_id) is False
    with pytest.raises(KeyError):
        inv.release("h99")
    live = inv.hold("apple", 1, "r2")
    assert inv.release(live.hold_id) is True
    with pytest.raises(KeyError):
        inv.release(live.hold_id)
    assert inv.available("apple") == 10


def test_commit_expired_raises_and_keeps_stock(inv, clock):
    hold = inv.hold("apple", 2, "r1")
    clock.t += 60
    with pytest.raises(HoldExpired):
        inv.commit(hold.hold_id)
    assert inv.on_hand("apple") == 10


def test_commit_removes_the_hold(inv):
    hold = inv.hold("apple", 3, "r1")
    inv.commit(hold.hold_id)
    assert (inv.on_hand("apple"), inv.available("apple"), inv.holds_for("apple")) == (7, 7, [])
    with pytest.raises(KeyError):
        inv.commit(hold.hold_id)


def test_ids_are_never_reused(inv):
    a = inv.hold("apple", 1, "r1")
    b = inv.hold("apple", 1, "r2")
    inv.release(a.hold_id)
    c = inv.hold("apple", 1, "r3")
    assert [a.hold_id, b.hold_id, c.hold_id] == ["h1", "h2", "h3"]
    assert inv.available("apple") == 8


def test_failed_hold_changes_nothing(inv):
    with pytest.raises(InsufficientStock):
        inv.hold("apple", 11, "r1")
    assert inv.hold("apple", 1, "r2").hold_id == "h1"


def test_hold_seconds_is_used(clock):
    inv = Inventory(clock, hold_seconds=5)
    inv.add_stock("apple", 1)
    assert inv.hold("apple", 1, "r1").expires_at == clock.t + 5


def test_add_stock_rejects_zero(inv):
    with pytest.raises(ValueError):
        inv.add_stock("apple", 0)
    assert inv.on_hand("apple") == 10


def test_available_is_per_sku(inv):
    inv.hold("pear", 5, "r1")
    assert (inv.available("apple"), inv.available("pear")) == (10, 0)


def test_holds_for_orders_ties_by_number(clock):
    inv = Inventory(clock, hold_seconds=60)
    inv.add_stock("apple", 20)
    ids = [inv.hold("apple", 1, f"r{i}").hold_id for i in range(12)]
    assert [h.hold_id for h in inv.holds_for("apple")] == ids
