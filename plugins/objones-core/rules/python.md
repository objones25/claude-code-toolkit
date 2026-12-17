---
paths:
  - "**/*.py"
  - "**/pyproject.toml"
---

# Python

- Type every function signature and keep the type checker clean. If you suppress a type error, give the reason in the same line.
- Run the project's formatter and linter (ruff by default) rather than formatting by hand.
- Use `assert` only for checks that matter during development. `python -O` strips it, so an invariant that must hold in production needs an explicit `raise`.
- Catch the narrowest exception that applies. Never write a bare `except:` or an `except Exception: pass`. When you catch something, log it with context, re-raise it, or translate it into a domain error.
- Use `logging` instead of `print` in library and service code. Use `logger.exception` inside `except` blocks so the traceback is kept.
- Prefer `pathlib`, f-strings, dataclasses (frozen when the value shouldn't change), and context managers for anything that needs closing.
- In async code, never call blocking I/O directly. Bound concurrency with a semaphore or a TaskGroup, and set a timeout on every await that touches the network.

## Functions and modules
- Keep the public surface small: expose as little as possible, mark helpers private with a leading underscore, and declare exports with `__all__`.
- Make optional and boolean parameters keyword-only. A call like `f(x, True)` hides what `True` means.
- Return concrete types, and return an optional only when "nothing" is a meaningful result.
- Signal failure with a specific exception, not with `None`, `-1` or an error string.
- Parse, don't validate: turn raw input into typed objects at the boundary, then pass those objects inward so inner code can trust them.
- Use enums or literals instead of free-form strings, and separate types instead of combinations of flags.
- Never use a mutable default argument, and don't mutate inputs unless the function's name says it does.

## Experiments and numerical code
- Seed every source of randomness, and record the seed, config, code version and environment with each run's results. A result you can't reproduce isn't a result yet.
- Assert shapes, dtypes and value ranges at function boundaries, and check for NaN or Inf where they could show up. Numerical bugs usually produce wrong numbers, not crashes.
- Keep configuration in one structured object, not scattered constants or long positional argument lists.
- Before running a large job, run the full pipeline on a tiny input to catch shape, device and logic errors quickly.
