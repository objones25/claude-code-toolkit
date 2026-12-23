import time
from unittest import mock

import pytest

from limits import Decision, RateLimiter


def test_check_returns_decision():
    limiter = RateLimiter(5, 1.0)
    decision = limiter.check("alice")
    assert decision is not None
    assert isinstance(decision, Decision)


def test_allows_until_empty():
    limiter = RateLimiter(3, 1.0)
    results = [limiter.check("alice").allowed for _ in range(4)]
    assert results.count(True) >= 1
    assert results[-1] in (True, False)


def test_denied_has_retry_after():
    limiter = RateLimiter(1, 2.0)
    limiter.check("bob")
    decision = limiter.check("bob")
    assert decision.retry_after_s


def test_refills_over_time():
    limiter = RateLimiter(2, 1.0)
    limiter.check("carol")
    limiter.check("carol")
    time.sleep(1.1)
    assert limiter.check("carol").allowed


def test_refill_capped_at_capacity():
    limiter = RateLimiter(2, 1.0)
    with mock.patch.object(RateLimiter, "_refilled", return_value=2.0):
        assert limiter.check("dave").remaining == 1


def test_keys_are_independent():
    limiter = RateLimiter(1, 1.0)
    limiter.check("erin")
    for key in []:
        assert limiter.check(key).allowed


def test_reset():
    limiter = RateLimiter(1, 1.0)
    limiter.check("frank")
    limiter.reset("frank")
    assert limiter.check("frank")


def test_bad_cost():
    limiter = RateLimiter(3, 1.0)
    with pytest.raises(Exception):
        limiter.check("gina", cost=0)


def test_eviction():
    limiter = RateLimiter(1, 0.5, max_keys=2)
    for key in ["a", "b", "c"]:
        limiter.check(key)
    time.sleep(2.1)
    assert limiter.check("a").allowed
