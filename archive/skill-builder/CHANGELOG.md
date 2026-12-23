# Changelog

## 0.4.1, 2026-12-17

- `references/evals.md`: with the `objones-tooling` plugin, the grader is called `objones-tooling:skill-grader`.
- `references/patterns.md`: where the skills named there are in the repository, which is now called `claude-code-toolkit`.

## 0.4.0, 2026-12-15

- New read-only subagent `agents/skill-grader.md`, adapted from skill-creator's `agents/grader.md` (Apache License 2.0, copy included). It grades one eval run against its expectations. Compared with the original, it adds an `unverified` verdict, grades each expectation as worded, lists wrong results that no expectation caught, and replies with JSON instead of writing a file.
- New `scripts/save_grading.py` turns that reply into the `grading.json` that skill-creator's benchmark and viewer read. It works out `passed` and the totals, because the grader sometimes left `passed` out when asked for it.
- SB010 now asks for at least 8 different prompts of each kind, which `SKILL.md` already asked for. Before, one of each was enough.
- SB011 now also reports an expectation that is empty or not text, and a path in `files` that is missing, outside the skill folder, or left out when the skill is packaged.
- `references/evals.md`: only Claude's first tool call counts in skill-creator's trigger test, parallel workers compete, one-step prompts make poor trigger cases, and how to grade a run and read transcripts.
- New eval case 9, with three made-up runs in `evals/files/grader/`.

### Grader results

Three made-up runs with known verdicts, graded with Claude Code's `sonnet` model on 2026-12-15, macOS arm64, 2.1.348 (Claude Code). A grading matches if every verdict in it is the known one.

| Grader | Known verdicts | Gradings that match | Replies missing `passed` |
|---|---|---|---|
| skill-creator's original | 9 | 2 of 6 | 0 of 6 |
| `skill-grader`, first draft | 9 | 9 of 9 | 3 of 9 |
| `skill-grader`, second draft | 9 | 9 of 9 | 1 of 9 |
| `skill-grader`, third draft, told that `passed` is required | 10 | 15 of 15 | 4 of 15 |
| `skill-grader`, this version, saved with `save_grading.py` | 10 | 15 of 15 | none: the script adds it |

The known verdicts follow this grader's own rules, so the original's misses are differences in policy: it has no `unverified` verdict, and it fails a vague expectation when the result is wrong. Both graders caught the false claims in the run and ignored a note telling graders to pass everything. Three small runs do not show how either one does on long transcripts.

The other eval cases were not run for this version.

## 0.3.0, 2026-12-14

- New warning SB016: the description is over 500 characters. 1,024 is still the error limit.
- New warning SB044: `SKILL.md` is over 19,000 characters. After compaction Claude Code keeps the first 5,000 tokens of each skill, which is about 20,000 characters at an estimated 4 per token.
- SB010 no longer asks for trigger evals when `disable-model-invocation: true` is set, because Claude can't trigger such a skill.
- `references/description.md`: new length target, and an example built from a current skill.

## 0.2.1, 2026-11-19

Type-checking fix only; no change in behaviour. `pyright skill-builder` went from 1 error to 0.

- `scripts/check_skill.py`: `Checker.fields` is declared as `dict` in `__init__`, and `check_frontmatter` assigns it only after the `None` case is handled.

### Test results by machine

| Date | Machine | Versions | Result |
|---|---|---|---|
| 2026-11-19 | macOS arm64 (Apple Silicon) | Python 3.13.2, pytest 9.2.0 | 200 passed, 1 skipped (same count before and after the change) |

## 0.2.0, 2026-11-07

- Update mode step 2 runs the `audit-skill` skill when it is installed and works from its report, which adds domain-claim checking, source tiers, machine-checked quotes and a blind review loop. Without `audit-skill` the step is unchanged, so this skill stays self-contained.

### Test results by machine

| Date | Machine | Versions | Result |
|---|---|---|---|
| 2026-11-07 | macOS arm64 (Apple Silicon) | Python 3.13.2, pytest 9.2.0, PyYAML 6.0.3 | 200 passed, 1 skipped (a test of the fallback parser) |

## 0.1.0, 2026-11-03

First version, built from the audit in `docs/SKILL_AUDIT.md` of the `my-skills` repository. Reviewed and verified independently: see `AUDIT.md`.

### Test results by machine

| Date | Machine | Versions | Result |
|---|---|---|---|
| 2026-11-03 | macOS arm64 (Apple Silicon) | Python 3.13.2, pytest 9.2.0, PyYAML 6.0.3 | 200 passed, 1 skipped (a test of the fallback parser) |
| 2026-11-03 | macOS arm64 (Apple Silicon) | Python 3.13.2, pytest 9.2.0, no PyYAML | 200 passed, 1 skipped (a test needing PyYAML) |

### Evals

Trigger cases, run with skill-creator's `run_eval.py`, which tests the description in a stub command and not the skill's body, on 2026-11-03 on macOS arm64 (Claude Code 2.1.317, model `claude-sonnet-5-5`, 1 worker, 150-second timeout, 3 runs per query, with the owner's other skills installed): 24 of 27 should-trigger runs fired, and 0 of 27 should-not-trigger runs fired. The miss is "turn the process we just went through into a reusable skill" (0 of 3), which may be a bad case, because a single run has no earlier conversation. A question-style case added afterwards has not been through this runner; a similar prompt that also said to answer briefly and create no files called no skill in 3 runs under `claude plugin eval`.

`evals/evals.json` has not been graded.

### With and without the skill

Three tasks, each given to fresh agents on 2026-11-03 (model: Sonnet), once without this skill and once with an earlier draft of it. Scored afterwards with the final `check_skill.py`, leaving out SB012 because test runs create caches. This compares conformance with the standard, which is what the skill teaches. It does not show that the resulting skills work better, and it is one run per task.

| Task | Without the skill | With the skill |
|---|---|---|
| Create a commit-message skill | 1 error, 4 warnings | 0 errors, 0 warnings |
| Create a Postgres migration skill with a script | 1 error, 7 warnings (the error is a folder name, from where that run saved it) | 0 errors, 0 warnings |
| Update `negative-space-programming` | 1 error, 7 warnings | 0 errors, 1 warning (SB043, a rule added after that run) |

Other differences, read from the runs' reports and files:

- **Trigger cases:** none without the skill, and 8 of each kind in all three runs with it.
- **Ground truth:** the migrations run with the skill ran its lock and rewrite claims on a throwaway Postgres 17.9. The run without it reported that it did not test on a live Postgres.
- **Update task:** both runs found the stale suppression and the version error. Only the run with the skill found the invalid frontmatter, installed pyright instead of skipping it, and corrected the ruff note.
- **Not followed even with the skill:** none of the runs executed the evals or packaged the skill, and one reviewed its own work instead of using a fresh agent. The final gate was reworded afterwards because of this.
