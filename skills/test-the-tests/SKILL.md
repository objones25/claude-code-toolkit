---
name: test-the-tests
description: Measures whether a Python test suite would notice a bug, by planting every one-step change to the code and its regular expressions, and then gets the unnoticed ones covered. Use when the user asks whether the tests are any good, whether a bug could be introduced with the tests still passing, for mutation testing, or before restructuring code whose tests must be trusted.
---

# Test the tests

A hand-picked list of planted bugs flatters the suite. In the session this comes from, tests written against such a list caught 99% of it, and three lists written by agents who had not seen the tests then scored 82%, 74% and 64%. Planting every one-step change instead showed 64% caught of 6,192, and covering the rest turned up nine real bugs.

For hunting bugs in the code itself, use `prove-then-fix`.

## Never

- **Plant nothing on a line that signals or stops a process.** One change turned `os.kill(pid, 0)`, a check that a process is alive, into a hang-up signal. A test ran that code as a real subprocess of the session, and it closed the session doing the work. `run.py` leaves such lines out; keep that when writing changes by hand.
- **When a run stops for no reason, find the cause before resuming.** Resuming closed the same session a second time.
- **Stand in for every program the code can start** (`--stub claude,osascript`), and let the run keep its throwaway HOME. A planted bug may reach a call that the tests normally fake.

## Steps

- [ ] 1. **List** the changes. Both scripts take the repo, the package folder and an output file:
  `python scripts/code_changes.py <repo> <package> code.json` and `python scripts/regex_changes.py <repo> <package> regex.json`. Run both: where the logic lives in patterns and tables, code changes alone miss it. Patterns built with f-strings are skipped, so say so in the report.
- [ ] 2. **Run** each list, in the background, from a scratch folder: `python scripts/run.py <repo> code.json out.json --python <interpreter> --stub <programs>`. The interpreter needs pytest and the project's dependencies, and must import the package from the working folder. It refuses to start if the unchanged suite fails, plants one change per private copy, runs the test files that import the changed module, and resumes from `out.json`. About 6,000 changes took 50 minutes at 8 jobs.
- [ ] 3. **Recheck** the survivors of a helper that is tested through its caller, such as a parser: `--users --only <ids>` with a new output file also runs the tests of the modules that use it. That caught 10 of one parser's 16 survivors in 80 seconds, where the whole suite took minutes. Leave it off elsewhere: it caught none of 60 from other modules and would have doubled the run.
- [ ] 4. **Report** caught and survived per module and per kind before anyone writes a test. This is the baseline. Then ask the user which modules are worth covering, and say how long it will take: covering every survivor took about five hours in the session this comes from, and nobody had been asked.
- [ ] 5. **Cover** the survivors. Split the modules into groups that share no test files, give each group its survivors and [references/writer-brief.md](references/writer-brief.md), and start one writer per group. Each survivor ends as a test or as one of four classes with a reason.
- [ ] 6. **Rerun** the survivors yourself on the committed tests. Writers measure under load and against half-finished neighbours, so their counts are claims until then.
- [ ] 7. **Fix** the real bugs the writers report, each with a test that fails first. A new test of intended behaviour that fails on unchanged code is a bug, and is never kept in the suite failing or bent to pass.
- [ ] 8. **Measure blind**, once: a fresh agent that may read the code but nothing under the tests writes 50 changes of kinds the scripts don't make (wrong variable of the same type, a slice, a swapped string method, a plausible other constant), and proves by running that each one changes a result. Report that score as it is. Tests written to cover a blind list make it useless as a measure, and a list told to avoid the earlier ones is harder than they were, so scores across rounds don't compare.

## What the numbers mean

- **A survivor is not always a gap.** About half of what survived at the end only added one to a number such as a time-out. `return []` changed to `pass` at the end of a function that returns `[]` anyway is the same program.
- **A catch by time-out is weak.** It means the changed code hung, not that an assertion failed. `out.json` records what caught each change in `by`.
- **Stopping at the refusal hides a hole.** Tests that only saw a 403 passed when the refused action ran anyway. Assert that nothing happened as well.
- **The suite grows.** 1,672 tests became 2,979 here. If there is a time budget, time the suite on a quiet machine before and after.

## Load

Seven writers each running their own measurements took a 14-core machine to a load of 48: the suite took 49 seconds where it takes 19 on a quiet machine, and one writer started a check it had been asked to hold. Give each writer 3 jobs, start nothing else heavy until they finish, and don't read a time or a time-out taken under load as a result.
