"""Invoice totals with coupons and per-line tax. See README.md for the rules."""
from __future__ import annotations

from dataclasses import dataclass

from invoicing.money import round_half_up


@dataclass(frozen=True)
class Line:
    sku: str
    unit_cents: int
    qty: int
    tax_rate_bp: int = 0  # basis points: 825 is 8.25%

    def __post_init__(self) -> None:
        if self.qty <= 0:
            raise ValueError("qty must be positive")
        if self.unit_cents < 0 or self.tax_rate_bp < 0:
            raise ValueError("price and tax rate cannot be negative")

    @property
    def amount(self) -> int:
        return self.unit_cents * self.qty


@dataclass(frozen=True)
class Coupon:
    code: str
    percent: int | None = None
    fixed_cents: int | None = None

    def __post_init__(self) -> None:
        if (self.percent is None) == (self.fixed_cents is None):
            raise ValueError("a coupon has exactly one of percent and fixed_cents")
        if self.percent is not None and not 0 < self.percent <= 100:
            raise ValueError("percent must be in 1..100")
        if self.fixed_cents is not None and self.fixed_cents <= 0:
            raise ValueError("fixed_cents must be positive")


@dataclass(frozen=True)
class Totals:
    subtotal: int
    discount: int
    tax: int
    total: int


class Invoice:
    def __init__(self, lines: list[Line]) -> None:
        if not lines:
            raise ValueError("an invoice needs at least one line")
        self.lines = list(lines)

    def subtotal(self) -> int:
        return sum(line.amount for line in self.lines)

    def discount(self, coupon: Coupon | None) -> int:
        if coupon is None:
            return 0
        if coupon.percent is not None:
            return round_half_up(self.subtotal() * coupon.percent, 100)
        return min(coupon.fixed_cents or 0, self.subtotal())

    def line_discounts(self, coupon: Coupon | None) -> list[int]:
        """The discount spread over the lines; see README.md."""
        total_discount = self.discount(coupon)
        subtotal = self.subtotal()
        if total_discount == 0 or subtotal == 0:
            return [0] * len(self.lines)
        amounts = [line.amount for line in self.lines]
        shares = [amount * total_discount // subtotal for amount in amounts]
        leftover = total_discount - sum(shares)
        order = sorted(range(len(amounts)), key=lambda i: (-amounts[i], i))
        for i in order[:leftover]:
            shares[i] += 1
        return shares

    def line_taxes(self, coupon: Coupon | None) -> list[int]:
        return [round_half_up((line.amount - share) * line.tax_rate_bp, 10_000)
                for line, share in zip(self.lines, self.line_discounts(coupon), strict=True)]

    def totals(self, coupon: Coupon | None = None) -> Totals:
        subtotal, discount, tax = self.subtotal(), self.discount(coupon), sum(self.line_taxes(coupon))
        return Totals(subtotal, discount, tax, subtotal - discount + tax)

    def split(self, parts: int, coupon: Coupon | None = None) -> list[int]:
        """The total in `parts` payments; see README.md."""
        if parts <= 0:
            raise ValueError("parts must be positive")
        base, extra = divmod(self.totals(coupon).total, parts)
        return [base + 1] * extra + [base] * (parts - extra)
