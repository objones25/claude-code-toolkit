# claude-code-toolkit

The `objones` Claude Code plugin: skills, hooks and rules for Python work (ML, PyTorch, agents, testing). It is being rebuilt from the `archive` branch, which holds the old five-plugin version. Nothing from `archive` comes back until it meets [docs/standards.md](docs/standards.md).

```
.claude-plugin/          plugin.json and marketplace.json (marketplace objones25, plugin objones)
skills/<name>/           SKILL.md, plus scripts/, references/, assets/, evals/ as needed
hooks/                   hook scripts, hooks.json, tests/
rules/                   always-on or path-scoped standards
scripts/                 install_rules.py, the eval harness (run_evals.py, check_eval.py) and their tests
docs/                    standards.md (skills, hooks, rules) and evals.md
```

Work on a branch and land it through a pull request; `main` is protected on GitHub and `bash_guard` blocks commits and pushes to it. One pull request per skill.

## Where knowledge goes

Ask which layer a fix belongs in before writing it.

| Layer | Put it here when | Loads |
| --- | --- | --- |
| CLAUDE.md | a newcomer needs it on day one, whatever the task: mostly gotchas, never what the files already show | every session |
| Rule | a short policy on one topic | every session, or only on files matching its `paths:` |
| Skill | know-how for one kind of task that Claude gets wrong without it | when the task starts |
| Hook | it must hold every time, or it is a chore Claude should not have to remember | on its event, every time |

Change a policy in one place and delete it everywhere else. Two layers that disagree make Claude inconsistent. There is no `commands/` folder: anything run by hand is a skill with `disable-model-invocation: true`.

## Before you change something

- A skill, hook or rule: read [docs/standards.md](docs/standards.md) first. Every skill must beat no skill on real tasks.
- An eval task or the harness: read [docs/evals.md](docs/evals.md) first. Never write eval tasks yourself; they come from benchmarks or real bugs.

## Gotchas

- `install_rules.py --link` must point at a clone that stays on `main`. A worktree link loads unmerged rules in every session.
- The eval arm `none` still loads user-level skills and plugins; only the toolkit skill under test is absent.
- BaxBench tasks need Docker and run with `--jobs 1`: every agent tests its server on port 5000.
- Real-repository tasks cache repos and venvs in `~/.cache/objones-evals/`; delete a task's folder there to rebuild it.

## Checks

| After changing | Run from the repo root |
| --- | --- |
| A hook or `scripts/` | `uv run --isolated --no-project --with pytest python -m pytest hooks/tests scripts/tests` |
| The plugin manifests | `claude plugin validate .` |
| A skill's scripts | its own tests, from its folder |
| A skill's eval task | `uv run --isolated --no-project --with pytest python scripts/check_eval.py skills/<name>/evals/<task>` |
