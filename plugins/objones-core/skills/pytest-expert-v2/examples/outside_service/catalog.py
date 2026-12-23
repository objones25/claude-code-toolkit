"""Client for a catalog service.

The service, as its API documentation describes it:
- GET /items returns {"items": [...], "next": cursor}; next is null on the last page.
- The following page is GET /items?cursor=<that value>. Any other cursor gets 400.
- A 429 may carry Retry-After, in seconds.
"""
import httpx


class SyncError(Exception):
    pass


def fetch_all(client: httpx.Client, sleep, max_attempts=3, max_pages=100) -> list:
    """Return every item from the cursor-paginated GET /items, or raise.

    Timeouts, connection errors, 429 and 5xx are retried, up to max_attempts per
    page, waiting Retry-After if given, else 1, 2, 4... seconds; running out of
    attempts raises SyncError. Other error statuses raise HTTPStatusError at once.
    A listing longer than max_pages raises SyncError. A partial result is never
    returned.
    """
    items, cursor = [], None
    for _ in range(max_pages):
        page = _get_page(client, cursor, sleep, max_attempts)
        items.extend(page["items"])
        cursor = page["next"]
        if cursor is None:
            return items
    raise SyncError("too many pages")


def _get_page(client, cursor, sleep, max_attempts):
    params = {} if cursor is None else {"cursor": cursor}
    for attempt in range(1, max_attempts + 1):
        delay = 2 ** (attempt - 1)
        try:
            response = client.get("/items", params=params)
        except httpx.TransportError as error:
            problem = repr(error)
        else:
            if response.status_code != 429 and response.status_code < 500:
                response.raise_for_status()
                return response.json()
            problem = f"status {response.status_code}"
            delay = float(response.headers.get("Retry-After", delay))
        if attempt < max_attempts:
            sleep(delay)
    raise SyncError(f"gave up after {max_attempts} attempts: {problem}")
