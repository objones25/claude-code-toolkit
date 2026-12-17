# Changelog

## 1.1.0 (2026-12-17)

Fixes the findings of the 2026-12-17 audit (summary in `AUDIT.md`). Ids in brackets refer to that audit.

### Changed: exit codes

- `scripts/design_smells.py` exits 2 when it scanned nothing. With `--fail-on-findings` it also exits 2 when there are no findings but some files could not be scanned.
- `scripts/check_layers.py` exits 2 when an inner module cannot be parsed. It used to crash with exit 1, the code for a violation (I-N-0005).

### Fixed: behaviour

- `scripts/design_smells.py` printed "No structural smells found" and "recommend no pattern" for files it had not scanned: syntax errors, named files that are not `.py`, and folders with no Python. It now lists every file it did not scan, and recommends no pattern only when all of them were scanned (I-N-0001, I-N-0002).
- Both scripts read files that start with a byte order mark or declare another encoding (I-N-0003).
- `import_time_io` no longer flags calls in a module-level lambda body, which do not run on import (I-N-0004). It now sees calls through an import alias (`import redis as r`, then `r.Redis()`); it used to check them before reading the imports. The new tests found that one, not the audit.
- `scripts/check_layers.py` no longer marks imports in the `else:` of `if TYPE_CHECKING:` as type-checking only (I-N-0006).
- `evals/grade.py`: eval 3 accepts an answer that quotes or rebuts the misclaims (I-N-0007). Eval 4 fails "never retry a 429" in more phrasings, accepts "never retry immediately", and does not count "ignore Retry-After" as a mention (I-N-0008). Eval 7 needs a warning, not just Fowler's name (I-N-0009). These are still patterns over text, so an unusual phrasing can fool them.

### Fixed: wrong claims

- `references/python-idioms.md`: `ssl.SSLObject` passes `isinstance` against `Callable`, not `issubclass`. The typing docs have the same mistake (I-N-0021; new check P8).
- `references/more-patterns.md`: `__eq__` comes from `eq=True`, the default, not from `frozen` (I-N-0031; new check D5). The size and speed figures now cover 3.15, as in `references/creational.md`.
- `examples/idempotency.py` names revision -09 of the IETF draft, like the references (I-N-0015). A test keeps the files in step.
- `references/resilience.md` links the Nygard quote to the publisher's sample PDF (I-N-0055).

### Added: tests

- Tests for size limits, import aliases, exit codes and text output. Mutants killed: `design_smells.py` 143 of 229 before, 206 of 242 after; `check_layers.py` 37 of 48, then 47 of 52; `grade.py` 20 of 30, then 38 of 42 (I-N-0012 to I-N-0014).

### Results

- Tests: 176 passed, 0 skipped, on 2026-12-17 on macOS arm64 with Python 3.13.2 (uv), pytest 9.2.0, mypy 2.5.0, import-linter 2.18, via `metadata.test-command`. Also 176 passed on Python 3.11.18.
- `scripts/verify_python_claims.py`: 22/22 on CPython 3.11.18, 3.12.16, 3.13.18, 3.14.10 and 3.15.2 (2026-12-17, macOS arm64).
- Evals: 34 of 36 expectations met with the skill, 27 of 36 without it (2026-12-17, macOS arm64, Python 3.13.2, replies and grading by Claude Sonnet 5.5). One run per case and version, so small differences may be chance. Each cell is `[auto]` checks, then expectations judged by the `skill-grader` agent:

  | Eval | With | Without |
  |---|---|---|
  | 1 leave the `if`/`elif` alone | 2/2, 2/2 | 2/2, 2/2 |
  | 2 exporter refactor | 4/4, 2/3 | 3/4, 1/3 |
  | 3 Protocol or ABC | 3/3, 2/2 | 3/3, 1/2 |
  | 4 retrying 429s | 5/5, 1/2 | 5/5, 1/2 |
  | 5 indirect import | 2/2, 2/2 | 2/2, 1/2 |
  | 6 loading a model once | 3/3, 2/2 | 2/3, 1/2 |
  | 7 CQRS for a small tool | 2/2, 2/2 | 1/2, 2/2 |

  - Two of the nine misses without the skill could not be avoided, because the expectation names one of the skill's own scripts (evals 2 and 5). Leaving those two out gives 32 of 34 and 27 of 34.
  - Both misses with the skill were also missed without it: building the SMTP client in a composition root (eval 2), and retrying throttling more slowly than other errors (eval 4).
  - The skill was handed to the agent, so these runs do not test whether it triggers. The grader read transcripts that show which version it was grading.
  - Runs with the skill used 19% more tokens on average (about 77,000 against 65,000).
- `check_skill.py --strict`: 0 errors and the same two SB013 warnings as 1.0.0 (em dashes inside verbatim quotes).

## 1.0.3 (2026-12-17)

### Changed

- The repository is now called `claude-code-toolkit`. Two mentions of its old name are updated.

## 1.0.2 (2026-12-14)

### Changed

- SKILL.md is shorter and reordered: pricing a recommendation and the list of failures now come before the diagnosis, so they survive when a long session is compacted. The heavy-pattern warnings, the Protocol vs ABC facts and most of the symptom table are now only in `references/`, which already held nearly all of them. `selection.md`, `architectural.md` and `antipatterns.md` gained what they lacked.
- Shorter description (500 characters at most), so that all installed skills fit the listing budget.

### Added

- `references/api-design.md`: HTTP API design.

## 1.0.1 (2026-11-19)

### Fixed: tests

- `tests/test_examples.py`: the mixed-currency addition inside `pytest.raises` is now assigned to `_`, so Pyright no longer reports it as an unused expression (`reportUnusedExpression`). The assertion is unchanged.

