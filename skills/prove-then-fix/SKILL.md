---
name: prove-then-fix
description: Hunts bugs that the tests miss, using independent reviewers who must prove each finding with a runnable repro, then fixes each one test-first. Use for an adversarial review, a bug hunt, or a second pass before shipping a batch of work.
---

# Prove, then fix

A passing suite shows what its author thought to check. In one session, about 40 new components all passed their own tests and a browser harness; independent reviewers then found 46 real bugs and 6 security issues in scripts, and all 46 bugs reproduced for the fixer.

This is for a body of code. For one pass over a diff, use a code review skill. For a security review alone, use `security-audit`, and to measure whether the tests would notice a bug, `test-the-tests`.

## Rules

- **Reviewers get the code and the brief, nothing else from the builder.** No summary, no "this part is solid", no list of what was tested. A reviewer given a conclusion tends to confirm it. So start fresh agents, never forks of the session that built the code.
- **No repro, no finding.** It needs a command or script that was run and the output it printed. Anything else goes under "suspected". Three real bugs beat twenty nits.
- **Reviewers don't edit the code.** They work on copies, so each repro still fails when the fixer runs it.
- **The fixer reproduces before changing anything.** A reviewer's cause or suggested fix can be wrong while the symptom is real.

## Steps

- [ ] 1. **Split** the code into 2 to 4 scopes that can each be read in full, along module lines. More reviewers than that means more overlap to merge.
- [ ] 2. **Review.** Fill in [references/reviewer-brief.md](references/reviewer-brief.md) once per scope and start the reviewers in parallel as `objones:lean-worker` agents (general-purpose if they need a browser tool, an MCP server or a skill), each with its own scratch folder and port. The brief lists the bug classes that passing tests tend to miss.
- [ ] 3. **Merge** the reports into findings files: one numbered item per defect, duplicates joined, with file and line, the repro's path and output, and the suggested fix. Keep "suspected" items marked as such. Keep repro scripts somewhere the fixer can read. Before you put a finding off, run the code path it names: one deferred as "stale text" was a crash on every new run.
- [ ] 4. **Fix.** Give [references/fixer-brief.md](references/fixer-brief.md) and a findings file to a fixer, with the same choice of agent type. Whether that is the builder or a new agent depends on cost: see step 4 of `agent-crew`.
- [ ] 5. **Verify** yourself: run the whole suite and any harness, and read the diff of the test files. If an existing assertion got weaker, send that item back to step 4.
- [ ] 6. **Recheck.** Send the fixes back to the reviewer, or to a new one by the same cost rule, and repeat until a round finds nothing serious. Fixes have brought in serious new bugs while every test passed. If the recheck after a component's second fix round still finds serious bugs in it, stop patching: one component had its earlier bugs fixed and three new serious ones at that point. Look for what the findings share, such as state kept in two places or a case every caller must remember, and take the user a choice between a redesign that removes it and another round, with what each would cost. Then report what was fixed, what didn't reproduce and every conflict.

## One fixer or several

Use one fixer unless the findings fall into groups that share no files, tests included. Then give each fixer its own findings file and the list of files it owns, because agents editing the same file overwrite each other. Shared files belong to nobody in the group: a fixer that needs a change there reports the exact edit, and one integrator (you, or a last agent) applies them all.

## When a fix conflicts with a test

If the suggested fix breaks an existing test, find out why the test expects that. When it records evidence (a spec, a measured value, a past bug, a documented decision), keep the test and design a different fix. When nothing says which behaviour is meant, change neither. Either way, report the conflict, because picking a side silently hides a decision that belongs to the user.
