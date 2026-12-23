# stockroom

Stock levels and checkout holds for the shop. A hold sets stock aside while a customer pays.

## Behaviour

- `add_stock(sku, qty)` adds to on-hand stock. `qty` must be positive.
- `available(sku)` is on-hand stock minus the quantity in active holds for that sku.
- `hold(sku, qty, request_id)` sets stock aside for `hold_seconds` (default 15 minutes).
  - A hold is active until its `expires_at`; at exactly `expires_at` it has expired.
  - Asking for more than is available raises `InsufficientStock` and changes nothing.
  - Checkout retries reuse the same `request_id`. A retry with the same sku and qty while the
    first hold is active returns that same hold. Reusing an active hold's `request_id` with a
    different sku or qty raises `RequestConflict`. Once a hold has expired, its `request_id`
    can be used for a new hold.
  - Hold ids are `h1`, `h2`, ... and are never reused.
- `release(hold_id)` gives the stock back and returns True. Releasing an expired hold returns
  False. An unknown or already-released id raises `KeyError`.
- `commit(hold_id)` turns the hold into a sale: on-hand stock goes down by the hold's qty and
  the hold is gone. Committing an expired hold raises `HoldExpired` and leaves on-hand stock as it was.
- `holds_for(sku)` lists active holds for a sku, soonest to expire first, ties by hold id.

Pass a `Clock` to control time; the default is `time.monotonic`.
