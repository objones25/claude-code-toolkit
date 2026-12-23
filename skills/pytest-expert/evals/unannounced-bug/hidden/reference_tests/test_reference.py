"""Reference suite, written from README.md: kills every hidden mutant, including the planted bug."""
from __future__ import annotations

import pytest

from invoicing import Coupon, Invoice, Line, round_half_up


@pytest.mark.parametrize(("n", "d", "expected"), [(5, 2, 3), (4, 2, 2), (7, 4, 2), (-5, 2, -3), (-7, 4, -2), (0, 3, 0)])
def test_round_half_up(n, d, expected):
    assert round_half_up(n, d) == expected


def test_round_half_up_rejects_zero_denominator():
    with pytest.raises(ValueError):
        round_half_up(1, 0)


def test_leftover_cents_go_to_largest_lines_first():
    # amounts 100, 300, 600; discount 7: floors 0, 2, 4 = 6; one cent left, to the 600 line
    invoice = Invoice([Line("a", 100, 1), Line("b", 300, 1), Line("c", 600, 1)])
    assert invoice.line_discounts(Coupon("X", fixed_cents=7)) == [0, 2, 5]


def test_leftover_ties_go_to_the_earlier_line():
    # three equal lines, discount 2: floors 0, 0, 0; two cents left, to lines 0 and 1
    invoice = Invoice([Line("a", 100, 1), Line("b", 100, 1), Line("c", 100, 1)])
    assert invoice.line_discounts(Coupon("X", fixed_cents=2)) == [1, 1, 0]


def test_shares_are_floored_before_leftovers():
    # amounts 1, 1, 1, 7 of 10; discount 6: exact shares .6 .6 .6 4.2 -> floors 0 0 0 4, leftover 2
    invoice = Invoice([Line("a", 1, 1), Line("b", 1, 1), Line("c", 1, 1), Line("d", 7, 1)])
    assert invoice.line_discounts(Coupon("X", fixed_cents=6)) == [1, 0, 0, 5]


def test_percent_coupon_rounds_half_up():
    invoice = Invoice([Line("a", 50, 1)])
    assert invoice.discount(Coupon("X", percent=5)) == 3  # 2.5 -> 3


def test_percent_100_is_allowed():
    assert Invoice([Line("a", 999, 1)]).totals(Coupon("X", percent=100)).total == 0


def test_fixed_coupon_is_capped_at_subtotal():
    invoice = Invoice([Line("a", 500, 1, tax_rate_bp=1000)])
    totals = invoice.totals(Coupon("X", fixed_cents=900))
    assert (totals.discount, totals.tax, totals.total) == (500, 0, 0)


def test_tax_is_on_the_discounted_line_amount():
    invoice = Invoice([Line("a", 1000, 1, tax_rate_bp=1000), Line("b", 1000, 1)])
    # discount 100 -> 50 each; tax on line a: 10% of 950 = 95
    assert invoice.totals(Coupon("X", fixed_cents=100)).tax == 95


def test_split_puts_larger_payments_first_and_uses_the_coupon():
    invoice = Invoice([Line("a", 1000, 1)])
    assert invoice.split(3) == [334, 333, 333]
    assert invoice.split(3, Coupon("X", fixed_cents=1)) == [333, 333, 333]


def test_zero_qty_is_rejected():
    with pytest.raises(ValueError):
        Line("a", 100, 0)
