# Installing scriptify

Needs Python 3.11 or later as `python3`, `uv`, git, and macOS or Linux.

1. Copy the folder, from the root of this repository:
   ```bash
   cp -R scriptify ~/.claude/skills/
   ```

2. Add the session-start hook to `~/.claude/settings.json`, beside any hooks already there. Replace `<you>`:
   ```json
   {
     "hooks": {
       "SessionStart": [
         {
           "hooks": [
             {
               "type": "command",
               "command": "python3",
               "args": ["/Users/<you>/.claude/skills/scriptify/hooks/session_index.py"],
               "timeout": 10
             }
           ]
         }
       ]
     }
   }
   ```
   Leave out `matcher`, so the list also comes back after `/clear` and compaction.

3. Start a new session and ask which scriptify scripts are registered. Claude should answer from its context without running anything.

## If the hook reports an error at session start

- `No such file`: the skill folder moved. Correct the path in `args`.
- `cannot import name 'StrEnum'`: `python3` is older than 3.11. Put the full path of a newer Python in `command`.

## Optional

Browser scripts need Chromium. See `references/browser-tasks.md`.
