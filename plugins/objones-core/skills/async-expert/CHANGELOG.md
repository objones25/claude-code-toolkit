# Changelog

## 2026-12-18: fixes from the 2026-12-17 audit

A partial audit (158 of 872 claims, highest risk first) found 9 wrong claims, 29 stale version
stamps and 1 version-specific claim. `AUDIT.md` has the summary. Fixed here:

`scripts/audit_async.py`, each with a regression test in `scripts/test_audit_async.py`:

- A target inside a folder named `venv`, `.venv`, `.git`, `node_modules` or `__pycache__` was
  skipped entirely, printing "no findings" with exit 0. Only folders below the target are skipped now.
- Files are read with `tokenize.open`, so a UTF-8 file with a BOM no longer gets a false `SYNTAX`
  finding and a file with a coding cookie (latin-1) is audited instead of silently skipped.
- Piping into `head` exited 120 when the output filled the pipe. It exits 0 now.
- `await coro()` as a statement in a loop was reported twice as `SEQUENTIAL_AWAIT`, and a yield
  inside nested `with` blocks once per block. Both are reported once. `for x in await f():` is no
  longer flagged, since the iterable is evaluated once.
- New tests for paths no test covered: a bare `except:` and a re-raised `CancelledError`,
  `self.`/`cls.` coroutine calls, `Semaphore` and `CapacityLimiter` limiters, `requests` calls, the
  `SYNTAX` finding and `--list-codes`.

Text:

- `retry.py` does not cap `Retry-After` at `max_delay`: a longer value ends the retries with
  `RetriesExhausted` (SKILL.md assets table).
- httpx2 does not have an identical API: the `AsyncClient` constructor and defaults match, and
  httpx2 adds SSE, WebSockets, `query`, `Origin` and `alias_httpx()` and drops `main` (INSTALL.md).
- The un-awaited coroutine message is "Exception ignored in: ..." on 3.11 to 3.13 and "Exception
  ignored while finalizing coroutine" only from 3.14 (rules.md, debugging.md, evals.json). The exit
  status 0 holds on all of them.
- The default executor uses `os.process_cpu_count()` from 3.13 and `os.cpu_count()` before
  (SKILL.md rule 31, rules.md).
- Without a main guard under `forkserver`, the parent raised `EOFError`, not `BrokenProcessPool`
  or `ConnectionResetError` (asyncio-core.md).
- httpx 0.29.0 came out on 2026-11-26, so "no stable release since December 2024" is gone.
  httpx2 2.18.0 caps `aiter_lines()` at 1,048,576 characters per line and httpx 0.29.0 does not,
  so the files no longer say everything applies to both (SKILL.md, httpx.md).
- Resending a POST after a 429 is marked as judgment: RFC 6585 does not say a 429'd request was not
  processed (rules.md, `retry.py`).
- SKILL.md's version line now says which releases the audit reran claims on. The earlier stamps
  stay as the record of what was verified in October 2026.

Checked on 2026-12-18 on macOS arm64 with Python 3.13.2: 36 passed, 2 subtests passed
(`uv run --isolated --no-project --with pytest --with httpx python -m pytest scripts`). The
process-pool test needs `os.sysconf`, which the macOS command sandbox blocks, so it ran unsandboxed.
The audit's own evidence ran on Python 3.11.18 to 3.15.2. Evals were not run for this change.
