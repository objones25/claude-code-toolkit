---
name: scriptify
description: "Turn tasks that repeat into tested scripts, run them through one command, and improve them after each run, so repeats cost fewer tokens. Use when the user asks for a task that has a registered script, says they do this every week or will do it again, asks for the same thing as last time, complains that a repeated task is slow or burns tokens, says scriptify this, or reports that a registered script stopped on drift, left steps over, or is no longer needed. Also use before redoing by hand any multi-step task listed at session start. Not for one-off tasks or work that is mostly judgment (do those directly), running something on a timer (use loop or schedule), standalone shell scripts (bash-scripting-specialist), reacting to Claude Code events (hook-writer), or packaging knowledge as a skill (skill-builder)."
metadata:
  version: 0.1.0
  test-command: "uv run --no-project --with pytest --with pyyaml python -m pytest tests"
---

# Scriptify

Run a script for the steps that are the same every time, and spend tokens only on what the script could not do. Then improve the script so the next run leaves less over.

When a call is close, correctness wins over saving tokens: a script that stops and says why is doing its job.

`registry.py` below means `python3 <skill-dir>/scripts/registry.py`, where `<skill-dir>` is this skill's folder. Scripts live in `~/.claude/scripts/`, one folder each.

## When a task is worth a script

All three must hold:

1. It has a registry entry, was done at least twice before, or the user says it will recur.
2. Roughly 70% or more of its steps are the same every time.
3. Code can check whether each step worked.

Do the task directly when it is one-off, mostly judgment, aimed at something that changes faster than a script can be maintained, or when the user asks for that. If unsure, do it directly and record a candidate.

## Workflow

1. **Look it up.** `registry.py find "<the task in a few words>"`. Skip this when the session-start list already names the script. Word matching is rough, so judge whether a result really is this task.
   *Done when:* you know which row of this table applies.

   | Status | Do |
   |---|---|
   | `active` | Step 2 |
   | `candidate` | It was done once before. Do the task, then step 5 |
   | `stale` | Do the task directly, then repair the script with step 5 if it is still worth one |
   | no match | Do the task directly. Then step 5 if it is worth a script, or `registry.py candidate <slug> --task "..."` if unsure |

2. **Run it.** Do not read `run.py` first; the result says what happened. Pass the input as a JSON object on stdin, which keeps personal data out of the process list:
   ```bash
   registry.py run <slug> --input - <<'JSON'
   {"name": "..."}
   JSON
   ```
   The session-start list and `find` show each script's input names after its slug or under `inputs`. Use exactly those. The runner refuses any other name, so nothing the user told you is dropped in silence.

   Relative paths in the input are read from the folder you run the command in. Use absolute paths, and never point output into the script's own folder. A script can run for up to 10 minutes by default, so start one that may be slow as a background command, or a tool timeout will stop it halfway.

   A script with side effects needs `--dry-run` first. Answer any residue the dry run lists, and check that every detail the user gave appears in the plan. If one is missing, stop and find out why. Then show the user the plan with the actual values, and ask before the real run. The input must be identical both times.
   *Done when:* you have an exit code from a real run, or the user declined the plan.

3. **Act on the exit code.**

   | Code | Meaning | Do |
   |---|---|---|
   | 0 | complete or planned | Report the result |
   | 1 | error | Read `error`, fix the script or input, retry once. If it fails again, do the task directly |
   | 2 | bad input, nothing was done | Fix the input. An error from `registry.py` itself also exits 2, with the reason on stderr |
   | 3 | drift, nothing was done | Tell the user what changed. Fix the script (step 4) or do the task directly. Never guess past it |
   | 4 | partial | Finish only the items in `residue`, from their `context` |
   | 5 | refused, not started | Follow the reason on stderr |

   To finish residue, prefer to answer: run again with `"answers": {"<residue id>": "<value>"}` added to the input. Do an item directly only when a value cannot express it. Ask the user for any answer you would have to invent.
   Read `notes` every time. After an error in a script with side effects, some actions may already have happened. Do another dry run to see what is left, and check the target yourself if the plan looks like it would repeat something.
   *Done when:* every residue item is finished, or reported as unfinished.

4. **Decide whether to patch.** Patch when the result lists `patch_candidates`, when the fix covers a general case such as a field type or page pattern, or when drift came from a change that will last. Otherwise leave it as residue. `rejected_input` in that list means the script keeps refusing what people naturally send, such as `true` where it wants `"yes"`. Note the value you sent, finish the task, then make the script accept both. Correcting your input and moving on leaves the same failure for every later session. To patch, change `config.yaml` before `run.py`, add a test or fixture that reproduces the case, read your own diff, then:
   ```bash
   registry.py save <slug> -m "fix: accept dotted phone numbers"
   ```
   *Done when:* the patch is saved, or you decided against one.

5. **Write or rebuild a script,** after the task itself is done.
   ```bash
   registry.py new <slug>
   registry.py register <slug> --task "..." --trigger "..." \
     --input-name name --input-name email --side-effect "submits form"
   ```
   Between the two, replace the sample task in `run.py`, `config.yaml` and its test file, following `references/script-contract.md`. Use `--no-side-effects` only after checking that the code changes nothing outside its own output. To rebuild a stale script, skip `new`.
   Declare every key the script reads with `--input-name`, optional ones too, or use `--no-inputs`. Have the script list optional details in its plan, so a missing one is visible.
   *Done when:* `register` succeeds, and you have told the user the script exists and which side effects it declares.

6. **Retire** with `registry.py retire <slug>` when the user says the task no longer recurs.

## Rules

- **Ask before anything irreversible.** Show the dry-run plan and get a yes before a run that submits, sends, deletes or pays. The runner checks that a dry run happened; it cannot check that the user agreed.
- **Never branch on one person, company or file.** `if company == "Acme"` helps one run and rots. Handle the general pattern, put real per-entity values in `config.yaml`, or leave the case as residue.
- **The user signs in, not you.** Scripts read credentials from the environment or the keychain, and never print or store them.
- **Fixtures use made-up data.** Tests are committed. Trim saved pages and replace real names, addresses and IDs before saving them.
- **Start scripts only through `registry.py run`.** Running `run.py` yourself skips the dry-run check, the lock and the log.
- **Tell the user when a patch adds a side effect,** and register the script again so the declaration stays true.
- **The scripts repository is local.** Commits go to its own `main` by design. Never add a remote or push it unless the user asks.

## Reference files

| Read | When |
|---|---|
| `references/script-contract.md` | Writing or patching a script |
| `references/browser-tasks.md` | The task uses a website |
| `references/registry-format.md` | Reading the registry or logs, or asking why a script went stale |
| `references/sources.md` | Checking where a claim in this skill came from |
| `examples/README.md` | Seeing a complete browser script |
| `INSTALL.md` | Installing the skill and its session-start hook |

## Extend this skill

1. A new output field or exit code: add a failing test in `tests/test_contract.py`, change `scripts/contract.py`, then `references/script-contract.md`. A structure test compares the two.
2. A new command or flag: test it in `tests/test_registry.py`, and document it here. A structure test fails on commands that are missing from the docs.
3. A changed limit: change the constant, then the number in the reference that states it. A structure test checks both.
4. After any change: run `metadata.test-command`, and add a CHANGELOG line.

## Reporting

Lead with the result of the task. Then say in a line or two what the script did, what you finished by hand, and any change to the script. Mention token savings only if you measured them.
