# Testing

## Test first
- For new behavior and bug fixes, write the test first and watch it fail for the expected reason. Then write the minimum code that passes. A test you never saw fail might not be able to fail.
- Exploratory work (spikes, notebooks, experiments with unknown results) can skip this. Add tests once other code depends on it.

## Tests define correctness
- If a test fails, fix the code. Never edit the test to match the code, hard-code expected values, special-case test inputs, or loosen, skip or delete an assertion.
- If a test looks wrong, stop and explain why. Change it only with the user's agreement.
- Report failing and skipped tests plainly.

## Fast tests
- Run only the computation a test checks. Build or fake any expensive input (training, simulation, a large solve, a repository scan, a subprocess), even when an existing fixture offers the real one. The real operation runs only in its own tests and in an end-to-end test.
- After writing or changing tests, run them with `pytest --durations=5 --durations-min=1` (or the project's equivalent) and report the slowest. Fix any test that is slow for a reason it doesn't check. Don't mark it `slow`, raise a timeout or deselect it instead.
