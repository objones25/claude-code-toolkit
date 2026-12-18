# Claude Code toolkit

Five Claude Code plugins made of skills, hooks and rules. README.md covers what is here, installing and the dev setup.

Whatever merges to `main` ships: plugins have no `version` on purpose, so each commit is an update for people who installed them. There is no CI, so run the checks below yourself.

## Checks

| After changing | Run from the repo root |
| --- | --- |
| Anything | `uv run --no-project --with pytest python -m pytest tests` |
| A manifest or `hooks.json` | `claude plugin validate plugins/<plugin>` (the missing-version warning is expected) |
| A hook, or pytest-expert's `diff_guard.py` | `uv run --no-project --with pytest python -m pytest plugins/objones-core/hooks/tests` |
| objones-research's hook, or paper-writing's `paper_lint.py` | `uv run --no-project --with pytest python -m pytest plugins/objones-research/hooks/tests` |
| A skill | its own tests (below), then `uv run --no-project --with pyyaml python plugins/objones-tooling/skills/skill-builder/scripts/check_skill.py <skill folder> --strict` |

`--strict` exits 1 on warnings, and many skills already have some. Compare with the result before your change.

Run a skill's tests from its own folder with the `test-command` in its `SKILL.md`. These have none, so use `uv run --isolated --no-project --with pytest <packages> python -m pytest <path>`:

| Skill | Packages | Path |
| --- | --- | --- |
| async-expert | `--with httpx` | `scripts` |
| bash-scripting-specialist | none | `scripts/tests` |
| hook-writer | none | `tests` |
| pytorch | `--with torch==2.16.0 --with torchvision==0.29.2 --with numpy` | `tests` (about 4 minutes) |
| scientific-computing | none, but it needs network access | `scripts/tests` |

Add `--isolated` after `uv run` to any `test-command` too. Without it, uv also uses a `.venv` it finds in a parent folder, and some pytest-expert and pytorch tests then fail.

pytorch's torch version is pinned because its tests check the references against the installed torch: `test_shipped_references_have_no_doc_findings` fails on any release whose defaults or names differ from what the references say. When a new torch comes out, update the skill for it (its "Extend this skill" step 5), then raise the pin.

## What changes together

- Skill added, renamed or moved: `EXPECTED` in `tests/test_packaging.py`, its README row, and both lists in `pyrightconfig.json` (no test checks that file).
- Hook: the script, `hooks/hooks.json`, `HOOKS` in `tests/test_packaging.py`, its README row, and `hooks/README.md` (its table and the by-hand settings). A new hook script or shared module also goes in the two `for f in` lists there, which no test checks. objones-research's hook is listed in `RESEARCH_HOOKS` instead and documented in its own `hooks/README.md`.
- paper-writing's linter rules: a rule ID added or removed changes the count in its `SKILL.md` and in README's paper-writing row. Tests compare both with the linter.
- Rule: its README row.
- Agent: the `agents` list in `plugin.json` and `test_agent_paths_in_manifests_exist`.
- Plugin description: the same text is in `plugin.json` and `marketplace.json`. No test compares them.
- README's counts of skills, hooks and rules are typed by hand.

Many skills have an "Extend this skill" section in `SKILL.md`. It says which table, test or count goes with each kind of change. If a skill has a `CHANGELOG.md`, add an entry at the top, and set `metadata.version` to match if it has one.

## Easy to get wrong

- An installed plugin can't read another plugin's files. That is why audit-skill has its own copy of pytest-expert's `scripts/mutate_check.py`. Change both. Only the note in its docstring differs, and no test compares them.
- Editing pytest-expert can break audit-skill's tests, because `pytest-expert-plants.json` quotes its exact text. Run both suites.
- From a plugin, an agent only answers to its full name (`objones-tooling:skill-grader`). Skills also work by short name.
- Hooks run on the user's `python3`, so use only the standard library. `bash_guard.py` is the only one that blocks when it crashes.
- Editing a rule here doesn't change `~/.claude/rules/`. Those are copies made by `/objones-core:install-rules`.
- Audits, old changelog entries and the reports in `docs/` are dated records. Leave their old paths, names and numbers alone, and add a dated entry instead.
- Files in `evals/files/` and test fixtures, and examples such as `bad_example.py`, can be wrong on purpose. Don't fix them or clear their lint findings.
- `archive/` gets no updates.
- Everything tracked is public. The folders in `.gitignore` stay out of git, and their contents stay out of tracked files, commit messages and PRs.
