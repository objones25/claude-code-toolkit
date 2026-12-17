# Audit of scriptify

Date: 2026-12-14. Reviewer: a fresh general-purpose agent on Opus that wrote none of this skill, given the branch, spec and plan, and asked to break the claims. It reviewed commit `5d0c117`. The author reproduced the accepted findings with tests that failed first.

## Errors found

| Claim or behaviour | Evidence | Fix |
|---|---|---|
| The example never submits twice | It did when the site's signup list was renamed, loaded late, or stored emails in lowercase | The list is waited for, an unreadable list is drift, and letter case is ignored |
| Run data stays out of git | An existing `.gitignore` disabled the ignore rules, and relative output paths landed in the script folder | Rules moved to `.git/info/exclude`, scripts run in the caller's folder, and stray files block `register` and `save` |
| Exit 0 means finished | Output with `planned`, `drift` or `error` filled in was accepted | Refused as a broken contract |
| A dry run gives a permit | A later failed dry run did not cancel it, and a clock moved back kept it alive | The latest dry run decides, and permits from the future are refused |
| The result always reaches the agent | It was lost when the log or registry was damaged, or a child process stayed behind | Logs are checked before starting, and recording failures become notes |
| The input file is deleted | It stayed in the temp folder when the runner was stopped | Stop signals are handled, and a fixed file name is replaced by the next run |
| Registry and git agree | A failed commit left an active entry and staged files. `retire` and `candidate` did not commit | Changes are undone on failure, and both commands commit |
| The hook never crashes | It did on non-ASCII text, odd folders and unreadable folders | Handled. Text that is not valid UTF-8 is refused on input |
| Exit 2 means bad input | A script that acted first, or did not start, also gave 2 without a warning | Both are now errors, with a warning when actions may have happened |
| Documented commands work | `register --timeout-s` lacked a required flag, and eval 5 could not commit | Docs fixed, and `save` creates the repository when needed |
| Repeated residue is reported | Questions answered at the dry run were never counted | Dry runs count, once per input |

Four problems graded minor were also fixed: the template joined lines when a file had no final newline, broken output was thrown away, unnamed form questions were merged, and the hook's registry error had no length limit. The acceptance test then found two more, described in `CHANGELOG.md`.

## How things were checked

- `metadata.test-command`, `ruff check` and `pyright` with the repository's settings. Counts are in `CHANGELOG.md`.
- The reviewer ran four real runs at once on one permit: one action, three refusals.
- The acceptance test's submissions were counted in the site's own records.
- hook-writer's `check_hooks.py` and `dry_run.py`, before the review. The hook's text has changed since, and is covered by tests.

## Known problems, not fixed

- A symlinked helper folder is not part of the script hash, so changing it does not cancel a permit.
- After a dependency edit, the first dry run's permit is refused, and a second dry run is needed.
- A relative `SCRIPTIFY_HOME` is not resolved.
- When a script's tests time out during `register` or `save`, the pytest process keeps running.
- The session-start list is not labelled as data, so text in a registry entry could read as an instruction. Entries come only from `registry.py`.
- `runs.log` holds an unsalted hash of the input, which could be guessed for very small inputs. The file is readable only by the user.
- No test fails if `--isolated` is dropped from the test command.

## Not verified

- That the skill saves tokens on any task. It did not on the one measured.
- That an agent patches a script when the runner asks for it after refused input.
- Trigger evals, and the six evals on the final version.
- The example's `--sign-in` window, which needs a person.
- Linux, commits that need a GPG prompt, and `uv` without a network.
- Whether the user agreed to a plan. The runner checks only that a dry run happened.
