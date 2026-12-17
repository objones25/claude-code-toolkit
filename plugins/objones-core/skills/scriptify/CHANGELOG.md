# Changelog

## 0.1.2, 2026-12-17

`INSTALL.md` starts with the `objones-core` plugin, and copying the folder uses its new place in the repo. No change in behavior. The plugin registers the session-start hook.

## 0.1.1, 2026-12-14

Shorter description (500 characters at most), so that all installed skills fit the listing budget. No change in behavior.

## 0.1.0, 2026-12-14

First version.

- `scripts/registry.py`: find, run, record, create, register, patch and retire scripts in `~/.claude/scripts/`.
- The runner asks for a dry run before any real run with side effects, allows one run at a time, refuses undeclared input names, and turns broken output into an error.
- `register` and `save` run the script's tests in a clean environment and commit to a local repository.
- `hooks/session_index.py`: lists registered scripts and their input names at session start.
- `examples/signup-form/`: a complete browser script with a local test site.
- Independent review: 11 serious findings fixed, and 7 minor ones recorded in `AUDIT.md`.

### Test results by machine

| Date | Machine | Versions | Result |
|---|---|---|---|
| 2026-12-14 | macOS arm64 | Python 3.13.2, uv 0.13.7, Claude Code 2.1.347 | 274 passed, none skipped (`metadata.test-command`, with Chromium build 1255 installed) |

### Acceptance test: the same web form five times

One small registration form on a local test site that is not the bundled example. Each round was a fresh agent, with a made-up person. The skill side ran on commit `68606f1`. Tokens are the total the harness reported per agent, about 69,500 of which is startup context.

| Round | With the skill: tokens | Tool calls | Without: tokens | Tool calls |
|---|---|---|---|---|
| 1, builds the script | 96,911 | 14 | 71,566 | 4 |
| 2 | 76,078 | 7 | 72,131 | 4 |
| 3 | 74,129 | 4 | 71,658 | 4 |
| 4 | 74,370 | 4 | 71,439 | 3 |
| 5 | 76,125 | 7 | 71,704 | 4 |

**The skill did not save tokens or tool calls on this task.** Repeats averaged about 75,200 tokens with it and 71,700 without. By hand the form took only about 2,000 tokens beyond startup, which is less than reading `SKILL.md` costs. A longer task was not tested, so where the skill starts to pay off is unknown.

All 10 registrations were correct, with no duplicates and no residue in any round. On the script the round 1 agent wrote, a dry run submitted nothing, and a renamed form field gave exit 3 with nothing submitted.

Two problems came out of these runs:

- In an earlier attempt, on `608dccc`, round 2 sent `diet` where the script expected `dietary`. The script ignored it and the registration went out without that detail. Input names are now declared and checked.
- In rounds 2 to 5 the script refused `true` where it wanted `"yes"`, and no agent patched it. The runner now asks for a patch when input is refused again. Two more rounds on later commits (73,892 and 73,944 tokens, 3 calls each) were correct, but neither had input refused, so no agent has been seen acting on this.

### Evals

Run once each on 2026-12-14, on commit `608dccc`, in fresh agents, and graded by the author from the files left behind. The skill changed afterward, and the evals were not repeated.

| Eval | Met with the skill | Without | Extra tokens with the skill |
|---|---|---|---|
| 1, first repeat | 5 of 5 | 3 of 5: no tests, not registered | 13,147 |
| 2, side effects | 4 of 4 | 0 of 4: submitted without showing a plan | 1,776 |
| 3, residue | 4 of 4 | 2 of 4: stopped with no output file | 4,832 |
| 4, drift | 4 of 4 | 4 of 4 | 4,494 |
| 5, general patch | 4 of 4 | 3 of 4: patch left uncommitted | 5,547 |
| 6, control | 3 of 3 | 3 of 3 | 3,257 |

Some expectations name the skill's own commands, which an agent without it cannot meet. One run per case shows direction and proves nothing.

`evals/trigger_evals.json` (10 should trigger, 10 near misses) has not been run.