## 1.0.0 (2026-11-16)

First versioned release. Fixes the findings of the 2026-11-16 audit (`audits/design-patterns-expert/2026-11-16.md` in the My_Skills repo, local only); item ids below refer to that report.

### Fixed: behaviour

- `scripts/design_smells.py` exited 0 and printed "recommend no pattern" when given a path that does not exist. It now exits 2 with `error: no such file or directory`, as its docstring promises for bad arguments (I-FIX-F1-0028; test `test_missing_path_is_an_error_not_a_clean_report`).
- `tests/test_grade.py` always skipped: the grader it tests was never committed. `evals/grade.py` and `evals/evals.json` now exist, built to that test, so the suite runs it (I-W4-0220).

### Fixed: wrong claims

- SKILL.md: `register()` is no longer listed as something only ABCs have; Protocol classes inherit it from `ABCMeta` (I-W1-0078). Same correction in `references/python-idioms.md` and `references/selection.md`.
- SKILL.md: `check_layers.py` is described as checking direct imports, not as proving a layer clean; transitive chains and `importlib` calls need import-linter (I-W1-0100).
- SKILL.md: the heavy-pattern warnings are no longer called "the consensus of the people who named the patterns" (I-W1-0045).
- SKILL.md: Event Sourcing replay: Fowler says internal bug fixes are easy to reprocess and external gateways are the complication; the old text said bug fixes break replay (I-FIX-F1-0001).
- SKILL.md: Fowler's cost of repair belongs to a needed feature built wrong, not to a wrong guess (I-FIX-F2-0001).
- SKILL.md and `references/python-idioms.md`: Protocol `isinstance` cost is now given per version (about 1.4 µs on 3.11, about 0.12 to 0.14 µs on 3.12 to 3.15, Apple M4 Pro) instead of one range that did not hold on 3.11 (I-W1-0075, I-W4-0021); "several runs and machines" removed (I-W4-0022).
- SKILL.md: antipatterns row no longer says every pattern has a failure entry (I-W1-0097).
- `references/python-idioms.md`: the opening no longer claims every fact is from the docs and every executed fact is marked (I-W4-0001, I-W4-0002); the P6 entry notes the 3.15 `DeprecationWarning`.
- `references/behavioral.md`: a `Callable` alias is checked by mypy and pyright (arity, parameter and return types); a Protocol adds names, keyword-only parameters, overloads and attributes (I-W2-0014).
- `references/creational.md`: slotted dataclass vs `NamedTuple` read times replaced with the 2026-11-16 measurements and a ratio; 3.15 added (I-W2-0098, I-W2-0099).
- `references/resilience.md`: Hystrix's 99.5th-percentile timeout rule added beside AWS's (I-W3-0196); in-process deadline propagation exists (nested `asyncio.timeout`, AnyIO) (I-W3-0200); unsourced "most systems get it wrong" removed (I-FIX-F2-0011); Full Jitter no longer called AWS's default (I-FIX-F2-0012); bulkhead primitives: `httpx.Limits` is third party (I-FIX-F3-0011); IETF Idempotency-Key draft no longer called "best available" and "widely followed" (I-FIX-F2-0017, I-FIX-F2-0018); at-least-once brokers "can" redeliver, not "guarantee" duplicates (I-FIX-F2-0019); stamina 26.2.0's two gaps stated: additive 0 to 1 s jitter and no retry budget (I-FIX-F2-0023, I-FIX-F2-0024).
- `references/architectural.md`: no longer says every entry leads with its warning or that all these patterns are hard to back out of (I-FIX-F2-0006, I-FIX-F3-0009); CQRS read models can widen inconsistency (I-FIX-F2-0009); saga countermeasure is "version files", as Azure names it (I-FIX-F1-0022).
- `references/structural.md`: ACL costs: the two items that are this skill's view, not Azure's, are marked (I-FIX-F2-0010); the `sqlite3` injection names the flag `check_layers.py` needs.
- `references/more-patterns.md`: the `assert_never` error text is labelled as coming from adding `OrderCancelled`, not removing a case (I-FIX-F1-0007).
- SKILL.md: the dated test result pinned Python 3.13 and import-linter 2.15 (I-W1-0102); results now live here with a stamp.

### Added

- `metadata.version` and `metadata.test-command`; negative scope in the description (hands off to async-expert and negative-space-programming).
- `evals/evals.json` (7 cases, one control), `evals/trigger_evals.json` (10 should, 9 should not), `evals/grade.py` with tests.
- `tests/test_skill_structure.py`: frontmatter, backticked paths, the reference table, the 13-kinds and 20-checks counts, and a test for every script.
- `references/sources.md`, `AUDIT.md`, an "Extend this skill" section.

### Results

- Tests: 104 passed, 0 skipped, on 2026-11-16 on macOS arm64 with Python 3.13.2 (uv), pytest 9.2.0, mypy 2.4.1, import-linter 2.16, via `metadata.test-command`.
- `scripts/verify_python_claims.py`: 20/20 on CPython 3.11.18, 3.12.16, 3.13.18, 3.14.10 and 3.15.2 (2026-11-16, macOS arm64).
- Evals: not run for this version.
- `check_skill.py --strict`: 0 errors. Two SB013 warnings remain, both em dashes inside verbatim Rhodes quotes (`references/creational.md`, `references/structural.md`), left as quoted; `--strict --ignore SB013` exits 0. `package_skill.py`: 46 files, tests passed in the unpacked copy.

## Before 1.0.0 (unversioned)

- 2026-11-03: 76 passed, 1 skipped (`evals/` not shipped), macOS arm64, Python 3.13, mypy 2.4.1, import-linter 2.15, as recorded in SKILL.md at the time. Reproduced on 2026-11-16 with the same counts.
