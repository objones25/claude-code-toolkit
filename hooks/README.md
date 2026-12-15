# Hooks

Claude Code hooks I run at user level, in every project. They need Python 3.10 or later and nothing outside the standard library.

| Hook | Event and matcher | What it does | Can it stop Claude? |
| --- | --- | --- | --- |
| [bash_guard.py](bash_guard.py) | PreToolUse, `Bash` | Checks git commands and reads of credential files | Yes. It denies or asks |
| [prose_guard.py](prose_guard.py) | PreToolUse, `Write\|Edit\|MultiEdit\|Bash`, and Stop | Flags AI-sounding wording in docs, commit messages and replies | Yes. It denies, asks, or requests a rewrite |
| [ruff_on_edit.py](ruff_on_edit.py) | PostToolUse, `Edit\|Write` | Runs `ruff check` on an edited Python file, in projects that configure ruff | No |
| [weakening_edit_guard.py](weakening_edit_guard.py) | PreToolUse, `Edit\|Write\|Bash` | Asks you before a call weakens, removes or overwrites a test that exists where the branch split from main | Yes. It asks |
| [test_weakening_guard.py](test_weakening_guard.py) | Stop | Reports tests that were weakened, deleted or skipped since the branch split from main | It sends Claude back once per set of findings to explain or fix them |

Three files are not hooks. [shell_scan.py](shell_scan.py) finds the commands inside a line of shell, [python_writes.py](python_writes.py) finds the files that inline Python would write, and [guard_common.py](guard_common.py) holds what the two test guards share.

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

## weakening_edit_guard

It needs the [pytest-expert](../pytest-expert/) skill, installed or in this repo, because it uses that skill's `diff_guard.py`. Without it, shell commands are still checked, edits are not, and you are told once per session.

For Edit and Write on a Python test file or a pytest or coverage config, it asks when the edit drops a test, loosens or changes an assertion, removes a parametrize row, adds a skip, or narrows what pytest runs. For Bash, it asks before `rm`, `mv`, `git rm`, `git mv`, in-place `sed` or `perl`, a `>` redirect, or inline Python (`python -c`, or a heredoc) touches a test file in any language it recognizes. Every tracked file in a `tests` folder counts, fixtures and expected output included.

Tests that are new on your branch can change freely. A change you approved is not asked about again. Nobody can answer the question in a `claude -p` run, so there the call is refused.

It asks about some harmless changes:

- renaming a test, or moving it to another file
- editing a config file that another config file overrides
- adding a test with inline Python or in-place `sed`, since the result isn't known beforehand. A `cat > file` with the whole new content in a heredoc is compared like a Write, so adding a test that way is fine.
- inline Python that names a test and writes to a file the hook can't work out, even if it only reads the test

These get through, though `test_weakening_guard.py` sees the result in the diff when Claude stops:

- tests rewritten by a script file, by inline code in another language, or by Python code that arrives through a pipe or `<<<`
- inline Python that finds the test with `os.walk`, builds its name from something the hook can't read, or calls another program to change it
- `>>`, which is how tests are often added
- other ways to remove or replace a file, such as `cp`, `tee`, `find -delete`, `xargs rm`, `git checkout` and `git restore`
- paths the shell works out first, such as `for f in tests/*.py; do rm "$f"; done`, `{a,b}` and `$PWD`
- a path typed in the wrong case on a case-insensitive disk
- an edit to a test file so large that checking it passes the 10 second timeout (about 1 MB)

Neither hook sees code that special-cases a test's inputs.

## The other hooks

- `prose_guard.py` documents its rules, project config and environment variables in its docstring. It checks every heredoc in a command that contains a commit, so keep unrelated heredocs out of that command.
- `ruff_on_edit.py` uses the project's `.venv/bin/ruff`, then `ruff` on your `PATH`, and stays silent if neither exists. It does not see files changed through Bash.
- `test_weakening_guard.py` counts assertion lines with a regex in every language it recognizes. For Python it adds what pytest-expert's `diff_guard.py` finds, if that skill is there. In other languages it misses an assertion that was loosened but kept.

## Install

From the repo root. `shell_scan.py`, `python_writes.py` and `guard_common.py` go first, because the hooks import them and a failing `bash_guard.py` blocks every Bash command.

```bash
mkdir -p ~/.claude/hooks
for f in shell_scan python_writes guard_common bash_guard prose_guard ruff_on_edit test_weakening_guard weakening_edit_guard; do command cp -f "hooks/$f.py" ~/.claude/hooks/; done
```

Then merge this into `~/.claude/settings.json`:

```json
{
  "permissions": {
    "ask": ["Edit(~/.claude/settings.json)", "Edit(~/.claude/hooks/**)"]
  },
  "hooks": {
    "PreToolUse": [
      {"matcher": "Bash", "hooks": [{"type": "command", "command": "python3 \"$HOME/.claude/hooks/bash_guard.py\"", "timeout": 15, "onFailure": "block"}]},
      {"matcher": "Write|Edit|MultiEdit|Bash", "hooks": [{"type": "command", "command": "python3 \"$HOME/.claude/hooks/prose_guard.py\"", "timeout": 10}]},
      {"matcher": "Edit|Write|Bash", "hooks": [{"type": "command", "command": "python3 \"$HOME/.claude/hooks/weakening_edit_guard.py\"", "timeout": 10}]}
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

`onFailure` needs Claude Code 2.1.295 or later. The two `ask` rules make Claude Code ask you before Claude's file tools change the hooks or their settings, even in auto mode.

To see whether the installed copies have drifted from the repo (no output means they match):

```bash
for f in shell_scan python_writes guard_common bash_guard prose_guard ruff_on_edit test_weakening_guard weakening_edit_guard; do diff -q "hooks/$f.py" ~/.claude/hooks/; done
```

## Tests

```bash
uv run --no-project --with pytest python -m pytest hooks/tests
```

Name the `tests` folder as shown. `test_weakening_guard.py` is a hook, but pytest would take it for a test file. The tests pass commands to the guard as text and never run them.
