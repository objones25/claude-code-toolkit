# claude-code-toolkit

The `objones` Claude Code plugin: skills, hooks and rules for Python work (ML, PyTorch, agents, testing). It is being rebuilt from the `archive` branch, which holds the old five-plugin version. Nothing from `archive` comes back until it meets the standards below.

```
.claude-plugin/          plugin.json and marketplace.json (marketplace objones25, plugin objones)
skills/<name>/           SKILL.md, plus scripts/, references/, assets/, evals/ as needed
hooks/                   hook scripts, hooks.json, tests/
rules/                   always-on or path-scoped standards
scripts/                 install_rules.py and its tests
```

Work on a branch and land it through a pull request; `main` is protected on GitHub and `bash_guard` blocks commits and pushes to it. One pull request per skill.

## Where knowledge goes

Ask which layer a fix belongs in before writing it.

| Layer | Put it here when | Loads |
| --- | --- | --- |
| CLAUDE.md | a newcomer needs it on day one, whatever the task | every session |
| Rule | a short policy on one topic | every session, or only on files matching its `paths:` |
| Skill | know-how for one kind of task that Claude gets wrong without it | when the task starts |
| Hook | it must hold every time, or it is a chore Claude should not have to remember | on its event, every time |

Change a policy in one place and delete it everywhere else. Two layers that disagree make Claude inconsistent. There is no `commands/` folder: anything run by hand is a skill with `disable-model-invocation: true`.

## Skill standards

A skill is approved only when it meets all of these.

### It earns its place

1. **It beats no skill.** On the eval tasks (see Evals below), the skill scores higher than no skill, and higher than the version it replaces at no greater cost. The skill holds only what fixes the failures the no-skill runs show, plus facts Claude cannot know. If no skill does as well, there is no skill.
2. **Tested on Opus and Sonnet.** The baseline is Opus without the skill. The skill counts as a gain if Opus with it beats that baseline, or if Sonnet with it matches the baseline at lower cost. Re-run when a new model ships and delete what it no longer needs.
3. **No hobbling.** Cut anything a strong model already knows or would do anyway. No explanations of general concepts, no step-by-step scripts for work with many valid approaches, no "take your time", "be thorough", "CRITICAL" or repeated key points.
4. **Teach it to fish.** A skill sets standards, warns against the mistakes Claude makes, and carries a few examples or scripts. Where Claude needs reference material, point to the docs, source or paper instead of restating it. A fact that changes with releases names the version it was checked on.
5. **Freedom matches risk.** Open-ended work gets a goal and constraints. Fragile or costly steps get an exact command or a tested script. A copy-this checklist with go-back lines is for fragile multi-step work only.

### It is written to be found and followed

6. **Frontmatter.** `name` is kebab-case, matches the folder, and contains neither "claude" nor "anthropic". `description` is third person, says what the skill does and when to use it with the words a user would say, names what it is not for when it overlaps another skill, stays under 1024 characters and has no `<` or `>`.
7. **Most important first.** After compaction only the start of a skill may survive, so the instructions that matter most open SKILL.md.
8. **Plain instructions.** State each rule with its reason. Never ask Claude to write out its reasoning; asking for a short explanation of the answer is fine.
9. **Output shape.** A template says whether it is strict or a default. Output that depends on style has an input and output example. A task that branches says which path to take when.

### It is small and self-contained

10. **Size.** SKILL.md body at most 500 lines, and far less is better. Detail that only some tasks need goes in its own file.
11. **Layout.** Scripts go in `scripts/`, reference files in `references/`, templates and other static files in `assets/`. Every file is linked straight from SKILL.md, and any file over 100 lines opens with a contents list.
12. **No README** inside a skill folder, no `metadata.version` and no CHANGELOG (git keeps the history). Forward slashes in every path. No paths that exist only on one machine.
13. **Dependencies.** Scripts use the standard library, or SKILL.md lists each package with its install line (`uv pip install ...`).

