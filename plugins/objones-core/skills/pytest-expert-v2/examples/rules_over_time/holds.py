"""Seat holds for a box office.

Rules:
- A seat is "free", "held" or "sold". Only the listed seats can be held.
- hold() takes a free seat for ttl_s seconds. The hold is gone at the expiry instant.
- confirm() sells the held seat; release() frees it.
- A person has at most `limit` live holds. Sold and expired seats do not count.
- Holding a seat that is already held, even your own, is refused.
- Both work only for the holder of a live hold.
- A refused call raises HoldError and changes nothing.
"""


class HoldError(Exception):
    pass


class SeatHolds:
    def __init__(self, seats, clock, ttl_s=60, limit=2):
        self._clock, self._ttl_s, self._limit = clock, ttl_s, limit
        self._holds = {}  # seat -> (who, expires_at)
        self._sold = set()
        self._seats = frozenset(seats)

    def status(self, seat):
        if seat in self._sold:
            return "sold"
        return "held" if self._holder(seat) else "free"

    def hold(self, seat, who):
        if seat not in self._seats or self.status(seat) != "free":
            raise HoldError(seat)
        if sum(self._holder(s) == who for s in self._holds) >= self._limit:
            raise HoldError("limit")
        self._holds[seat] = (who, self._clock() + self._ttl_s)

    def confirm(self, seat, who):
        self._require(seat, who)
        del self._holds[seat]
        self._sold.add(seat)

    def release(self, seat, who):
        self._require(seat, who)
        del self._holds[seat]

    def _holder(self, seat):
        who, expires_at = self._holds.get(seat, (None, 0))
        return who if self._clock() < expires_at else None

    def _require(self, seat, who):
        if who is None or self._holder(seat) != who:
            raise HoldError(seat)
