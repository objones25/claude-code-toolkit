def allocate(total_cents: int, weights: list[int]) -> list[int]:
    """Split total_cents into integer shares proportional to weights.

    Shares always add up to total_cents. Each is first rounded down; the leftover
    cents go to the largest remainders, ties to the earlier position. A negative
    total (a refund) gives exactly the negation of the positive split.
    Raises ValueError for negative weights or when no weight is positive.
    """
    if any(w < 0 for w in weights) or sum(weights) == 0:
        raise ValueError(f"bad weights: {weights}")
    if total_cents < 0:
        return [-share for share in allocate(-total_cents, weights)]
    whole = sum(weights)
    shares = [total_cents * w // whole for w in weights]
    remainders = [total_cents * w % whole for w in weights]
    by_remainder = sorted(range(len(weights)), key=lambda i: -remainders[i])
    for i in by_remainder[: total_cents - sum(shares)]:
        shares[i] += 1
    return shares
