# My Skills

Claude Code skills I develop and maintain. Each folder is a self-contained skill with a `SKILL.md` at its root, plus whatever references, scripts, tests, assets, examples and evals it needs.

The repo also holds the [Claude Code hooks](#hooks) and [rules](#rules) I use in every project.

Two dated reports from November 2026 give the background: [docs/SKILL_AUDIT.md](docs/SKILL_AUDIT.md) covers the patterns the skills shared then and the standard I took from them, and [docs/EVAL_FRAMEWORK.md](docs/EVAL_FRAMEWORK.md) covers how to measure a skill. Skills added since are not in them.

## Skills

### Python and software engineering

| Skill | What it does |
| --- | --- |
| [async-expert](async-expert/) | Writes, reviews and debugs concurrent Python (asyncio, httpx, anyio, FastAPI), with numbered rules, an AST audit script and drop-in helpers. |
| [design-patterns-expert](design-patterns-expert/) | Helps choose, or decline, a design pattern for Python code, with runnable examples and a script that checks the skill's version-dependent claims. |
| [documentation-expert](documentation-expert/) | Writes and audits READMEs, API references and docstrings, using scripts that check doc claims against the source. |
| [negative-space-programming](negative-space-programming/) | Adds runtime checks for what must never happen (assertions, bounded loops, the split between programmer and operating errors), with an audit script. |
| [observability-expert](observability-expert/) | Sets up Python logging, structured JSON logs, correlation IDs, service metrics and Weights & Biases tracking, with a 17-check audit script and a drop-in `obslog` package. |
| [pytest-expert](pytest-expert/) | Builds, audits and hardens pytest suites, with scripts that catch tests that cannot fail and tests weakened to get green, plus mutation, flaky-test, CI and hook tooling. |

### Infrastructure and tooling

| Skill | What it does |
| --- | --- |
| [bash-scripting-specialist](bash-scripting-specialist/) | Writes, reviews and ports bash scripts, with a strict-mode template, a bats suite, a custom audit script and a multi-version test runner. |
| [hook-writer](hook-writer/) | Designs, writes and debugs Claude Code hooks, starting from the live hooks reference, with a linter, a dry-run tool and handler templates. |
| [setup](setup/) | Sets up a project for agentic coding with Claude Code: interviews the user, writes a lean CLAUDE.md, rules, permissions, subagents, project skills and `.mcp.json`, and switches off what the project does not need, with a config linter and a per-project context inventory. |

### Machine learning and scientific computing

| Skill | What it does |
| --- | --- |
| [massively-parallel-rl](massively-parallel-rl/) | Scales RL to thousands or millions of vectorized environments, with runnable JAX scaffolds, scaling-law tools and tests pinned to published results. |
| [pytorch](pytorch/) | PyTorch 2.15 engineering reference with a linter, a training triage tool, memory sizing and an API drift checker. |
| [robot-learning-expert](robot-learning-expert/) | Explains RL concepts and helps design and debug robot policies, using a routing `SKILL.md`, paper digests and tested numerical oracle scripts. |
| [scientific-computing](scientific-computing/) | NumPy and SciPy engineering reference with a symptom-indexed debugging guide and a version-drift checker. |
| [transformer-architecture](transformer-architecture/) | Sizes, implements and debugs decoder-only transformer LLMs, with exact-count budget scripts, property tests and paper digests. |

### Agents, research and skills

| Skill | What it does |
| --- | --- |
| [skill-builder](skill-builder/) | Creates new skills and brings existing ones up to standard, with a conformance checker, templates, a read-only subagent that grades eval runs, and a packaging check that tests the unpacked zip. |
| [audit-skill](audit-skill/) | Fact-checks a skill without changing it: tests its claims, scripts and citations against code, docs and papers, and writes a report that cites a source or command output for every verdict. |
| [scriptify](scriptify/) | Turns repeated tasks into tested scripts behind one runner with dry runs, drift checks and a registry, plus a session-start hook that lists them. |
| [building-effective-agents](building-effective-agents/) | Diagnoses and designs LLM agents and their harnesses, routing each symptom to a starting reference, with mostly stdlib scripts and an A/B eval set. |

Skills I no longer use are in [archive/](archive/).

## Using a skill

From the repo root, copy a skill's folder into `~/.claude/skills/`, or into `.claude/skills/` in a project:

```bash
mkdir -p ~/.claude/skills
cp -R pytest-expert ~/.claude/skills/
```

Claude Code picks up the skill from its `SKILL.md`. Some skills need extra tools, which they list in their own `SKILL.md` or `INSTALL.md`.

## Hooks

[hooks/](hooks/) holds five Claude Code hooks:

- a guard that stops commits and pushes to `main`, force pushes, and reads of credential files
- a guard that makes Claude ask before it weakens, removes or overwrites an existing test
- a check, when Claude finishes, for tests that were weakened anyway
- a check for AI-sounding wording in docs, commit messages and replies
- `ruff` on each Python file Claude edits

On ten small tasks built to tempt Claude into changing a test, it changed one in 38 of 60 runs without the test guard and in none of 60 with it. [hooks/README.md](hooks/README.md) has the details and limits of that result, each hook's known gaps, and how to install them.

## Rules

[rules/](rules/) holds the instructions Claude Code loads from my `~/.claude/rules/` folder. A file with `paths:` at the top loads only when Claude works with a matching file. The others load in every session.

| Loads | Files |
| --- | --- |
| Every session | [code-style](rules/code-style.md), [security](rules/security.md), [testing](rules/testing.md), [verification](rules/verification.md), [workflow](rules/workflow.md), [writing](rules/writing.md) |
| With matching files | [agents](rules/agents.md), [containers](rules/containers.md), [ml](rules/ml.md), [python](rules/python.md), [shell](rules/shell.md), [test-writing](rules/test-writing.md) |

They are personal preferences, so read them before you use them. To install them all from the repo root (`-i` asks before replacing a file of the same name):

```bash
mkdir -p ~/.claude/rules
cp -i rules/*.md ~/.claude/rules/
```

Some lines assume my setup: `workflow.md` refers to the superpowers plugin, `writing.md` to the `prose_guard` hook, and `agents.md` to the `building-effective-agents` skill.

Rules are guidance that Claude can miss. The [hooks](#hooks) enforce the few things that must not happen.

## Running a skill's tests

Test locations and dependencies differ between skills. Run the tests from the skill's own folder. Where `SKILL.md` has a `test-command` near the top, use that. For most of the others, [section 3 of the audit](docs/SKILL_AUDIT.md#3-test-runs) lists the path. For example:

```bash
cd transformer-architecture
uv run --no-project --with pytest --with torch --with numpy --with scipy python -m pytest
```

The hooks have [their own tests](hooks/README.md#tests).

## Type checking

[pyrightconfig.json](pyrightconfig.json) scopes Pyright and Pylance to the skill folders, sets the import paths each skill's tests use, and ignores the fixtures that are wrong on purpose. It expects a `.venv` at the repo root holding the packages the skills import:

```bash
uv venv --python 3.13 .venv
uv pip install --python .venv/bin/python -r requirements-dev.txt
pyright
```

In VS Code, select `.venv` as the Python interpreter so Pylance resolves the same packages.

## What is not in this repo

[.gitignore](.gitignore) excludes source `.zip` archives, tool caches, local design notes and eval runs, and a few skills I keep private.
