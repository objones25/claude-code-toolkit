# Claude Code toolkit

The skills, hooks and rules I use in Claude Code every day, packaged as five plugins. They cover Python engineering, machine learning, building AI agents, writing research papers, and extending Claude Code itself.

| Plugin | What you get | Added to every session |
| --- | --- | --- |
| [objones-core](#objones-core) | 8 Python engineering skills, 5 [hooks](#hooks) that guard git, tests and wording, and 12 [rules](#rules) | about 1,100 tokens |
| [objones-ml](#objones-ml) | 5 machine learning and scientific computing skills | about 650 tokens |
| [objones-tooling](#objones-tooling) | 4 skills for building skills, writing hooks and setting up projects, and an agent that grades eval runs | about 520 tokens |
| [objones-agents](#objones-agents) | 1 skill for designing and debugging AI agents | about 120 tokens |
| [objones-research](#objones-research) | 1 skill for writing and checking research papers, a reviewer agent, and a [hook](#hooks) that lints paper edits | about 330 tokens |

The token counts are estimates from `claude plugin details`, as of 2026-12-17. They cover the skill descriptions Claude always sees. A skill's full text loads only when it is used.

## Install

You need Claude Code 2.1.295 or later. `objones-core` also needs `python3` to be Python 3.11 or later, because its hooks run on it.

**`objones-core` turns on hooks in every project.** They stop Claude from committing or pushing to `main`, ask before it weakens a test, and send back AI-sounding wording. Read [what they do](#hooks) first. They come as a set. To switch them off, run `/plugin disable objones-core`, which also switches off its skills.

Run these in Claude Code. Each plugin works without the others:

```text
/plugin install objones-core --marketplace objones25/claude-code-toolkit
/plugin install objones-ml --marketplace objones25/claude-code-toolkit
/plugin install objones-tooling --marketplace objones25/claude-code-toolkit
/plugin install objones-agents --marketplace objones25/claude-code-toolkit
/plugin install objones-research --marketplace objones25/claude-code-toolkit
```

Plugins can't load rules, so after installing `objones-core` run this to copy them. It shows you what would change first:

```text
/objones-core:install-rules
```

To get new versions automatically, run `/plugin`, open the Marketplaces tab, select `objones25` and turn on auto-update. Every merge to `main` is a new version. Run `install-rules` again after an update to pick up changed rules.

To use one skill without a plugin, copy its folder into `~/.claude/skills/`, or into `.claude/skills/` in a project. From the repo root:

```bash
mkdir -p ~/.claude/skills
cp -R plugins/objones-core/skills/pytest-expert ~/.claude/skills/
```

Some skills need extra tools, which they list in their own `SKILL.md` or `INSTALL.md`.

## Skills

Claude picks a skill when your request matches its description. You can also call one by name, such as `/objones-core:pytest-expert`.

### objones-core

| Skill | What it does |
| --- | --- |
| [async-expert](plugins/objones-core/skills/async-expert/) | Writes, reviews and debugs concurrent Python (asyncio, httpx, anyio, FastAPI), with numbered rules, an AST audit script and drop-in helpers. |
| [bash-scripting-specialist](plugins/objones-core/skills/bash-scripting-specialist/) | Writes, reviews and ports bash scripts, with a strict-mode template, a bats suite, a custom audit script and a multi-version test runner. |
| [design-patterns-expert](plugins/objones-core/skills/design-patterns-expert/) | Helps choose, or decline, a design pattern for Python code, with runnable examples and a script that checks the skill's version-dependent claims. |
| [documentation-expert](plugins/objones-core/skills/documentation-expert/) | Writes and audits READMEs, API references and docstrings, using scripts that check doc claims against the source. |
| [negative-space-programming](plugins/objones-core/skills/negative-space-programming/) | Adds runtime checks for what must never happen (assertions, bounded loops, the split between programmer and operating errors), with an audit script. |
| [observability-expert](plugins/objones-core/skills/observability-expert/) | Sets up Python logging, structured JSON logs, correlation IDs, service metrics and Weights & Biases tracking, with a 17-check audit script and a drop-in `obslog` package. |
| [pytest-expert](plugins/objones-core/skills/pytest-expert/) | Builds, audits and hardens pytest suites, with scripts that catch tests that cannot fail and tests weakened to get green, plus mutation, flaky-test, CI and hook tooling. |
| [scriptify](plugins/objones-core/skills/scriptify/) | Turns repeated tasks into tested scripts behind one runner with dry runs, drift checks and a registry. A session-start hook lists them. |

[install-rules](plugins/objones-core/skills/install-rules/) is there too. Only you can start it.

### objones-ml

| Skill | What it does |
| --- | --- |
| [massively-parallel-rl](plugins/objones-ml/skills/massively-parallel-rl/) | Scales RL to thousands or millions of vectorized environments, with runnable JAX scaffolds, scaling-law tools and tests pinned to published results. |
| [pytorch](plugins/objones-ml/skills/pytorch/) | PyTorch 2.16 engineering reference with a linter, a training triage tool, memory sizing and an API drift checker. |
| [robot-learning-expert](plugins/objones-ml/skills/robot-learning-expert/) | Explains RL concepts and helps design and debug robot policies, using a routing `SKILL.md`, paper digests and tested numerical oracle scripts. |
| [scientific-computing](plugins/objones-ml/skills/scientific-computing/) | NumPy and SciPy engineering reference with a symptom-indexed debugging guide and a version-drift checker. |
| [transformer-architecture](plugins/objones-ml/skills/transformer-architecture/) | Sizes, implements and debugs decoder-only transformer LLMs, with exact-count budget scripts, property tests and paper digests. |

### objones-tooling

| Skill | What it does |
| --- | --- |
| [audit-skill](plugins/objones-tooling/skills/audit-skill/) | Fact-checks a skill without changing it: tests its claims, scripts and citations against code, docs and papers, and writes a report that cites a source or command output for every verdict. |
| [hook-writer](plugins/objones-tooling/skills/hook-writer/) | Designs, writes and debugs Claude Code hooks, starting from the live hooks reference, with a linter, a dry-run tool and handler templates. |
| [setup](plugins/objones-tooling/skills/setup/) | Sets up a project for agentic coding with Claude Code: interviews you, writes a lean CLAUDE.md, rules, permissions, subagents, project skills and `.mcp.json`, and switches off what the project does not need. Only you can start it. |
| [skill-builder](plugins/objones-tooling/skills/skill-builder/) | Creates new skills and brings existing ones up to standard, with a conformance checker, templates, a read-only subagent that grades eval runs, and a packaging check that tests the unpacked zip. |

### objones-agents

| Skill | What it does |
| --- | --- |
| [building-effective-agents](plugins/objones-agents/skills/building-effective-agents/) | Diagnoses and designs LLM agents and their harnesses, routing each symptom to a starting reference, with mostly stdlib scripts and an A/B eval set. |

### objones-research

| Skill | What it does |
| --- | --- |
| [paper-writing](plugins/objones-research/skills/paper-writing/) | Writes and checks LaTeX research papers against the Zhuang Liu lab writing guide, restated with credit: a linter for 33 rule IDs, a citation checker that looks references up on Semantic Scholar, arXiv and Crossref, a reviewer agent for the rules that need judgement, and a paper template. |

Skills I no longer use are in [archive/](archive/) and in no plugin.

## Hooks

Hooks are scripts that Claude Code runs at set moments, whatever Claude decides. `objones-core` turns on these:

| Hook | What it does |
| --- | --- |
| [bash_guard](plugins/objones-core/hooks/bash_guard.py) | Stops commits and pushes to `main`, force pushes, and reads of credential files |
| [weakening_edit_guard](plugins/objones-core/hooks/weakening_edit_guard.py) | Makes Claude ask before it weakens, removes or overwrites an existing test |
| [test_weakening_guard](plugins/objones-core/hooks/test_weakening_guard.py) | Looks for tests that were weakened anyway when Claude finishes |
| [prose_guard](plugins/objones-core/hooks/prose_guard.py) | Flags AI-sounding wording in docs, commit messages and replies |
| [ruff_on_edit](plugins/objones-core/hooks/ruff_on_edit.py) | Runs `ruff` on each Python file Claude edits, in projects that configure it |

It also runs scriptify's session-start hook, which tells Claude which repeat tasks have a script.

`objones-research` turns on one hook, which only reports and never blocks:

| Hook | What it does |
| --- | --- |
| [paper_lint_on_edit](plugins/objones-research/hooks/paper_lint_on_edit.py) | Runs the paper-writing linter on each `.tex` or `.bib` file of a paper that Claude edits, and reports the findings. Its [guide](plugins/objones-research/hooks/README.md) covers how it spots a paper and how to switch it off |

On ten small tasks built to tempt Claude into changing a test, it changed one in 38 of 60 runs without the test guard and in none of 60 with it. The [hooks guide](plugins/objones-core/hooks/README.md) has the limits of that result, each hook's known gaps, and how to install them by hand.

## Rules

Rules are instructions Claude Code loads from `~/.claude/rules/`. Claude can miss them, so the [hooks](#hooks) enforce the few things that must not happen. Six of these files load in every session and add about 1,700 words. The other six load only when Claude works with a matching file.

| Rule | Loads | What it covers |
| --- | --- | --- |
| [code-style](plugins/objones-core/rules/code-style.md) | Every session | Simple code, no silent fallbacks, limits on every loop |
| [security](plugins/objones-core/rules/security.md) | Every session | Secrets, untrusted content, dependencies, code that handles outside input |
| [testing](plugins/objones-core/rules/testing.md) | Every session | Tests first, never loosened to pass, and fast |
| [verification](plugins/objones-core/rules/verification.md) | Every session | Evidence for claims, sources, docs checked against code |
| [workflow](plugins/objones-core/rules/workflow.md) | Every session | Staying on the task, git, finishing, subagents |
| [writing](plugins/objones-core/rules/writing.md) | Every session | Plain, specific prose |
| [agents](plugins/objones-core/rules/agents.md) | With matching files | Code that calls an LLM |
| [containers](plugins/objones-core/rules/containers.md) | With matching files | Docker, Compose and Kubernetes files |
| [ml](plugins/objones-core/rules/ml.md) | With matching files | Training and evaluation code |
| [python](plugins/objones-core/rules/python.md) | With matching files | Python style and tooling |
| [shell](plugins/objones-core/rules/shell.md) | With matching files | Shell scripts |
| [test-writing](plugins/objones-core/rules/test-writing.md) | With matching files | How to write a test that can fail |

They are my preferences, so read them before you use them. Some lines assume my setup: `workflow.md` refers to the superpowers plugin, `writing.md` to the `prose_guard` hook, and `agents.md` to the `building-effective-agents` skill.

`/objones-core:install-rules` lists which files are new, changed or identical. It never replaces a file you changed unless you name it, keeps a copy of any file it replaces, and never deletes a rule. Uninstalling the plugin leaves the rules in place.

## Plugins I use with these

[superpowers](https://github.com/obra/superpowers) gives Claude a process for larger work: design, plan, test first, review. My rules win where the two disagree, as [workflow](plugins/objones-core/rules/workflow.md) says. Nothing here needs it.

```text
/plugin install superpowers@claude-plugins-official
```

## Working on this repo

Each plugin is a folder in [plugins/](plugins/), and [marketplace.json](.claude-plugin/marketplace.json) lists them. These tests check that the plugins, the hooks and this README match what is in the folders:

```bash
uv run --no-project --with pytest python -m pytest tests
```

Each skill has its own tests and dependencies. Run them from the skill's folder. Where `SKILL.md` has a `test-command` near the top, use that. For most of the others, [section 3 of the 2026 audit](docs/SKILL_AUDIT.md#3-test-runs) lists the path. For example:

```bash
cd plugins/objones-tooling/skills/skill-builder
uv run --no-project --with pytest --with pyyaml python -m pytest tests
```

The hooks have their own tests: [objones-core's](plugins/objones-core/hooks/README.md#tests) and [objones-research's](plugins/objones-research/hooks/README.md#tests).

To try a change in a real session before merging it, run `claude --plugin-dir plugins/objones-core`.

[pyrightconfig.json](pyrightconfig.json) scopes Pyright and Pylance to the skill folders, sets the import paths each skill's tests use, and ignores the fixtures that are wrong on purpose. It expects a `.venv` at the repo root holding the packages the skills import. In VS Code, select it as the Python interpreter.

```bash
uv venv --python 3.13 .venv
uv pip install --python .venv/bin/python -r requirements-dev.txt
pyright
```

Two dated reports from November 2026 give the background: [docs/SKILL_AUDIT.md](docs/SKILL_AUDIT.md) covers the patterns the skills shared then and the standard I took from them, and [docs/EVAL_FRAMEWORK.md](docs/EVAL_FRAMEWORK.md) covers how to measure a skill. Skills added since are not in them.

[.gitignore](.gitignore) excludes source `.zip` archives, tool caches, local design notes and eval runs, and a few skills I keep private.

## License

[Apache License 2.0](LICENSE). [NOTICE](NOTICE) lists the parts adapted or copied from other projects.
