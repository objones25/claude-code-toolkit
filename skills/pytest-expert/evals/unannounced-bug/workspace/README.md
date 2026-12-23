# invoicing

Invoice totals for the billing service. All money is integer cents.

## Rules

- `round_half_up(n, d)` divides and rounds to the nearest integer; halves round away from zero.
  `d` must be positive.
- A `Line` has a unit price, a positive quantity and a tax rate in basis points (825 = 8.25%).
  Its amount is unit price times quantity.
- A `Coupon` is either a percentage (1 to 100) or a fixed amount of cents, never both.
  - Percentage discount: `round_half_up(subtotal * percent, 100)`.
  - Fixed discount: the coupon amount, but never more than the subtotal.
- The discount is spread over the lines in proportion to their amounts (`line_discounts`):
  each line first gets its share rounded down, then the cents left over go one each to the
  lines with the largest amounts, earlier lines first among equal amounts. The shares always
  add up to the discount exactly.
- Tax is per line, on the line amount minus its share of the discount:
  `round_half_up((amount - share) * tax_rate_bp, 10000)`.
- `totals()` returns subtotal, discount, tax (sum of line taxes) and
  `total = subtotal - discount + tax`.
- `split(parts)` divides the total into `parts` payments that add up to the total and differ by
  at most one cent, larger payments first. `parts` must be positive.
