# Changelog

## 1.1.1, 2026-12-22

The description sends PyTorch questions to pytorch-v2, which replaced pytorch.

## 1.1.0, 2026-12-18

Moves the skill to numpy 2.5.5 / scipy 1.18.1 and corrects what a partial audit on 2026-12-17 found. The audit checked 317 of 2180 claims, chosen by risk; the rest of the skill was not checked.

- numpy 2.5.5 / scipy 1.18.1 is the target. Every code block in `references/` was run on numpy 2.4.4 / scipy 1.17.1 and on 2.5.5 / 1.18.1 on one machine. The outputs that differed were updated: batched `svd` and `qr` return a tuple, `cho_factor` zeroes the unused triangle, and `derivative` has a `kwargs=` parameter. One block that crashed on 1.18 was fixed. The file headers say where the outputs came from. The "Known drift" section is now "Changes since numpy 2.4 / scipy 1.17", with the full list of batched return types on each version.
- `verify_api.py` expects the 1.18.1 signatures. It now compares the signature of every function in the module map's new-functions table (10 were only checked for existence). It also checks the `eig` dtype, the `arr.shape =` warning, the `cholesky` message and the removal of `np.row_stack`.
- `check_env.py` targets 2.5 / 1.18. Its version notes are a function, `drift_notes`, which is now tested. The scipy < 1.16 note says that `det` and `lu` already accepted stacked input. The `CONFIG` comment says numpy 1.26, where it first appears; it said 1.25.
- Wrong claims corrected:
  - Batched `lu` returns a tuple, and was batched before 1.16.
  - `coo_array` can be indexed from 1.17, and COO, LIL and DOK arithmetic works.
  - `simpson` with an even count uses the first N-1 points; it said N-3.
  - COBYLA meets the equality to 2.2e-16; it said 5e-06. COBYLA takes `'eq'` constraints from 1.16 on.
  - `seed=` gives no warning on 1.18.1; it said deprecated.
  - Under complex step, only `abs` is silently wrong; `max`, `min` and `if` raise.
  - The Hilbert `cond` values for numpy 2.5 were wrong.
  - `stats.Normal`'s advantage is the two-argument `cdf`, not tail accuracy.
  - The normal equations lose twice the digits, not "half your correct digits".
  - Corrected the OpenBLAS version of scipy's wheel and the `argpartition` order.
- Tests:
  - The tests skip when uv cannot build an environment; they used to fail offline.
  - New unit tests need no network. They cover `_call`, `_raises`, `drift_notes`, the metadata pins, and the link between the module-map table and `verify_api.py`.
  - A new test covers a missing numpy.
  - The release tests check the previous release, numpy 2.4.4 / scipy 1.17.1, with exact problem counts.
  - The four mutants that survived the audit are now killed. A full mutation run on `verify_api.py` kills 78 of 116 mutants. The survivors are constants in the behavior-check fixtures, the `-v` default, and the MISSING branches, which no tested release reaches.
- `metadata.test-command` added.

| Date | Machine | Versions | Result |
|---|---|---|---|
| 2026-12-18 | macOS arm64 | Python 3.13.2, pytest via `uv run --isolated` | 13 passed |
| 2026-11-03 | macOS arm64 | Python 3.13 | 5 passed (1.0.3, recorded in the old `compatibility` field) |
