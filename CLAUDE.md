# claude-code-toolkit

The `objones` Claude Code plugin and its two optional companions: personal skills, hooks and rules, added one at a time from real work. Remote `main` is the single source of truth; every change lands through a pull request (`main` is protected and `bash_guard` blocks commits and pushes to it). One pull request per skill, except that a `/skillify` run over several sessions opens one for all its lessons.

```
.claude-plugin/          plugin.json and marketplace.json (marketplace objones25, plugins objones, objones-ml, objones-extras)
skills/<name>/           SKILL.md, plus scripts/, references/, assets/ as needed
ml/                      plugin objones-ml: its own .claude-plugin/plugin.json and skills/, installed per ML project
extras/                  plugin objones-extras: the same layout, for occasional skills, off by default
agents/                  subagent types, started as objones:<name>
hooks/                   hook scripts, hooks.json, tests/
rules/                   always-on or path-scoped standards, installed by scripts/install_rules.py
```

## Where knowledge goes

Ask which layer a fix belongs in before writing it.

| Layer | Put it here when | Loads |
| --- | --- | --- |
| CLAUDE.md | a newcomer needs it on day one, whatever the task: mostly gotchas, never what the files already show | every session |
| Rule | a short policy on one topic | every session, or only on files matching its `paths:` |
| Skill | know-how for one kind of task that Claude gets wrong without it | when the task starts |
| Agent | a kind of delegated work needs its own tool list | when a session starts that agent |
| Hook | it must hold every time, or it is a chore Claude should not have to remember | on its event, every time |

A new skill goes in `skills/` only if it serves work in any project; one for ML or paid-model work goes in `ml/skills/`, and an occasional or single-subject one in `extras/skills/`, because every skill in `skills/` is listed in every session. Change a policy in one place and delete it everywhere else. There is no `commands/` folder: anything run by hand is a skill with `disable-model-invocation: true`. Before adding or changing a skill, hook or rule, check it against [skills/skillify/checklist.md](skills/skillify/checklist.md); `/skillify` and `/refine-skill` do this for you.

## Gotchas

- Rules are symlinked from `~/claude-code-toolkit`, so that clone stays on `main`. Work in a worktree; a branch checked out in the clone loads unmerged rules in every session.
- Leave `version` out of `plugin.json`: without it, plugin updates track the commit, and no bump is needed.

## Branches

- Open every pull request against `main`, and never push to a branch whose pull request has merged: start a new one from `origin/main`. Commits have been stranded both ways.
- GitHub deletes a branch when its pull request merges. Then clean up from the main clone: `git pull --ff-only --prune` (`-d` compares with local `main`), `git worktree remove <folder>`, `git branch -d <branch>`. If `-d` refuses, the branch has commits that `main` lacks, so show them to the user instead of using `-D`.
- Leave `archive` alone. It keeps the repo as it was before the rebuild, and a GitHub ruleset blocks deleting or force-pushing it.

## Checks

| After changing | Run from the repo root |
| --- | --- |
| A hook or `scripts/` | `uv run --isolated --no-project --with pytest python -m pytest hooks/tests scripts/tests` |
| The plugin manifests or a skill | `claude plugin validate .`, and `claude plugin validate ml` or `extras` for a skill there |
| A skill's scripts | its own tests, from its folder |

Each pull request also runs `ci.yml` and the merge gate in `factory-pr.yml`, which reviews it against [REVIEW.md](REVIEW.md). CI doesn't run the browser suites or `skills/security-audit`, so run those by hand. `.github/factory/` and the two `factory-*.yml` workflows are copies of `skills/setup-software-factory/assets/`: change both together.
