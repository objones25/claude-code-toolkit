# Changelog

## 1.1.1, 2026-12-22

The description sends test suites to pytest-expert-v2, which replaced pytest-expert.

## 1.1.0, 2026-12-17

The first numbered version. It fixes what a partial fact-check found; `AUDIT.md` says what that check covered.

### Changed behavior of `scripts/audit_negative_space.py`

A CI gate that passed before can fail now:

- NSP007 also flags handlers whose body is only `...`, a string, `return` or `return None`. Before, it saw only `pass`, `continue` and `break`. A handler that returns or assigns another fallback value is still not flagged, and the docs now say so.
- A path with no Python files in it exits 2. It used to exit 0 with "0 file(s) scanned".
- Files below a folder named `build`, `venv` or similar are scanned when you name a path inside that folder. They used to be skipped, with exit 0.
- NSP000 (file cannot be parsed) is reported whatever `--select` says. The gate in `SKILL.md` left it out, so a file with a syntax error passed.
- Files with a coding line or a byte-order mark are read as Python reads them. The first used to crash the script and the second was reported as unparsable.

### Fixed in `assets/examples/after.py`

- `running_mean` rejected valid input such as `[0.1, 0.1, 0.1]`, because its range checks allowed no rounding error.
- `fetch_with_retry` gave up at once on 408 and 429, and slept once more after the last attempt.
- The docstring said that no control flow had changed. It now names the two places where behavior did.

### Corrected claims

- `SKILL.md`: which of the seven checks in the example can fire from bad arguments; when a config value gets `ValueError` and when `require`.
- NumPy and PyTorch raise different errors for `assert x == y`. `require` needs no `bool()` around a 0-d tensor.
- The pyright rule is `reportPossiblyUnboundVariable`, as a config key too.
- Under `-O`, pytest still catches failing asserts in test files. Plain asserts in your own modules vanish.
- `frozen=True` blocks assignment and does not make an object immutable.
- Rule 7 cites a TigerBeetle post that says assertions stay on in production, and gives Holzmann's different view. The old citation did not say it.
- `errcheck` does not catch an empty `if err != nil` body. Staticcheck's `SA9003` does, when turned on.
- A false `std.debug.assert` in Zig's fast modes is illegal behavior, and not only unchecked.
- Removed a reference to a TigerBeetle file that no longer exists, and an unsupported claim that some container images set `PYTHONOPTIMIZE`.
- A checklist line used a compound check that the skill's own rule 6 forbids.

### Added

- Tests for the helpers, their doctests, `after.py`, the command line of the audit script and the skill's claims about itself. `mypy` now works without arguments in the skill folder, and `ruff check` is clean.
- Evals, trigger cases, `references/sources.md`, `AUDIT.md`, `metadata.test-command` and an "Extend this skill" section. The evals have not been run.
