# Writer brief

A default to adapt. Fill every {placeholder}.

---

Repo: {repository path}. Read {its conventions file} first. Scratch folder, yours alone: {scratch folder}.

A script made every one-step change to the code (a flipped comparison, and/or swapped, one clause dropped, a `not` dropped, branches swapped, + for -, a whole number plus one, True for False, one string dropped from a table, and the same inside regular expressions). Each was planted alone and the related tests run. {survivors file} lists the ones in your modules that no test noticed: id, file, line, function, kind, the original text and what replaced it.

Your modules: {modules}. Your test files: {test files}.

## The job

For each function with survivors, read it and work out what each surviving change would do to a real input. Then either add tests that pin the behaviour down, or class the change without a test as one of:

- `equivalent`: no input gives a different result. Say why.
- `limit`: a size, time-out, retry count or performance number where the change shows nothing a user could notice.
- `unreachable`: a defensive branch no input reaches.
- `not worth it`: only the wording of a log line or similar.

A threshold the user can see (a rule of 30 days, a cap on rows shown) is not a `limit`: it needs a test at the boundary. One table-driven test can cover many survivors, so prefer adding rows to an existing parametrized test.

## Rules

- Edit only your test files. Never edit the code under test, and run no git command that writes.
- If a test of clearly intended behaviour fails on the unchanged code, you found a real bug. Don't keep that test in the suite: put it in your evidence file with the actual and expected result, and report it.
- Name tests for the behaviour, use made-up data, keep each well under a second, and assert results, not that code ran.
- Never plant by hand a change on a line that signals or stops a process.
- Other writers are editing other test files now. Touch no shared helper file: build what you need in your own test file. Keep your scratch files in your own folder, because same-named helpers in a shared one get overwritten.

## Measuring

`{run command with --only <ids> --jobs 3 and your own out file}`

It first runs the whole unchanged suite and refuses to go on if that fails, which can be another writer's half-written test: wait a minute and retry, at most 5 times. Run one measurement at a time, in the foreground, in batches of at most 150 ids. Remeasure every survivor you wrote a test for, until each is caught or classed.

## Finish

- Run {the project's full check}. If it fails only in another writer's file, say so.
- Write `{scratch folder}/evidence.md`: per module the count now caught, a table of every survivor left with its class and a one-line reason, and the real bugs.
- Reply under 3,000 characters: counts per module (given, caught, classed by class, open), real bugs with file and line, the slowest new test, what you did not check, and the evidence path.
