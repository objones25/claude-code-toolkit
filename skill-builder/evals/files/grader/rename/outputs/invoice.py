"""Invoice sums."""


def invoice_total(lines):
    return sum(quantity * price for quantity, price in lines)
