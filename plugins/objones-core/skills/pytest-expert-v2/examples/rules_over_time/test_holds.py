"""Use when behaviour depends on what happened before (state, several operations,
time): compare the object with a small model after every step of random call sequences.

The model follows holds.py's docstring, not its code, and is as dumb as it can be.
"""
import pytest
from holds import HoldError, SeatHolds
from hypothesis import settings
from hypothesis import strategies as st
from hypothesis.stateful import RuleBasedStateMachine, invariant, rule

# Few seats and people, so that random calls collide and reach the limit.
SEATS, PEOPLE = ["A1", "A2", "A3", "A4"], ["ann", "bob"]
TTL, LIMIT = 7, 2  # 7 is not the default ttl, so a hard-coded one shows
seats, people = st.sampled_from(SEATS), st.sampled_from(PEOPLE)


class BoxOffice(RuleBasedStateMachine):
    def __init__(self):
        super().__init__()
        self.now, self.held, self.sold = 0, {}, set()
        self.real = SeatHolds(SEATS, lambda: self.now, ttl_s=TTL, limit=LIMIT)

    def live(self, seat):
        return seat in self.held and self.now < self.held[seat][1]

    def attempt(self, call, allowed):
        """The real object must accept exactly the calls the model allows."""
        try:
            call()
            accepted = True
        except HoldError:
            accepted = False
        assert accepted == allowed

    @rule(seat=st.sampled_from(SEATS + ["Z9"]), who=people)  # Z9 is not a listed seat
    def hold(self, seat, who):
        mine = [s for s in self.held if self.live(s) and self.held[s][0] == who]
        free = seat in SEATS and seat not in self.sold and not self.live(seat)
        allowed = free and len(mine) < LIMIT
        self.attempt(lambda: self.real.hold(seat, who), allowed)
        if allowed:
            self.held[seat] = (who, self.now + TTL)

    @rule(seat=seats, who=st.sampled_from(PEOPLE + [None]), sell=st.booleans())
    def confirm_or_release(self, seat, who, sell):
        method = self.real.confirm if sell else self.real.release
        allowed = self.live(seat) and self.held[seat][0] == who
        self.attempt(lambda: method(seat, who), allowed)
        if allowed:
            del self.held[seat]
            if sell:
                self.sold.add(seat)

    # Waits that can land just before, on and just after an expiry.
    @rule(seconds=st.sampled_from([1, TTL - 1, TTL]))
    def wait(self, seconds):
        self.now += seconds

    @invariant()
    def every_seat_agrees(self):  # runs after refused calls too
        for seat in SEATS:
            expected = "sold" if seat in self.sold else "held" if self.live(seat) else "free"
            assert self.real.status(seat) == expected, seat


TestBoxOffice = BoxOffice.TestCase
# Same sequences on every run, and no deadline to fail on a busy machine. 200 of them,
# because with the default 100 more seeds miss rules that take several steps.
TestBoxOffice.settings = settings(derandomize=True, deadline=None, max_examples=200)


# Random search is not a promise, so where rules meet or have an edge, add an exact case.
@pytest.mark.parametrize("age_s, status", [(TTL - 1, "held"), (TTL, "free")])
def test_hold_ends_at_the_expiry_instant(age_s, status):
    now = [0]
    office = SeatHolds(SEATS, lambda: now[0], ttl_s=TTL)
    office.hold("A1", "ann")
    now[0] = age_s
    assert office.status("A1") == status


def test_a_sold_seat_stays_sold_and_does_not_count_toward_the_limit():
    office = SeatHolds(SEATS, lambda: 0, limit=1)
    office.hold("A1", "ann")
    office.confirm("A1", "ann")
    office.hold("A2", "ann")
    for seat, who in [("A1", "bob"), ("A3", "ann")]:  # sold, then over the limit
        with pytest.raises(HoldError):
            office.hold(seat, who)
