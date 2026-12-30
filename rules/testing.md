# Testing

## Test first
- For bug fixes and new behavior, write the test first and watch it fail for the expected reason. Skip this for exploratory work (spikes, notebooks, experiments with unknown results) until other code depends on it.

## Tests define correctness
- If a test fails, fix the code. Never edit the test to match the code, hard-code expected values, special-case test inputs, or loosen, skip or delete an assertion.
- If a test and the code disagree and nothing in the request, docs or code says which is intended, change neither: report the input, the expected and the actual result.
- When asked only for tests, leave production code as it is and report the bugs the tests find.
- If a test looks wrong, leave it failing and explain why in your report.
- Report failing and skipped tests plainly.

## Fast tests
- Run only the computation a test checks. Build or fake any expensive input (training, simulation, a large solve, a repository scan, a subprocess), even when an existing fixture offers the real one. The real operation runs only in its own tests and in an end-to-end test.
- After writing or changing tests, run them with `pytest --durations=5 --durations-min=1` (or the project's equivalent) and report the slowest. Fix any test that is slow for a reason it doesn't check. Don't mark it `slow`, raise a timeout or deselect it instead.

## Writing tests
- Test through the interface that callers use, not private functions or which internal calls were made. A test that breaks when the code is restructured but still behaves the same is tied to the wrong thing.
- Take expected values from somewhere other than the code under test: the spec, a worked example, a result checked by hand. A test that repeats the code's own constant or formula can't show that either is wrong.
- When a change alters the shape of data that outlives a release (a cached file, a saved record, an API reply), test the new code against the old data too. A clean environment never shows this failure.
- Treat a flaky test as a bug, not something to retry.
- Compute a costly read-only artifact once (a module- or session-scoped fixture), and give tests that mutate it their own copy. Never share mutable state across tests to save time.
- For parsers, serializers, stateful objects and numerical routines, add property-based tests beside the example tests, not instead of them: each kind catches bugs the other misses.
  - Compare the result with an independent answer: an inverse function, a slow and obvious reference, or a simple model of the state. In a test with 37 planted bugs, that caught 29 on average; checking only invariants such as a sum, a bound or a shape caught 12.
  - Let the generator reach the edges (zero, empty, equal endpoints). A small range with the edge in it finds more than a wide one.
  - When a generated input fails, put that input in the test file as its own case (`@example` in Hypothesis). A random run may not find it again.
