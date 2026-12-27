---
name: skillify
description: Turns the work done in this session into a new skill, rule or hook. Generic lessons go to the objones plugin through a pull request; lessons tied to the current repository go to its .claude/skills folder. Use when the user types /skillify.
disable-model-invocation: true
argument-hint: "[skill-name]"
---

# Skillify

Save what this session learned so the next session does the job right without being guided.

## 1. Find the lesson

Look back over the session for what Claude could not have known or got wrong at first: the user's corrections, the format they wanted, facts about their work, the steps that worked, the checks that caught mistakes. Leave out what any session would do anyway. If nothing is left, say so and stop.

## 2. Pick where it goes

- **A skill** for know-how about one kind of task. **A rule** for a short standing policy. **A hook** for something that must hold every time. CLAUDE.md in the toolkit has the full table.
- **Plugin or project.** A lesson tied to this repository (its deploy steps, its layout) goes in this project's `.claude/skills/<name>/SKILL.md`: write it there, check it against the checklist in step 4, tell the user, and stop. Anything useful in other projects goes to the plugin. Say which you picked and why.

## 3. Open a worktree of the toolkit

The toolkit is the GitHub repo `objones25/claude-code-toolkit`, cloned at `~/claude-code-toolkit`. Rules are linked to that clone, so never switch its branch: work in a worktree.

```bash
[ -d ~/claude-code-toolkit ] || gh repo clone objones25/claude-code-toolkit ~/claude-code-toolkit
git -C ~/claude-code-toolkit fetch origin
git -C ~/claude-code-toolkit worktree add ~/claude-code-toolkit-<name> -b skill/<name> origin/main
```

Look through `skills/`, `rules/` and `hooks/` there first. If something already covers this job, use `/refine-skill` on it instead.

## 4. Write it

Write `skills/<name>/SKILL.md` (or the rule or hook) in the worktree. Check every line against `skills/skillify/checklist.md` in the worktree, fix what fails, and check again until it passes.

## 5. Check and open the pull request

From the worktree:

- `claude plugin validate .`
- After a hook change: `uv run --isolated --no-project --with pytest python -m pytest hooks/tests scripts/tests`

Then commit, `git push -u origin skill/<name>`, and `gh pr create` with a body that says what the skill does and which session lesson it captures. Remove the worktree with `git -C ~/claude-code-toolkit worktree remove ~/claude-code-toolkit-<name>`; the branch stays on GitHub until the pull request merges.

Give the user the pull request link. Once it is merged, sessions get the skill when the plugin updates: automatically within a session or two if auto-update is on (see the toolkit README), or right away after "Update marketplace" under `/plugin` > Marketplaces and then `/reload-plugins`.
