---
paths:
  - "**/test_*.py"
  - "**/*_test.py"
  - "**/conftest.py"
  - "**/tests/**"
  - "**/*.{test,spec}.{ts,tsx,js,jsx}"
  - "**/*_test.go"
---

# What makes a good test

- Test behavior through the public interface, not implementation details, so a refactor doesn't break the suite.
- Make each test about one behavior, and name it for that behavior: `test_rejects_negative_quantity`.
- Cover the negative space: invalid input, boundaries, empty cases, and the errors that should be raised.
- Assert specific values. `assert result` and `assert result is not None` rarely catch the bug.
- Mock only what you don't control: network, clock, randomness, external services. Don't mock the code under test.
- Keep tests deterministic: seed randomness, freeze time, and avoid sleeps and dependence on test order. Treat a flaky test as a bug, not something to retry.
- Compute a costly read-only artifact once (a module- or session-scoped fixture), and give tests that mutate it their own copy. Never share mutable state across tests to save time.
- Use property-based tests for code with clear invariants, such as parsers, serializers and numerical routines.
