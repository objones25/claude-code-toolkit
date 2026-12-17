---
name: install-rules
description: "Copy this plugin's rule files into ~/.claude/rules, where Claude Code loads them in every project. Use when the plugin was just installed or updated. It lists what would change first and never replaces an edited file unless told to."
disable-model-invocation: true
metadata:
  test-command: "uv run --no-project --with pytest python -m pytest tests"
---

# Install the rules

Plugins can't load rule files, so this skill copies them from the plugin's `rules/` folder to `~/.claude/rules/`, or to `rules/` in `CLAUDE_CONFIG_DIR` if that is set. Rules there apply to every project on this machine.

1. **List.** Run this, which writes nothing, and show the user the result:
   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT}/skills/install-rules/scripts/install_rules.py"
   ```
   If every file is `identical` or `yours`, say so and stop.

2. **Show the differences.** The output starts with the two folders it compared, after `from` and `to`. For each `changed` file, run `diff TO/NAME FROM/NAME` and say in a sentence what the plugin's version would add or remove. The user may have edited that file on purpose.

3. **Ask.** Ask which new files to add and which changed files to replace. Do nothing until they answer.

4. **Apply.** Name only the files the user chose, and leave out a flag they chose nothing for:
   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT}/skills/install-rules/scripts/install_rules.py" --add NAME NAME --replace NAME
   ```
   `--add` with no names adds every new file. Tell the user where the backup is and that the rules load from the next session.

Exit code 1 means some files are new or still differ, which is fine if the user chose that. Exit code 2 means it could not run or stopped partway. Show the message and any `added` or `replaced` lines above it.

## Limits

- It never deletes a rule. If a rule is dropped from the plugin, it shows up as `yours`.
- It never writes through a symbolic link. A linked file is listed as `link`. If the rules folder itself is a link, it stops and names the real folder. Ask the user before running it again with `--target` set to that folder.
- It doesn't read project rules in `.claude/rules/`.
