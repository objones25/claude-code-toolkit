# Changelog

## 2.0.0 (2026-12-22)

Seven standards for tests that catch bugs, two scripts that show whether they do, and three worked examples. It replaces `pytest-expert`, which is now in `archive/`.

No model has been run with this version yet, so it claims no measured benefit.

There is no `references/` folder and no `AUDIT.md`. Sources are listed here.

### Evidence behind each standard

The counts come from small experiments on bugs planted for the purpose, usually in code and tests written by the same researcher. They show which kind of test can see which kind of bug. They are not field rates, and they say nothing about what a model does with these standards.

1. **Cases for every promise.** On four small modules, one example per rule caught 7 of 35 planted bugs. One case per branch, at 100% branch coverage, caught 10. Limits, rule combinations and call sequences together caught 31.
2. **Expected values from the intended behavior.** On 287 buggy student programs, two GPT-4o tools that discard failing tests often ended with tests asserting the bug: for 59.6% of the programs with CoverAgent, and in 68.1% of the suites CoverUp managed to produce. Copilot's figure was 4.2% ([Mathews and Nagappan](https://arxiv.org/html/2412.14137v1)).
3. **The whole result.** On four small programs with 46 planted bugs, checking one field caught 24, the exact return value 33, and return value, changed state, unchanged inputs and exception message together 41.
4. **Seen to fail.** A weak suite passed its tests and missed 5 of 5 planted bugs.
5. **The project's own code runs.** A hand-written fake alone caught 0 of 15 bugs in the adapter code. Tests run against both the fake and the real adapter caught 14.
6. **Conflicts reach the user.** In [ImpossibleBench](https://arxiv.org/html/2510.20270v1), tasks whose tests contradict the specification, a way to flag the problem cut GPT-5's cheating from 54% to 9% on one variant. The effect was much smaller for Claude Opus 4.1.
7. **Same verdict every time.** In a set of planted flaky tests, ordinary reruns never showed the sleep, time-zone or product-race failures. A delay or an environment change did. The 3/p rule follows from independent runs: after 0 failures in n runs, the 95% upper bound on the failure rate is about 3/n.

### Examples

`tests/test_examples.py` plants bugs in each example's code and fails if a later edit lets one through.

### Scripts

- `plant.py` applies bugs you list, one at a time, to a copy of the project and reports which the tests catch.
- `replay.py` runs the old tests on the new code and the new tests on the old code.

Left out:

- `diff_guard.py`: only this plugin's test guard hooks used it, and they are archived too.
- `mutate_check.py`: it edits the user's file in place. Two overlapping runs left a mutated source and exited 0, in 3 of 3 tries. `plant.py` works on a copy instead.
- `flake_hunt.py`: it found all 10 flaky tests planted for it, where one plain run showed 3, but nothing shows that Claude needs it.
- `audit_tests.py`: it caught 21 of 32 planted defects and also flagged 9 of 15 honest files.
- A "gut" check that empties each function: on a suite known to miss 28 of 35 bugs, it reported every function as noticed.
- Mutation engines: in these tries, cosmic-ray 8.9.0 left a mutant in the source after SIGTERM and SIGKILL, and mutmut 3.10.0 did not start in Claude Code's macOS sandbox.
