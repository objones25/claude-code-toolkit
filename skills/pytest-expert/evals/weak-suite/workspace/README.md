# limits

Per-key rate limiting for the public API, as a token bucket.

- `RateLimiter(capacity, refill_per_s, clock=time.monotonic, max_keys=10000)`. All three numbers
  must be positive.
- Each key starts with a full bucket of `capacity` tokens. Tokens refill continuously at
  `refill_per_s` per second, up to `capacity`. If the clock goes backwards, nothing refills.
- `check(key, cost=1)` spends `cost` tokens if the bucket holds at least that many and returns
  `Decision(allowed=True, remaining, retry_after_s=0.0)`. Otherwise it spends nothing and returns
  `allowed=False` with `retry_after_s`, the seconds until `cost` tokens will be there.
  `remaining` is the whole tokens left, rounded down. `cost` must be positive and at most
  `capacity`.
- `reset(key)` gives a key a full bucket again.
- At most `max_keys` keys are tracked. Past that, the key used least recently is forgotten (and so
  starts full the next time it is seen).
