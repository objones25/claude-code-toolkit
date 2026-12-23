"""Bugs planted in the examples, and one harmless rewrite of each, for test_examples.py.

Each entry is a list of (old, new) replacements in the example's source file.
Every bug must make the example's tests fail; every rewrite must leave them passing.
"""

BUGS = {
 "rules_over_time": [
  ("H1 hold survives its expiry instant", [("self._clock() < expires_at", "self._clock() <= expires_at")]),
  ("H2 expired holds count to limit", [("sum(self._holder(s) == who for s in self._holds)", "sum(w == who for w, _ in self._holds.values())")]),
  ("H3 limit off by one", [(">= self._limit", "> self._limit")]),
  ("H4 confirm skips holder check", [("    def confirm(self, seat, who):\n        self._require(seat, who)", "    def confirm(self, seat, who):\n        if not self._holder(seat):\n            raise HoldError(seat)")]),
  ("H5 release ignores expiry", [("    def release(self, seat, who):\n        self._require(seat, who)", "    def release(self, seat, who):\n        if self._holds.get(seat, (None,))[0] != who:\n            raise HoldError(seat)")]),
  ("H6 own hold silently renewed", [('self.status(seat) != "free":', 'self.status(seat) == "sold" or self._holder(seat) not in (None, who):')]),
  ("H7 refused confirm drops the hold", [("    def confirm(self, seat, who):\n        self._require(seat, who)\n        del self._holds[seat]", "    def confirm(self, seat, who):\n        held = self._holds.pop(seat, None)\n        if held is None or held[0] != who or self._clock() >= held[1]:\n            raise HoldError(seat)")]),
  ("H8 sold seat can be held again", [('self.status(seat) != "free":', 'self._holder(seat):')]),
  ("H9 sold seat still counts to limit", [("        self._require(seat, who)\n        del self._holds[seat]\n        self._sold.add(seat)", "        self._require(seat, who)\n        self._sold.add(seat)")]),
  ("H10 refused over-limit still takes seat", [('            raise HoldError("limit")\n        self._holds[seat] = (who, self._clock() + self._ttl_s)', '            self._holds[seat] = (who, self._clock() + self._ttl_s)\n            raise HoldError("limit")\n        self._holds[seat] = (who, self._clock() + self._ttl_s)')]),
  ("H11 unknown seat can be held", [("seat not in self._seats or ", "")]),
  ("H12 configured limit ignored", [(">= self._limit", ">= 2")]),
  ("H13 configured ttl ignored", [("self._clock() + self._ttl_s", "self._clock() + 10")]),
  ("H14 confirm(None) accepted without a live hold", [("who is None or ", "")]),
 ],
 "weak_suite": [
  ("A1 ties go to the later position", [("key=lambda i: -remainders[i])", "key=lambda i: (-remainders[i], -i))")]),
  ("A2 leftovers all to the first", [("    for i in by_remainder[: total_cents - sum(shares)]:\n        shares[i] += 1", "    shares[0] += total_cents - sum(shares)")]),
  ("A3 leftovers to the largest weights", [("key=lambda i: -remainders[i])", "key=lambda i: -weights[i])")]),
  ("A4 smallest remainders first", [("key=lambda i: -remainders[i])", "key=lambda i: remainders[i])")]),
  ("A5 each share rounded on its own", [("    return shares\n", "    return [round(total_cents * w / whole) for w in weights]\n")]),
  ("A6 float arithmetic", [("total_cents * w // whole for w", "int(total_cents * w / whole) for w")]),
  ("A7 refunds floored, not mirrored", [("    if total_cents < 0:\n        return [-share for share in allocate(-total_cents, weights)]\n", "")]),
  ("A8 one leftover cent only", [("by_remainder[: total_cents - sum(shares)]", "by_remainder[: min(1, total_cents - sum(shares))]")]),
  ("A9 negative weight accepted", [("any(w < 0 for w in weights) or ", "")]),
  ("A10 zero weights give zeros", [(" or sum(weights) == 0:\n        raise ValueError(f\"bad weights: {weights}\")", ":\n        raise ValueError(f\"bad weights: {weights}\")\n    if weights and sum(weights) == 0:\n        return [0] * len(weights)")]),
  ("A11 ties go to the larger weight", [("key=lambda i: -remainders[i])", "key=lambda i: (-remainders[i], -weights[i]))")]),
  ("A12 ties go to the smaller weight", [("key=lambda i: -remainders[i])", "key=lambda i: (-remainders[i], weights[i]))")]),
 ],
 "outside_service": [
  ("S1 retry loses the cursor", [("response = client.get(\"/items\", params=params)", "response = client.get(\"/items\", params=params if attempt == 1 else {})")]),
  ("S2 failure returns partial list", [("        page = _get_page(client, cursor, sleep, max_attempts)\n", "        try:\n            page = _get_page(client, cursor, sleep, max_attempts)\n        except SyncError:\n            return items\n")]),
  ("S3 last page dropped", [("        items.extend(page[\"items\"])\n        cursor = page[\"next\"]\n        if cursor is None:\n            return items", "        cursor = page[\"next\"]\n        if cursor is None:\n            return items or page[\"items\"]\n        items.extend(page[\"items\"])")]),
  ("S4 client errors retried", [("response.status_code != 429 and response.status_code < 500", "response.status_code < 400")]),
  ("S5 Retry-After ignored", [("delay = float(response.headers.get(\"Retry-After\", delay))", "pass")]),
  ("S6 sleeps after the last try", [("        if attempt < max_attempts:\n            sleep(delay)", "        sleep(delay)")]),
  ("S7 one attempt too few", [("range(1, max_attempts + 1)", "range(1, max_attempts)")]),
  ("S8 constant backoff", [("delay = 2 ** (attempt - 1)", "delay = 1")]),
  ("S9 timeouts not retried", [("except httpx.TransportError as error:", "except httpx.ConnectError as error:")]),
  ("S10 attempts shared across pages", [("    items, cursor = [], None\n", "    items, cursor, budget = [], None, [0]\n"), ("page = _get_page(client, cursor, sleep, max_attempts)", "page = _get_page(client, cursor, sleep, max_attempts - budget[0], budget)"), ("def _get_page(client, cursor, sleep, max_attempts):", "def _get_page(client, cursor, sleep, max_attempts, budget):"), ("                response.raise_for_status()\n", "                budget[0] += attempt - 1\n                response.raise_for_status()\n")]),
  ("S11 429 treated as fatal", [("response.status_code != 429 and response.status_code < 500", "response.status_code < 500")]),
  ("S12 page limit ignored", [("for _ in range(max_pages):", "for _ in range(10**6):")]),
  ("S13 connection errors not retried", [("except httpx.TransportError", "except httpx.TimeoutException")]),
  ("S14 502 and 504 not retried", [("response.status_code != 429 and response.status_code < 500", "response.status_code not in (429, 500, 503)")]),
 ],
}

