# Evals

Evals answer two separate questions: does the skill load when it should (triggering), and does loading it make the work better (output quality)? A skill can pass one and fail the other, so write both.

## Formats

Use skill-creator's formats, so its tools can run these files without conversion.

### `evals/trigger_evals.json`

```json
[
  {"query": "my pytest suite fails randomly in CI", "should_trigger": true},
  {"query": "write a bash script to rotate logs", "should_trigger": false}
]
```

Write at least 8 of each kind. Queries should sound like real requests, with concrete details. Should-not-trigger cases should be near misses that share vocabulary with the skill, since obviously unrelated requests test nothing. Should-trigger cases need enough work in them: Claude may do a one-step request such as "read this file" without any skill, so a miss there says little about the description.

### `evals/evals.json`

```json
{
  "skill_name": "my-skill",
  "evals": [
    {
      "id": 1,
      "prompt": "A realistic request",
      "expected_output": "What a good result looks like",
      "files": ["evals/files/sample.py"],
      "expectations": ["A statement a grader can check against the output"]
    }
  ]
}
```

Optional fields that have proved useful in existing skills:

- `verified_facts`: the executed result behind the expectations, so the key is itself evidence.
- `targets`: the audit finding this case guards against.

## Writing good cases

- **Check facts:** "states the total as 7,298,617,344" beats "gives the right parameter count".
- **Include a control:** a case where the right answer is that nothing is wrong. This catches over-correction.
- **Turn each bug into a case:** when the skill gets something wrong, add a case first and then fix it.
- **Keep one claim per expectation,** so a failure says what failed.
- **Put fixtures in `evals/files/`,** and list them in `files`.

## Running them

| Goal | Tool |
|---|---|
| Trigger rates and description tuning | skill-creator's `run_loop.py` and `run_eval.py`, which read `{query, should_trigger}` |
| With-skill and without-skill comparison, using `evals.json` | skill-creator's benchmark workflow |
| Isolated runs with graders, in a plugin | `claude plugin eval`. Output-quality use is untested here. It uses a folder per case, holding a prompt file, a `case.yaml`, or both, and needs a plugin, and its format is not interchangeable with skill-creator's |
| A quick check with no other tools | Run each prompt in a fresh subagent, once with the skill and once without, and grade each run as below |
| Grading one run against its `expectations` | `agents/skill-grader.md` |

### Settings that change the answer

Seen on one skill on 2026-11-03 on macOS arm64 with Claude Code 2.1.317. Small samples.

- **`run_eval.py` tests the description, not the skill.** It writes a stub command holding only the description. Do not have the real skill installed while running it, or the two compete.
- **Run it with `--num-workers 1`, from a throwaway project that has its own `.claude` folder.** With 4 workers, 4 of 17 should-trigger runs fired. With 1 worker, 42 of 47 did. Its default is 10 workers. It also writes temporary commands to the nearest `.claude` folder, which can be `~/.claude`.
- **Only the first tool counts.** A run is a hit only if Claude's first tool call is `Skill` or `Read` on the test's own stub. If Claude looks around with `Bash` or `Glob` first and then loads the skill, that is scored as a miss.
- **Parallel workers compete.** Each worker writes its own stub with the same description, and a run that picks another worker's stub is scored as a miss. That probably explains the 4-worker result above, but it was not tested on its own.
- **Errors count as misses.** It discards stderr and scores errors and timeouts as not triggered, so a passing should-not-trigger result does not prove that the runs worked. Check that a known-good query fires.
- **Expect noise.** At 1 worker, one query fired 0 of 2 in one run and 3 of 3 in others.
- **Grant `claude plugin eval` the tools the skill needs, and keep the transcripts.** Its default grants exclude shell and write tools. In one case the with-skill runs scored below the baseline, and the cause could not be found once the traces were gone.
- **Its regex graders do not accept `(?i)`.** Use `flags: i`.
- **Point `tool_used: Skill` at your skill with `input_match`,** otherwise any skill counts.

See `docs/EVAL_FRAMEWORK.md` in the `claude-code-toolkit` repository for the full comparison.

### Grading a run

`agents/skill-grader.md` is a read-only subagent. With the `objones-tooling` plugin it is called `objones-tooling:skill-grader`, and the short name doesn't work. Without the plugin, copy it to `.claude/agents/` or `~/.claude/agents/` and call it `skill-grader`, or give a fresh subagent its text as instructions. Pass it the expectations, the path to the transcript and the folder of output files.

Pipe its reply into `save_grading.py`, which works out `passed` and the totals and writes the `grading.json` that skill-creator's benchmark and viewer read:

```bash
python3 <this-skill>/scripts/save_grading.py RUN/grading.json < reply.txt
```

- `unverified` means the transcript and files can't settle the expectation. It counts as not passed. Reword the expectation, or have the run do the check.
- Expectations are graded as worded, so a run can pass them all and still be wrong. Read `problems` before you trust a pass rate.
- It can't run anything. For an expectation such as "the checker reports no errors", have the run itself execute the check so that the transcript shows the result.

### Reading the transcripts

Look for helper code that several runs each wrote from scratch. If they keep rebuilding the same script, put it in the skill's `scripts/`.

### Recording the result

Fresh agents matter: an agent that wrote the skill already knows the answers. Grade from the output, and record the results in the CHANGELOG with the output of `machine_stamp.py`. If the evals were not run, the CHANGELOG says so.

The one-machine scope and the sample size belong in the record. Three runs of a case show direction, and do not prove an improvement.
