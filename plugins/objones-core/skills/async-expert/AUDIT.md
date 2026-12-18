# Audit record

## 2026-12-17: partial fact-check (audit-skill, risk scope)

Checked 158 of 872 claims (18%), highest risk first: 111 confirmed, 9 wrong, 29 stale, 1
version-specific, 8 disputed. The blind review stopped at its 3-round cap. The other 714 claims,
mostly recommendations, citations and the example files, were not checked and are not verified.
The report is kept outside the repository.

What happened to the findings (fixes are listed in `CHANGELOG.md`, 2026-12-18):

| Finding | Outcome |
|---|---|
| Four `audit_async.py` bugs: skipped targets, encodings, closed pipe, duplicate findings | Fixed, with tests |
| Mutation score 67.4% (149 of 221), 45 real gaps | The named gaps now have tests. The score was not rerun. |
| Retry-After, httpx2 API, un-awaited coroutine message, executor size | Text corrected |
| httpx "no stable release", httpx2 line cap | Text corrected, rechecked on httpx 0.29.0 and httpx2 2.18.1 |
| Version stamps behind the latest releases (29 stale) | The claims behind them still reproduced on the latest releases. The stamps stay as the dated record, and SKILL.md now names the releases rechecked. Measured outputs that name a patch release (3.14.6, pytest 9.1.1) are unchanged. |
| "CODES defines 18 codes" | The skill never says 18. That figure was the audit's own wording, so nothing changed. |
| Forkserver parent error (disputed) | Reproduced as `EOFError` and corrected |
| 429 safe for any method (disputed) | Marked as judgment |
| Un-awaited exit status (disputed: the audit's command showed `head`'s exit code) | Rerun without the pipe on 3.11, 3.13, 3.14 and 3.15: exit 0 on all |
| An eval's "version 1" of `retry.py`; how the httpx values were read (disputed) | Unverifiable from history, left as is |
| `bad_example.py` never triggers `BLOCKING_INPUT` or `GATHER_LOOP_ARG` | Not changed: the fixture's finding count is part of the documented check |
