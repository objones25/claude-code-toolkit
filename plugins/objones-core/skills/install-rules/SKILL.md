---
name: install-rules
description: "Copy this plugin's rule files into ~/.claude/rules, where Claude Code loads them in every project. Use when the plugin was just installed or updated. It lists what would change first and never replaces an edited file unless told to."
disable-model-invocation: true
metadata:
  test-command: "uv run --no-project --with pytest python -m pytest tests"
---

# Install the rules

Plugins can't load rule files, so this skill copies them from the plugin's `rules/` folder to `~/.claude/rules/`. Rules there apply to every project on this machine.

1. **List.** Run this, which writes nothing, and show the user the result:
   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT}/skills/install-rules/scripts/install_rules.py"
   ```
   If every file is `identical` or `yours`, say so and stop.

2. **Show the differences.** For each `changed` file, run `diff ~/.claude/rules/NAME "${CLAUDE_PLUGIN_ROOT}/rules/NAME"` and say in a sentence what the plugin's version would add or remove. The user may have edited that file on purpose.

3. **Ask.** Say which new files would be added, and ask which changed files to replace. Do nothing until they answer. If they want only some of the new files, copy those by hand, because `--apply` adds all of them.

4. **Apply.** Name only the files the user chose:
   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT}/skills/install-rules/scripts/install_rules.py" --apply --replace NAME NAME
   ```
   Leave out `--replace` if they chose none. Tell the user where the backup is and that the rules load from the next session.

Exit code 1 means some files still differ, which is fine if the user chose to keep them. Exit code 2 means it wrote nothing, or stopped on a file error: show the message.

## Limits

- It never deletes a rule. If a rule is dropped from the plugin, it shows up as `yours`.
- It never writes through a symbolic link. Those files are listed as `link`.
- It doesn't read project rules in `.claude/rules/`.
