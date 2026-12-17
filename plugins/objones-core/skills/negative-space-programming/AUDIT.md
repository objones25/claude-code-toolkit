# Audit, 2026-12-17 (before version 1.1.0)

## Fact-check

audit-skill run of 2026-12-17, risk scope. Report: `audits/negative-space-programming/2026-12-17.md` in the repo this skill is developed in (gitignored, local only). It checked 81 of 390 items (21%): 54 correct, 25 wrong, 1 stale, 1 disputed. The blind review stopped at its limit of 3 rounds.

The wrong and stale items were fixed in 1.1.0. The disputed claim, that some container images set `PYTHONOPTIMIZE`, was replaced with one that has a source. `CHANGELOG.md` lists the changes.

## Not verified

- The 309 items the audit did not check.
- The evals and trigger cases: none has been run against real replies.
- `errcheck` and `staticcheck` were not run. The text follows their documentation.
- The TigerStyle conference talk linked in `references/rules.md` was not watched.
- The 1.1.0 changes had no independent review.

## Known limits of the audit script

- NSP005 accepts any check, or any one-line `if ...: raise`, inside a `while True` as its bound, even one that has nothing to do with the number of iterations.
- NSP003 and NSP004 look at checks written as statements, so they miss `x = expect(a.pop() and b, "msg")`.
- The NSP005 message suggests `bounded()` or `islice()`, and neither takes an async iterator.

## Mechanical checks, 2026-12-17

- Tests: 57 passed, none skipped, on each of Python 3.10, 3.12, 3.14 and 3.15 (macOS arm64, pytest 9.2.0, mypy 2.5.0, pyright 1.1.414, ruff 0.17.8). Before 1.1.0: 14 passed.
- Mutation check (mutate_check.py from audit-skill): `scripts/test_audit.py` kills 139 of 187 mutants of the audit script, up from 99 of 185 before. `scripts/test_helpers.py` kills 21 of 22 mutants of `assets/negative_space.py`; before, the suite killed 6.
- `check_skill.py --strict`: 7 warnings before, none after.
