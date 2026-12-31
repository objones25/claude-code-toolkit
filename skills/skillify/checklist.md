# Checklist for skills, hooks and rules

Check every new or changed file against its section. Fix what fails and check again.

## Skills

1. **Only what Claude can't work out alone.** Keep the user's corrections, formats, internal facts and the steps that worked. Cut general knowledge, "be thorough", "CRITICAL" and repeated points.
2. **Most important first.** After compaction only the start of a skill may survive.
3. **Freedom matches risk.** Open-ended work gets a goal and constraints. Fragile or costly steps get an exact command or a script with tests whose errors name the problem.
4. **Interfaces over examples.** Shape behaviour with a script's parameters, a template's fields or a list of allowed values. Add an example only where the output's style depends on it. A reference can be code, a rubric or a mockup, or a pointer to the docs or source, never a restatement of them.
5. **Frontmatter.** `name` is kebab-case, matches the folder, and has neither "claude" nor "anthropic". `description` is third person, says what the skill does and when to use it in the words a user would say, stays under 1024 characters and has no `<` or `>`. A skill run only by hand gets `disable-model-invocation: true`.
6. **Plain instructions.** Each rule with its reason. Never ask Claude to write out its reasoning; a short explanation of the answer is fine.
7. **Output shape.** A template says whether it is strict or a default. A task that branches says which path to take when.
8. **Small.** SKILL.md under 500 lines, far less is better. Detail only some tasks need goes in its own file, linked straight from SKILL.md (one level deep). A file over 100 lines opens with a contents list, unless a script reads the file: then check what it expects at the top.
9. **Layout.** `scripts/`, `references/`, `assets/` as needed. No README, CHANGELOG or version inside the skill folder. Forward slashes, and no paths that exist on one machine only.
10. **Dependencies.** Scripts use the standard library, or SKILL.md lists each package with its install line.
11. **Must-hold rules are hooks.** A rule that can never be broken goes in `hooks/`, not in the skill's wording.
12. **One home.** Nothing repeats another skill, a rule, a hook or CLAUDE.md. If an existing skill covers the job, refine it instead.

## Hooks

- Block or automate, never ask. A block gives a reason Claude can act on (`permissionDecision: "deny"`, or exit 2 with the reason on stderr).
- Fail open: a hook that crashes lets the action through.
- Fast and quiet: scope with `matcher` and `if`, and say nothing when there is nothing to say.
- Standard-library Python, with tests in `hooks/tests/`. Stop hooks check `stop_hook_active`.

## Rules

- One topic per file, short enough to load in every session. A rule for some files only gets `paths:` frontmatter.
- A rule line fixes something Claude gets wrong without it, and repeats no skill, hook or CLAUDE.md.
- Adding a line means looking for one to remove. Reread the whole file, and in the same change merge what overlaps and delete what the new line replaces. Nothing else retires a rule: `rules/` and `CLAUDE.md` doubled in five days of pull requests that almost only added. Put the size before and after (`cat rules/*.md CLAUDE.md | wc -c`) in the pull request, and if nothing could go, say so there.
