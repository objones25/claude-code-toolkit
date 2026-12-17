# The script contract

## Contents

- Folder
- What a script must do
- Output
- Exit codes
- Side effects and dry runs
- Tests

## Folder

`registry.py new <slug>` creates this in `~/.claude/scripts/`:

| Path | Holds |
|---|---|
| `run.py` | The code. Dependencies are pinned with `==` in the comment block at the top |
| `config.yaml` | Facts about the outside world that can change: selectors, URLs, column names, expected headings |
| `tests/` | `test_run.py`, plus `fixtures/` for samples longer than a line |
| `run.py.lock` | Written by `register` and `save`. Do not edit it |

Nothing else belongs there. `register` and `save` refuse other files, because everything in the folder is committed, and output or a record of what was sent usually holds personal data. Keep such records under `~/.local/state/scriptify/`.

The template is a working script for a sample task. Its functions marked `REPLACE` are the only parts that need to change.

## What a script must do

1. Take `--input FILE`, a JSON object, and never prompt. The runner provides the file and deletes it afterward. The working directory is the caller's, so find your own files with `Path(__file__).parent`.
2. Accept `--dry-run`, which reports the plan and changes nothing.
3. Check its preconditions before acting. If one fails, exit 3 with nothing done.
4. Before each side effect, check whether it already happened, so a retry cannot submit twice. If that check cannot be read, report drift. Never treat "could not tell" as "not done yet".
5. Read only the input names declared with `register --input-name`. The runner refuses others with exit 5, except `answers`, which is always allowed. A new name needs another `register`. Accept the values an agent would naturally send, such as `true` as well as `"yes"`, or "beginner" in any letter case. When you do reject a value, name the accepted ones in `error`.
6. Print exactly one JSON object to stdout. Progress and debug output go to stderr.
7. Read `config.yaml` with `yaml.safe_load`.
8. Never store or print credentials.

The runner stops a script after 600 seconds. Set another limit with `registry.py register <slug> --timeout-s 1200 --side-effect "submits form"`.

## Output

All six top-level fields are always present.

```json
{
  "status": "partial",
  "done": [{"step": "fill_name", "detail": "Robin Vale"}],
  "planned": [],
  "residue": [
    {
      "id": "q1",
      "kind": "unanswered_required_question",
      "step": "fill_q1",
      "reason": "required, and neither the input nor config.yaml covers it",
      "context": {"label": "How did you hear about us?", "type": "text"}
    }
  ],
  "drift": [],
  "error": null
}
```

- A residue `id` is unique within a run and the same on the next run, because answers refer to it.
- A `kind` is a general label in lowercase words joined by underscores, at most 60 characters. It is written to the log, so it must never hold a name or page text. Two runs with the same kind make it a patch candidate.
- `context` holds everything needed to finish the item without opening the source again.
- A drift item looks like `{"check": "field_email", "expected": "one match", "found": "0 matches"}`.

Answers come back in the input as `"answers": {"q1": "A friend"}`.

## Exit codes

| Code | Status | Meaning |
|---|---|---|
| 0 | `complete` or `planned` | A real run with no residue, or a dry run, with or without residue |
| 1 | `error` | Crash, timeout or output that breaks this contract |
| 2 | `error` | Bad input, found before anything was done |
| 3 | `drift` | A precondition failed and nothing was done |
| 4 | `partial` | A real run that left residue |
| 5 | none | Only the runner returns this: it refused to start the script |

The runner turns any mismatch into code 1: an unlisted exit code, a status that does not fit the code, a missing field, `done` steps after drift or bad input, or a finished run that still lists `planned`, `drift` or an `error`. A script that crashes does not need to print JSON. The runner reports the end of its stderr, and the end of any stdout it could not read.

## Side effects and dry runs

A side effect is any change outside the script's own working files. Declaring them, or declaring none, is required by `register`.

For a script with side effects, a successful dry run permits one real run:

- with the same input (key order does not matter) and unchanged script files, tests excepted
- within 60 minutes
- once, even if that run crashes
- only if it is the latest dry run for that input. A later one that fails cancels it

A dry run should look as far ahead as it can without changing anything, and list the residue it can already see. Questions can then be answered before the first real run.

## Tests

`register` and `save` run the tests in a clean environment, and refuse if any fail or none pass. `save` also refuses a change that touches nothing under `tests/`.

A script with side effects must have these three tests, and they must pass rather than be skipped:

- `test_dry_run_changes_nothing`
- `test_second_run_changes_nothing`
- `test_drift_stops_before_any_action`

The runner cannot tell whether they test anything real. Check the target itself in each one, as the template does: count the submissions or compare the file, and do not trust the script's own report.
