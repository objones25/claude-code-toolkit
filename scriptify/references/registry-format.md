# The registry and its data

Everything lives in `~/.claude/scripts/`, or in the folder named by the `SCRIPTIFY_HOME` environment variable. It is its own git repository. The first `register` creates it.

| File | Holds | In git |
|---|---|---|
| `registry.json` | Slug, task, triggers, status, input names, side effects and timeout for each entry | yes |
| `~/.claude/scripts/INDEX.md` | The same as a table, with run history. Generated, so edits are lost | no |
| `<slug>/runs.log` | One JSON line per event | no |
| `<slug>/.input.json` | The input, only while a script runs. One left by a killed runner is replaced by the next run | no |
| `<slug>/last_result.json` | Full output of the last run, readable only by the user. It can hold personal data | no |

The files marked "no" are listed in the repository's `.git/info/exclude`, so a `.gitignore` you already have is left alone.

Change the registry with `registry.py`, never by hand: it takes a lock and writes atomically, because several sessions can run at once. `candidate`, `register`, `save` and `retire` each make one commit. If the commit fails, the registry entry goes back to what it was. The runner marks scripts stale without committing, so `registry.json` can show as modified until the next of those commands.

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

`patch_candidates` lists the residue kinds seen on at least two occasions since the last `saved`. An occasion is a finished real run, or the first dry run of an input whose real run left no residue. Repeating a dry run of the same input does not count again. The list also holds `rejected_input` when a run ends in exit 2 and an earlier, different input did too.

If the last line was cut short by a crash, the next event replaces it. The runner refuses to start a script while any other line is unreadable: move `runs.log` aside, which also clears its permits and counts.

Last run, last residue count and drifts in a row are computed from the log and stored nowhere else.

## The session-start list

The hook prints up to 30 active scripts and 10 candidates, most recently used first, each line cut to 200 characters. It only reads. If the registry is unreadable, it prints one line saying so.
