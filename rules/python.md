---
paths:
  - "**/*.py"
  - "**/pyproject.toml"
---

# Python

- Type every function signature. If you suppress a type or lint error, give the reason on the same line.

## Functions and modules
- Keep the public surface small: expose as little as possible, mark helpers private with a leading underscore, and declare exports with `__all__`.
- Make optional and boolean parameters keyword-only. A call like `f(x, True)` hides what `True` means.
- Parse, don't validate: turn raw input into typed objects at the boundary, then pass those objects inward so inner code can trust them.

## Experiments and numerical code
- Seed every source of randomness, and record the seed, config, code version and environment with each run's results. A result you can't reproduce isn't a result yet.
- Assert shapes, dtypes and value ranges at function boundaries, and check for NaN or Inf where they could show up. Numerical bugs usually produce wrong numbers, not crashes.
- Keep configuration in one structured object, not scattered constants or long positional argument lists.
- Before running a large job, run the full pipeline on a tiny input to catch shape, device and logic errors quickly.
