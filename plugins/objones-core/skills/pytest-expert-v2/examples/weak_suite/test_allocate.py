"""Use when tests pass but you doubt them, because they assert a type, a length, a
total or the code's own formula again: replace those checks with values worked from
the rules, on inputs where a plausible wrong rule gives a different answer.
"""
import pytest
from allocate import allocate
from hypothesis import example, given, settings
from hypothesis import strategies as st


@pytest.mark.parametrize(
    "total, weights, shares",
    [
        # exact shares 1.5, 0.5, 2.5, 0.5: all tie, so position decides and weight does not
        pytest.param(5, [3, 1, 5, 1], [2, 1, 2, 0], id="tie-goes-to-earlier"),
        # exact shares 1.4, 2.8, 2.8: two cents are left over, not one
        pytest.param(7, [1, 2, 2], [1, 3, 3], id="two-leftovers"),
        # exact shares 5.5, 2.75, 2.75: the largest weight gets no extra cent
        pytest.param(11, [2, 1, 1], [5, 3, 3], id="remainder-beats-weight"),
        pytest.param(-1, [1, 1], [-1, 0], id="refund-mirrors-charge"),
        pytest.param(5, [0, 1], [0, 5], id="zero-weight"),
    ],
)
def test_known_splits(total, weights, shares):
    assert allocate(total, weights) == shares


@given(
    st.integers(-10**20, 10**20),  # the rules give no bound on the total
    st.lists(st.integers(0, 50), min_size=1, max_size=8).filter(any),
)
@example(10**20, [1, 1, 1])  # past 2**53, where float arithmetic loses cents
@settings(derandomize=True)  # the same inputs on every run
def test_split_is_exact_and_fair(total, weights):
    shares = allocate(total, weights)
    assert sum(shares) == total
    for share, weight in zip(shares, weights, strict=True):
        # less than one cent from the exact share, in integers
        assert abs(share * sum(weights) - total * weight) < sum(weights)


# This one could already fail for a real bug, so the repair left it alone.
@pytest.mark.parametrize("weights", [[], [0, 0], [2, -1]])
def test_rejects_unusable_weights(weights):
    with pytest.raises(ValueError):
        allocate(100, weights)
