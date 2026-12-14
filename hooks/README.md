# Hooks

Claude Code hooks I run at user level, in every project. They need Python 3.9 or later and nothing outside the standard library.

| Hook | Event and matcher | What it does | Can it stop Claude? |
| --- | --- | --- | --- |
| [bash_guard.py](bash_guard.py) | PreToolUse, `Bash` | Checks git commands and reads of credential files | Yes. It denies or asks |
| [prose_guard.py](prose_guard.py) | PreToolUse, `Write\|Edit\|MultiEdit\|Bash`, and Stop | Flags AI-sounding wording in docs, commit messages and replies | Yes. It denies, asks, or requests a rewrite |
| [ruff_on_edit.py](ruff_on_edit.py) | PostToolUse, `Edit\|Write` | Runs `ruff check` on an edited Python file, in projects that configure ruff | No |
| [test_weakening_guard.py](test_weakening_guard.py) | Stop | Reports tests that lost assertions, were deleted, or gained a skip since the branch split from main | No |

[shell_scan.py](shell_scan.py) is not a hook. `bash_guard.py` uses it to find the commands inside a line of shell.

## bash_guard

Denied:

- committing to `main` or `master`, except a repo's first commit
- pushing to `main` or `master`, and any force push
- skipping git hooks with `--no-verify` or `core.hooksPath`
- reading or copying credential files such as `.env`, `*.pem`, `*.key` and anything in `~/.ssh` or `~/.aws`

It asks before `--force-with-lease`, before deleting a remote branch, and when the script itself hits an error.

It looks inside quotes, `$(...)`, `bash -c`, `eval` and heredocs, and follows `cd` and `git switch` within one command. It catches mistakes and will not stop someone working around it. These get through:

- text piped into a shell, such as `cat x | bash`, and script files
- inline Python, `grep -r KEY .`, `printenv`, and `find -exec cat`
- a folder named by a variable, as in `cd "$DIR" && git commit`
- wrapper options spelled out with a separate value, such as `sudo --user bob cat .env`

Add `Read` deny rules in `settings.json` for the files you care about. They cover Claude's file tools, which this hook never sees.

## The other hooks

- `prose_guard.py` documents its rules, project config and environment variables in its docstring. It checks every heredoc in a command that contains a commit, so keep unrelated heredocs out of that command.
- `ruff_on_edit.py` uses the project's `.venv/bin/ruff`, then `ruff` on your `PATH`, and stays silent if neither exists. It does not see files changed through Bash.
- `test_weakening_guard.py` counts assertion lines with a regex, so it misses an assertion that was loosened but kept. For Python projects, [pytest-expert](../pytest-expert/) has a stricter `diff_guard.py`.

## Install

From the repo root. `shell_scan.py` goes first, because `bash_guard.py` fails without it and a failing guard blocks every Bash command.

```bash
mkdir -p ~/.claude/hooks
for f in shell_scan bash_guard prose_guard ruff_on_edit test_weakening_guard; do command cp -f "hooks/$f.py" ~/.claude/hooks/; done
```

Then merge this into `~/.claude/settings.json`:

```json
{
  "hooks": {
    "PreToolUse": [
      {"matcher": "Bash", "hooks": [{"type": "command", "command": "python3 \"$HOME/.claude/hooks/bash_guard.py\"", "timeout": 15, "onFailure": "block"}]},
      {"matcher": "Write|Edit|MultiEdit|Bash", "hooks": [{"type": "command", "command": "python3 \"$HOME/.claude/hooks/prose_guard.py\"", "timeout": 10}]}
    ],
    "PostToolUse": [
      {"matcher": "Edit|Write", "hooks": [{"type": "command", "command": "python3 \"$HOME/.claude/hooks/ruff_on_edit.py\"", "timeout": 30}]}
    ],
    "Stop": [
      {"hooks": [{"type": "command", "command": "python3 \"$HOME/.claude/hooks/test_weakening_guard.py\"", "timeout": 20}]},
      {"hooks": [{"type": "command", "command": "python3 \"$HOME/.claude/hooks/prose_guard.py\"", "timeout": 10}]}
    ]
  }
}
```

`onFailure` needs Claude Code 2.1.295 or later.

To see whether the installed copies have drifted from the repo (no output means they match):

```bash
for f in shell_scan bash_guard prose_guard ruff_on_edit test_weakening_guard; do diff -q "hooks/$f.py" ~/.claude/hooks/; done
```

## Tests

```bash
uv run --no-project --with pytest python -m pytest hooks/tests
```

Name the `tests` folder as shown. `test_weakening_guard.py` is a hook, but pytest would take it for a test file. The tests pass commands to the guard as text and never run them.