### It is checked

14. **Scripts over prose for fragile steps.** A step that must come out the same every time is a script with tests, and its errors name the problem and what would fix it.
15. **Feedback loops.** Quality-critical output is checked, fixed and checked again until it passes. The check can be a script or a short list to compare against.
16. **Evals.** `evals/` holds the skill's eval tasks and the latest `summary.md`, built and run as the Evals section says.
17. **Must-hold rules become hooks.** A rule that can never be broken goes in the plugin's `hooks/hooks.json`, not in the skill's wording or its frontmatter.

## Evals

An eval measures what the skill's output does, never whether Claude followed the skill's wording.

- **Never write the tasks yourself.** Every task comes from an outside source: a published benchmark dataset, or a real bug and its fix from a public repository's history. A task Claude invents is one Claude already knows how to solve, so it measures nothing. Record each task's source (dataset and item id, or repository and commit) in its `task.json`.
- **Hard tasks.** Keep the items no-skill Opus actually fails. A task is given with an open-ended prompt a user would write; a prompt that names the standard being tested hides the skill's effect.
- **Scored by running code.** Each task has a hidden `check.py` that scores the result: hidden mutants or real bugs the agent's tests must catch, a known fix that must pass, a stress run that must hold, a runtime budget. An LLM grades only what code cannot, and then against a hidden answer list.
- **Hidden means hidden.** Mutants, fixed code and reference solutions live in the task's `hidden/` and are never copied into a run.
- **Every task is checked before it is run.** `scripts/check_eval.py` proves the hidden reference solution scores full marks and that doing nothing fails.
- **Calibrated on no skill.** A task stays only if Opus without the skill falls clearly short on it, for example failing at least one of two runs. A no-skill score of 90% leaves no room to show a skill helps: drop tasks it aces or nearly aces and draw harder ones from the source.
- **Arms and repeats.** Run Opus and Sonnet each with and without the candidate skill (`--model`, one output folder per model), at least two runs each, and record cost, turns and time beside each score.
- **Triggering is separate.** Check that the description loads the skill on prompts it should and not on a nearby one, apart from the scored tasks.

Task layout and commands are in the docstring of `scripts/run_evals.py`.

## Hook standards

- **Block or automate, never ask.** A hook denies with a reason Claude can act on, or does the work itself. No `ask` decisions and no approval prompts.
- **Feedback reaches Claude.** PostToolUse findings go in `additionalContext`; blocks use `permissionDecision: "deny"` or exit 2 with the reason on stderr. Output only a human sees does not count.
- **Fail open.** A hook that crashes lets the action through; it never stops Claude because of its own bug.
- **Fast and quiet.** Scope with `matcher` and `if` so a hook runs only on calls it cares about. Silent when there is nothing to say.
- **Standard library Python**, so hooks run on any `python3`. Each hook has tests in `hooks/tests/`.
- **Stop hooks check `stop_hook_active`** so they cannot loop.

## Rule standards

- A rule line earns its place the same way a skill does: it fixes something Claude gets wrong without it.
- One topic per file, short enough to load in every session. A rule that only matters for some files gets `paths:` frontmatter.
- No rule repeats a skill, a hook or this file, and no rule tells Claude to stop and ask.
- A plugin cannot ship rules. `python3 scripts/install_rules.py` copies them into `~/.claude/rules/objones/`; `--link` symlinks that folder to a clone instead. Link a clone that stays on `main`, never a worktree, or unmerged rules load in every session.

## Checks

| After changing | Run from the repo root |
| --- | --- |
| A hook or `scripts/` | `uv run --isolated --no-project --with pytest python -m pytest hooks/tests scripts/tests` |
| The plugin manifests | `claude plugin validate .` |
| A skill's scripts | its own tests, from its folder |
| A skill's eval task | `uv run --isolated --no-project --with pytest python scripts/check_eval.py skills/<name>/evals/<task>` |
