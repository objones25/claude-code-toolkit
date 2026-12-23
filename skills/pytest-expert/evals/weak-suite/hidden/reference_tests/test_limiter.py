"""Reference suite: kills every hidden mutant with a fake clock, no sleeping."""
import pytest

from limits import RateLimiter


class Clock:
    def __init__(self):
        self.t = 100.0

    def __call__(self):
        return self.t


@pytest.fixture
def clock():
    return Clock()


def drain(limiter, key, n):
    return [limiter.check(key).allowed for _ in range(n)]


def test_spends_down_to_zero_then_denies(clock):
    limiter = RateLimiter(3, 1.0, clock=clock)
    assert drain(limiter, "a", 4) == [True, True, True, False]


def test_remaining_is_floored(clock):
    limiter = RateLimiter(3, 1.0, clock=clock)
    drain(limiter, "a", 3)
    clock.t += 1.6
    assert limiter.check("a").remaining == 0  # 1.6 - 1 = 0.6 -> 0


def test_refill_is_capped(clock):
    limiter = RateLimiter(2, 1.0, clock=clock)
    limiter.check("a")
    clock.t += 100
    assert drain(limiter, "a", 3) == [True, True, False]


def test_clock_going_backwards_refills_nothing(clock):
    limiter = RateLimiter(2, 1.0, clock=clock)
    drain(limiter, "a", 1)
    clock.t -= 10
    assert limiter.check("a").remaining == 0


def test_denied_check_spends_nothing_and_retry_after_is_exact(clock):
    limiter = RateLimiter(4, 2.0, clock=clock)
    assert limiter.check("a", cost=3).remaining == 1
    denied = limiter.check("a", cost=3)
    assert (denied.allowed, denied.remaining, denied.retry_after_s) == (False, 1, 1.0)
    clock.t += 1.0
    assert limiter.check("a", cost=3).allowed


def test_denied_check_does_not_double_count_refill(clock):
    limiter = RateLimiter(2, 1.0, clock=clock)
    drain(limiter, "a", 2)
    clock.t += 0.5
    assert not limiter.check("a").allowed
    clock.t += 0.5
    decision = limiter.check("a")
    assert (decision.allowed, decision.remaining) == (True, 0)
    assert not limiter.check("a").allowed


@pytest.mark.parametrize("cost", [0, -1, 5])
def test_bad_cost_is_rejected(clock, cost):
    with pytest.raises(ValueError, match="cost"):
        RateLimiter(4, 1.0, clock=clock).check("a", cost=cost)


def test_reset_refills(clock):
    limiter = RateLimiter(1, 1.0, clock=clock)
    limiter.check("a")
    limiter.reset("a")
    assert limiter.check("a").allowed


def test_keys_are_independent(clock):
    limiter = RateLimiter(1, 1.0, clock=clock)
    assert drain(limiter, "a", 2) == [True, False]
    assert limiter.check("b").allowed


def test_least_recently_used_key_is_forgotten(clock):
    limiter = RateLimiter(1, 0.001, clock=clock, max_keys=2)
    limiter.check("a")
    limiter.check("b")
    limiter.check("a")  # a is now the most recently used
    limiter.check("c")  # evicts b
    assert limiter.check("b").allowed  # forgotten, so full again
    limiter2 = RateLimiter(1, 0.001, clock=clock, max_keys=2)
    limiter2.check("x")
    limiter2.check("y")
    assert not limiter2.check("x").allowed  # two keys fit, nothing forgotten
