# Standards for skills, hooks and rules

## Skills

A skill is approved only when it meets all of these.

### It earns its place

1. **It beats no skill.** On the eval tasks (see [evals.md](evals.md)), the skill scores higher than no skill, and higher than the version it replaces at no greater cost. The skill holds only what fixes the failures the no-skill runs show, plus facts Claude cannot know. If no skill does as well, there is no skill.
2. **Tested on Opus and Sonnet.** The baseline is Opus without the skill. The skill counts as a gain if Opus with it beats that baseline, or if Sonnet with it matches the baseline at lower cost. Re-run when a new model ships and delete what it no longer needs.
3. **No hobbling.** Cut anything a strong model already knows or would do anyway. No explanations of general concepts, no step-by-step scripts for work with many valid approaches, no "take your time", "be thorough", "CRITICAL" or repeated key points.
4. **Teach it to fish.** A skill sets standards, warns against the mistakes Claude makes, and carries scripts and references. Shape behaviour through interfaces: a script's parameters, a template's fields, a list of allowed values. Copy-me examples narrow what Claude tries, so add one only where evals show it helps. A reference can be code (a test suite, a rubric, an HTML mockup) or a pointer to the docs, source or paper, never a restatement of them. A fact that changes with releases names the version it was checked on.
5. **Freedom matches risk.** Constrain only where a mistake is costly. Open-ended work gets a goal and constraints, and Claude's judgement does the rest. Fragile or costly steps get an exact command or a tested script. A copy-this checklist with go-back lines is for fragile multi-step work only.

### It is written to be found and followed

6. **Frontmatter.** `name` is kebab-case, matches the folder, and contains neither "claude" nor "anthropic". `description` is third person, says what the skill does and when to use it with the words a user would say, names what it is not for when it overlaps another skill, stays under 1024 characters and has no `<` or `>`.
7. **Most important first.** After compaction only the start of a skill may survive, so the instructions that matter most open SKILL.md.
8. **Plain instructions.** State each rule with its reason. Never ask Claude to write out its reasoning; asking for a short explanation of the answer is fine.
9. **Output shape.** A template says whether it is strict or a default. A task that branches says which path to take when.

### It is small and self-contained

10. **Size.** SKILL.md body at most 500 lines, and far less is better. Detail that only some tasks need goes in its own file.
11. **Layout.** Scripts go in `scripts/`, reference files in `references/`, templates and other static files in `assets/`. Every file is linked straight from SKILL.md, and any file over 100 lines opens with a contents list.
12. **No README** inside a skill folder, no `metadata.version` and no CHANGELOG (git keeps the history). Forward slashes in every path. No paths that exist only on one machine.
13. **Dependencies.** Scripts use the standard library, or SKILL.md lists each package with its install line (`uv pip install ...`).

### It is checked

14. **Scripts over prose for fragile steps.** A step that must come out the same every time is a script with tests, and its errors name the problem and what would fix it.
15. **Feedback loops.** Quality-critical output is checked, fixed and checked again until it passes. The check can be a script or a short list to compare against.
16. **Evals.** `evals/` holds the skill's eval tasks and the latest `summary.md`, built and run as [evals.md](evals.md) says.
17. **Must-hold rules become hooks.** A rule that can never be broken goes in the plugin's `hooks/hooks.json`, not in the skill's wording or its frontmatter.

## Hooks

- **Block or automate, never ask.** A hook denies with a reason Claude can act on, or does the work itself. No `ask` decisions and no approval prompts.
- **Feedback reaches Claude.** PostToolUse findings go in `additionalContext`; blocks use `permissionDecision: "deny"` or exit 2 with the reason on stderr. Output only a human sees does not count.
- **Fail open.** A hook that crashes lets the action through; it never stops Claude because of its own bug.
- **Fast and quiet.** Scope with `matcher` and `if` so a hook runs only on calls it cares about. Silent when there is nothing to say.
- **Standard library Python**, so hooks run on any `python3`. Each hook has tests in `hooks/tests/`.
- **Stop hooks check `stop_hook_active`** so they cannot loop.

## Rules

- A rule line earns its place the same way a skill does: it fixes something Claude gets wrong without it.
- One topic per file, short enough to load in every session. A rule that only matters for some files gets `paths:` frontmatter.
- No rule repeats a skill, a hook or CLAUDE.md, and no rule tells Claude to stop and ask.
- A plugin cannot ship rules. `python3 scripts/install_rules.py` copies them into `~/.claude/rules/objones/`; `--link` symlinks that folder to a clone instead. Link a clone that stays on `main`, never a worktree, or unmerged rules load in every session.
