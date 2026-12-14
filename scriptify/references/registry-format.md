# The registry and its data

Everything lives in `~/.claude/scripts/`, or in the folder named by the `SCRIPTIFY_HOME` environment variable. It is its own git repository. The first `register` creates it.

| File | Holds | In git |
|---|---|---|
| `registry.json` | Slug, task, triggers, status, side effects and timeout for each entry | yes |
| `INDEX.md` | The same as a table, with run history. Generated, so edits are lost | no |
| `<slug>/runs.log` | One JSON line per event | no |
| `<slug>/last_result.json` | Full output of the last run, readable only by the user. It can hold personal data | no |

Change the registry with `registry.py`, never by hand: it takes a lock and writes atomically, because several sessions can run at once.

## Statuses

| Status | Meaning |
|---|---|
| `candidate` | Done once by hand. No script yet |
| `active` | Has a script whose tests pass |
| `stale` | Stopped being useful. The runner refuses it until it is registered again |
| `retired` | No longer needed. Left out of `find` and the session-start list |

The runner marks a script stale when either of these holds since the last `register` or `save`:

- 3 runs in a row ended in drift. A dry run that drifts counts. A successful dry run is ignored.
- Residue made up more than half of all steps, averaged over the last 3 finished runs.

## The log

Each line has `ts`, `kind`, `input_hash`, `script_hash`, `exit_code`, `done_count`, `residue_count` and `residue_kinds`. It never holds input values or page text. Kinds of event:

| Kind | Written |
|---|---|
| `start` | Before a real run starts. It uses up the dry run's permit |
| `run` | After a real run |
| `dry_run` | After a dry run |
| `saved` | After `register` or `save`. Drift and residue counts start again from here |

A `start` with no `run` after it means the runner was killed. Actions may have happened.

Last run, last residue count and drifts in a row are computed from the log and stored nowhere else.

## The session-start list

The hook prints up to 30 active scripts and 10 candidates, most recently used first, each line cut to 120 characters. It only reads. If the registry is unreadable, it prints one line saying so.