REFACTORS = {
 # eager purge and two dicts instead of tuples
 "rules_over_time": [
  ('        self._holds = {}  # seat -> (who, expires_at)\n', '        self._who, self._until = {}, {}\n'),
  ('        return "held" if self._holder(seat) else "free"', '        self._purge()\n        return "held" if seat in self._who else "free"'),
  ('        if sum(self._holder(s) == who for s in self._holds) >= self._limit:', '        if list(self._who.values()).count(who) >= self._limit:'),
  ('        self._holds[seat] = (who, self._clock() + self._ttl_s)', '        self._who[seat], self._until[seat] = who, self._clock() + self._ttl_s'),
  ('        del self._holds[seat]\n        self._sold.add(seat)', '        del self._who[seat]\n        self._sold.add(seat)'),
  ('        self._require(seat, who)\n        del self._holds[seat]\n\n    def _holder', '        self._require(seat, who)\n        del self._who[seat]\n\n    def _holder'),
  ('    def _holder(self, seat):\n        who, expires_at = self._holds.get(seat, (None, 0))\n        return who if self._clock() < expires_at else None', '    def _purge(self):\n        now = self._clock()\n        for seat in [s for s in self._who if now >= self._until[s]]:\n            del self._who[seat]\n\n    def _holder(self, seat):\n        self._purge()\n        return self._who.get(seat)'),
 ],
 # divmod and a heap-free two-pass sort
 "weak_suite": [
  ("    shares = [total_cents * w // whole for w in weights]\n    remainders = [total_cents * w % whole for w in weights]\n    by_remainder = sorted(range(len(weights)), key=lambda i: -remainders[i])\n    for i in by_remainder[: total_cents - sum(shares)]:\n        shares[i] += 1\n    return shares",
   "    parts = [divmod(total_cents * w, whole) for w in weights]\n    spare = total_cents - sum(q for q, _ in parts)\n    winners = {i for _, i in sorted((-r, i) for i, (_, r) in enumerate(parts))[:spare]}\n    return [q + (i in winners) for i, (q, _) in enumerate(parts)]"),
 ],
 # recursion instead of a loop for pages; while loop for attempts
 "outside_service": [
  ('    items, cursor = [], None\n    for _ in range(max_pages):\n        page = _get_page(client, cursor, sleep, max_attempts)\n        items.extend(page["items"])\n        cursor = page["next"]\n        if cursor is None:\n            return items\n    raise SyncError("too many pages")',
   '    def rest(cursor, pages_left):\n        if not pages_left:\n            raise SyncError("page limit")\n        page = _get_page(client, cursor, sleep, max_attempts)\n        tail = [] if page["next"] is None else rest(page["next"], pages_left - 1)\n        return page["items"] + tail\n\n    return rest(None, max_pages)'),
  ("    for attempt in range(1, max_attempts + 1):\n", "    attempt = 0\n    while attempt < max_attempts:\n        attempt += 1\n"),
 ],
}
