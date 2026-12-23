# claude-code-toolkit

`objones` is a Claude Code plugin for Python work: machine learning, PyTorch, testing and building AI agents. It ships skills, hooks and rules. The skills are being rebuilt one at a time; the old five-plugin version is on the `archive` branch.

## Install

In Claude Code:

```
/plugin marketplace add objones25/claude-code-toolkit
/plugin install objones@objones25
```

The hooks need `python3` (3.10 or later). For type errors after each edit, also install the `pyright-lsp` plugin.

### Rules

A plugin cannot install rules, so they come from a clone:

```bash
git clone https://github.com/objones25/claude-code-toolkit
python3 claude-code-toolkit/scripts/install_rules.py            # copy into ~/.claude/rules/objones/
python3 claude-code-toolkit/scripts/install_rules.py --link     # or symlink, so `git pull` updates them
python3 claude-code-toolkit/scripts/install_rules.py --uninstall
```

Rerun the copy after pulling to pick up changes. The script only replaces its own `objones/` folder.

## What is in it

- **Hooks** block risky git and shell commands, keep model weights and secrets out of commits, stop edits that loosen linter settings, format Python with ruff where the project uses it, notify you when Claude is waiting, and restore git state after compaction. See [hooks/README.md](hooks/README.md).
- **Rules** set standards for code style, Python, security, shell scripts, tests, verification and writing. See [rules/](rules/).
- **Skills** live in [skills/](skills/). [docs/standards.md](docs/standards.md) holds the standards each one must meet, and [docs/evals.md](docs/evals.md) how they are measured.

## License

Apache-2.0
