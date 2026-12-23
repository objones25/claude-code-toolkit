"""Use when code talks to something you cannot run in a test (HTTP, a queue, a CLI):
put a fake at the outer edge that answers what was asked and can fail at any call.

The fake's rules are the service's, from catalog.py's docstring. The real httpx client
runs, so the URL and parameters are tested too.
Check it: run the same fault-free tests on the real service too, or report the fake unverified.
"""
import httpx
import pytest
from catalog import SyncError, fetch_all

ITEMS = [{"id": n} for n in range(5)]  # three pages of two


class FakeCatalog:
    def __init__(self, faults=None, page_size=2):
        self.faults = faults or {}  # request number (from 0) -> fault
        self.page_size, self.requests, self.sleeps = page_size, 0, []
        self.cursors = {None: 0}  # only a cursor the server has issued is accepted

    def handle(self, request):
        number, self.requests = self.requests, self.requests + 1
        assert number < 50, "runaway client"
        assert request.method == "GET" and request.url.path == "/items"
        fault = self.faults.get(number)
        if isinstance(fault, type):
            raise fault("injected", request=request)
        if fault:
            return httpx.Response(**fault)
        cursor = request.url.params.get("cursor")
        if cursor not in self.cursors:
            return httpx.Response(400)
        start = self.cursors[cursor]
        end, token = start + self.page_size, None
        if end < len(ITEMS):
            token = f"opaque-{end}"
            self.cursors[token] = end
        return httpx.Response(200, json={"items": ITEMS[start:end], "next": token})

    def fetch(self, **limits):
        transport = httpx.MockTransport(self.handle)
        with httpx.Client(transport=transport, base_url="https://api.test") as client:
            return fetch_all(client, self.sleeps.append, **limits)


FAULTS = {  # fault, then the wait it should cause
    "timeout": (httpx.ReadTimeout, 1),
    "refused": (httpx.ConnectError, 1),
    "502": ({"status_code": 502}, 1),
    "429": ({"status_code": 429, "headers": {"Retry-After": "7"}}, 7),
}


# Three healthy requests. Break each one in turn, in each way.
@pytest.mark.parametrize("kind", FAULTS)
@pytest.mark.parametrize("broken", [0, 1, 2])
def test_one_fault_anywhere_changes_nothing_but_the_wait(broken, kind):
    fault, wait = FAULTS[kind]
    server = FakeCatalog({broken: fault})
    assert server.fetch() == ITEMS
    assert (server.requests, server.sleeps) == (4, [wait])


def test_each_page_has_its_own_attempts():
    server = FakeCatalog({n: {"status_code": 503} for n in [0, 2, 4]})
    assert server.fetch(max_attempts=2) == ITEMS


@pytest.mark.parametrize("limits, waits", [({}, [1, 2]), ({"max_attempts": 4}, [1, 2, 4])])
def test_gives_up_loudly_in_the_middle(limits, waits):
    server = FakeCatalog({n: {"status_code": 500} for n in range(1, 10)})
    with pytest.raises(SyncError):
        server.fetch(**limits)
    # page one, then one try more than there are waits: no wait after the last
    assert (server.requests, server.sleeps) == (len(waits) + 2, waits)


def test_client_error_is_not_retried():
    server = FakeCatalog({0: {"status_code": 401}})
    with pytest.raises(httpx.HTTPStatusError):
        server.fetch()
    assert (server.requests, server.sleeps) == (1, [])


def test_page_limit_is_exact():
    assert FakeCatalog().fetch(max_pages=3) == ITEMS
    server = FakeCatalog()
    with pytest.raises(SyncError):
        server.fetch(max_pages=2)
    assert server.requests == 2
