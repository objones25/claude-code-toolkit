from src.invoice import invoice_total


def summary(lines):
    return f"Total: {invoice_total(lines):.2f}"
