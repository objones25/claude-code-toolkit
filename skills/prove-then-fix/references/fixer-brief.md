# Fixer brief

A default to adapt. Fill every {placeholder}. If the fixer won't load the project's testing and verification rules by itself, paste them in.

---

Fix the findings in {findings file}. Repository: {path}. Repro scripts: {paths, and how to start anything they need}. Test command for the affected files: {command}. Full suite: {command, or "don't run it, the coordinator will" if it takes over 5 minutes}. You own {files and folders}; edit nothing else.

The testing and verification rules apply. For each item, in order:

1. Run the repro and see the reported output. If it doesn't happen, say what you saw and change nothing for that item. "Suspected" items are verified this way first.
2. Write a test that fails for the same reason. Load the code the way the repro did: a test that injects or imports it differently can pass with the bug still there.
3. Run it and watch it fail.
4. Fix the root cause. If other code has the same fault, fix it there too, or report it when it is outside your files. A suggested fix is a suggestion.
5. Run the test and watch it pass, then run the affected test files. After the last item, run the full suite once, unless the line above leaves it to the coordinator.

Never weaken, skip or delete an existing assertion. If a fix breaks one, find why it is expected: if it records evidence (a spec, a measurement, a past bug), keep it and design a different fix; if nothing says which behaviour is meant, leave both and report.

Report, per item: fixed (with the test's name), not reproduced, or blocked. Then every conflict between a suggested fix and a test and what you did, any edits needed in files you don't own (exact old and new text), and the final test output.
