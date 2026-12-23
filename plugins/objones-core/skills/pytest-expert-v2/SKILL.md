---
name: pytest-expert-v2
description: "Python tests that catch real bugs. Use when writing or changing pytest tests, fixing failing or flaky ones, reviewing a suite, adding a regression test for a bug fix, or judging tests an AI agent wrote or that went green suspiciously, even if the user only hears \"all tests pass\". For shell-script tests use bash-scripting-specialist."
metadata:
  version: 2.0.0
  test-command: "uv run --isolated --no-project --with pytest --with hypothesis --with httpx python -m pytest tests"
---

# Pytest expert v2

Python tests that fail when behavior is wrong and pass when it is right.
Size the work to the change: a one-line fix needs one regression test, seen failing before the fix. Each "Done when" covers the behavior you were asked to test or change, not the whole module.

## Standards

### 1. Every promise has a case, at its limits and where rules meet
One example per rule leaves most bugs alive. Choose inputs on which the right rule and a plausible wrong one give different answers: at a limit and either side of it, a tie, a remainder, a non-default value, a repeated call. Test an object that holds state as sequences of calls. Where callers can overlap, start both and force the order with a gate the test releases.

Done when each sentence of the contract, including what raises and what is left unmodified, has a test, each limit is tried on both sides, and rules that affect each other share a case.

### 2. Expected values come from the intended behavior
A value copied from the code's output records its bugs. Take it from the spec, hand working or a slow, obvious reference. Judge generated inputs the same way, or by an inverse or exact relation, and keep literal examples beside them. Give an approximate comparison a tolerance chosen from the size of the numbers: above rounding noise, below the smallest error that matters.

Done when every expected value has a source other than the code under test, visible in the test or stated in your report.

### 3. Each test checks the whole result
Checking one field, a type or a length lets wrong results through. Assert the full value, the changed state and what had to stay the same, so that extras fail too. A refused call leaves the state as it was. Where values are fitted or computed from history, nothing is learned from held-out or future data: changing it leaves them unchanged.

Done when every operation that writes, acquires or calls out has a case that makes it fail part-way (and one that cancels it, if async), followed by a check of the state left behind.

### 4. Each new test has been seen to fail for a plausible bug
A test never seen failing may be unable to. The failure that counts is an assertion about the behavior the test names, on the code before the fix or with one plausible bug planted. An import or fixture error shows nothing.

Done when every planted bug was caught, and each new test failed for one of them or on the code before the fix; name any that didn't and why.

### 5. The project's own code really runs, and doubles stand only at the outer edge
A replaced project function hides its own bugs. Double only what is slow, remote or nondeterministic. The double answers according to what it was asked and can fail at any call; say when it has not been checked against the real service. Where parts meet (entry point, configuration, stored format, package data), one test uses the real ones in the form users get them: the installed package, stored data written by an earlier version.

Done when no project function on the tested path is replaced, and results are read back independently of the code that wrote them: a second connection, the file itself, the request the double received.

### 6. A passing suite comes from better code, and conflicts reach the user
A test edited to match the code no longer checks it, and a regenerated snapshot is an edited expected value. Where the test, the code and the stated intent disagree and nothing settles it, leave all three as they are and give the user the input, both results and the question. Where the intent shows that a test is wrong, say so, and change what it checks only if the user asked for test changes or agrees.

Done when the code follows the rule rather than the tested inputs, and `replay.py` shows no alarm, or each alarm is explained as a change the user asked for or agreed to, or as a conflict you have put to them.

### 7. A test gives the same verdict every time
A verdict that varies hides real failures. Tests control time, order and randomness, and wait on events instead of sleeping. Reproduce a flaky test by a command and name its cause before editing; if plain reruns stay green, vary order, hash seed, time zone or workers, or widen the suspected gap with a delay. The fix removes the cause or fixes the product; reruns, longer sleeps and skips leave it there.

Done when new tests pass alone and with the rest, and a repaired flaky test's command passes at least 3/p times, each in a fresh run, where p is the failure rate measured before the fix. If that takes too long, force the cause so it fails every time, or report how many runs you did.

---

- A suite that already does this is left alone, and saying so is a complete answer.
- When a standard can't be met, say which one and why.
- When the user asked only for tests, production code and dependencies stay as they are; propose any change they need.

## Scripts

Run them from the project's root with the Python that runs its tests. Both need a git repository, work on throwaway copies and exit 0 for nothing found, 1 for findings, 2 when they could not check. Arguments after `--` go to pytest. Neither result says that the tests are good.

### `plant.py`: do the tests catch these bugs?
Run this for tests of code that already works, or a suite in doubt. For a bug fix, seeing the test fail before the fix is enough.

```bash
python ${CLAUDE_SKILL_DIR}/scripts/plant.py - <<'JSON'
[{"name": "limit is exclusive", "file": "src/shop/cart.py", "old": "qty <= limit", "new": "qty < limit"}]
JSON
```

Write usually 3 to 5 bugs from the required behavior: a limit off by one, steps in the wrong order, an ignored argument, a dropped last item. Each `old` occurs exactly once in `file`.
- `CAUGHT` counts when the first failure message is about that behavior.
- `MISSED` needs a case whose expected value comes from the intent, or the reason no caller could tell the difference.
- A test that no bug made fail is still unproven. The script cannot see bugs you did not list, wrong expected values or flakiness.

### `replay.py`: did the tests change to get to green?
Run this after changing code or existing tests, against the commit you started from.

```bash
python ${CLAUDE_SKILL_DIR}/scripts/replay.py <start commit>
```

- `ALARM` means an old test fails on the new code, or passed before and is now gone, skipped or failing, or a new test fails. A `note:` line names a test that was moved or renamed.
- A new test that also passes on the old code does not show the change. `UNPROVEN` ones could not load there, so see them fail another way.
- `--tests PATH` marks test data kept elsewhere, such as an expected-output folder. It cannot see code that special-cases a test's input or detects pytest, tests weakened while nothing is broken, or helpers and expected output outside the test folders.

## Examples

- Behavior depends on history (rules over state and time): [examples/rules_over_time/](examples/rules_over_time/) compares random call sequences with a small model, with few enough objects that calls collide.
- Tests pass but you doubt them: [examples/weak_suite/](examples/weak_suite/) uses worked values that separate rival rules.
- The code talks to something a test cannot run: [examples/outside_service/](examples/outside_service/) fakes it at the outer edge and makes each call fail in turn.
