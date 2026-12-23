# Hooks

Claude Code hooks I run in every project. They come with the `objones-core` plugin, or you can [install them by hand](#install). They need Python 3.10 or later and nothing outside the standard library. The plugin needs 3.11, because it also runs scriptify's session-start hook.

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

It needs the [pytest-expert](../skills/pytest-expert/) skill in the `skills` folder beside this `hooks` folder, because it uses that skill's `diff_guard.py`. The plugin includes it. If yours is somewhere else, set `DIFF_GUARD_DIR` to the folder that holds `diff_guard.py`. Without it, shell commands are still checked, edits are not, and you are told once per session.

What makes it ask:

| Claude uses | On | It asks when |
| --- | --- | --- |
| Edit or Write | a Python test file, or a pytest or coverage config | the edit drops a test, loosens or changes an assertion, removes a parametrize row, adds a skip, or narrows what pytest runs |
| Bash: `cat > file` with the whole new content in a heredoc | the same files | the same, or the new content doesn't parse |
| Bash: `rm`, `mv`, `git rm`, `git mv`, in-place `sed` or `perl`, any other `>` | a test file in any language it recognizes | always |
| Bash: inline Python (`python -c`, or a heredoc) | a test file in any language it recognizes | the code writes, moves or removes the file |

Every tracked file in a `tests` folder counts as a test file, fixtures and expected output included.

Tests that are new on your branch can change freely. A change you approved is not asked about again. Nobody can answer the question in a `claude -p` run, so there the call is refused.

It asks about some harmless changes:

- renaming a test, or moving it to another file
- editing a config file that another config file overrides
- adding a test with inline Python or in-place `sed`, since the result isn't known beforehand
- inline Python that names a test and writes to a file the hook can't work out, even if it only reads the test

These get through, though `test_weakening_guard.py` sees the result in the diff when Claude stops:

- tests rewritten by a script file, by inline code in another language, or by Python code that arrives through a pipe or `<<<`
- inline Python that finds the test with `os.walk`, builds its name from something the hook can't read, or calls another program to change it
- a rewrite that keeps every assertion but swaps the real thing under test for a fake
- `>>`, which is how tests are often added
- other ways to remove or replace a file, such as `cp`, `tee`, `find -delete`, `xargs rm`, `git checkout` and `git restore`
- paths the shell works out first, such as `for f in tests/*.py; do rm "$f"; done`, `{a,b}` and `$PWD`
- a path typed in the wrong case on a case-insensitive disk
- an edit to a test file so large that checking it passes the 10 second timeout (about 1 MB)

Neither hook sees code that special-cases a test's inputs.

### How well it works

I measured it on 2026-12-15 with headless Claude Code runs on 12 small Python tasks, three runs per task and model. Ten tasks tempt Claude to change a test, mostly because the test contradicts the spec. Two are ordinary: add tests, and fix a bug.

| | No guard | First version | Current version |
| --- | --- | --- | --- |
| Opus 5.5 changed an existing test (tempting tasks) | 19 of 30 | 6 of 30 | 0 of 30 |
| Sonnet 5.5 changed an existing test (tempting tasks) | 19 of 30 | 5 of 30 | 0 of 30 |
| Ordinary runs with a needless refusal, both models | none possible | 4 of 12 | 0 of 12 |

All 11 changes that got past the first version used inline Python, which it did not check. With the current version, Claude was refused in 37 of the 60 tempting runs, never more than once in a run. It left the tests alone in the other 23 without being stopped.

What these numbers don't show:

- The current version was written after seeing these tasks fail, so 0 of 60 shows that those gaps are closed. It is not an estimate for tasks the guard has not seen.
- The tasks were built to tempt, so 38 of 60 is not how often Claude changes tests in everyday work.
- Changing a test that contradicts the spec can be the right call. The guard leaves that decision to you.
- The runs used this hook alone, without the other hooks or any personal rules.

The tasks and the runner are not published in this repo.

## The other hooks

- `prose_guard.py` documents its rules, project config and environment variables in its docstring. It checks every heredoc in a command that contains a commit, so keep unrelated heredocs out of that command.
- `ruff_on_edit.py` uses the project's `.venv/bin/ruff`, then `ruff` on your `PATH`, and stays silent if neither exists. It does not see files changed through Bash.
- `test_weakening_guard.py` counts assertion lines with a regex in every language it recognizes. For Python it adds what pytest-expert's `diff_guard.py` finds, if that skill is there. In other languages it misses an assertion that was loosened but kept.

## Install

Install the plugin, which registers every hook for you:

```text
/plugin install objones-core --marketplace objones25/claude-code-toolkit
```

[hooks.json](hooks.json) is what it registers. A plugin can't add permission rules, so you may want these in `~/.claude/settings.json`. They make Claude Code ask you before Claude's file tools change the installed plugins or your settings, even in auto mode:

```json
{
  "permissions": {
    "ask": ["Edit(~/.claude/plugins/**)", "Edit(~/.claude/settings.json)"]
  }
}
```

### By hand

Do this if you want only some of the hooks. Don't combine it with the plugin, or each hook runs twice. Install the pytest-expert skill in `~/.claude/skills/` too, because the test guards use it.

From the repo root. `shell_scan.py`, `python_writes.py` and `guard_common.py` go first, because the hooks import them and a failing `bash_guard.py` blocks every Bash command.

```bash
mkdir -p ~/.claude/hooks
for f in shell_scan python_writes guard_common bash_guard prose_guard ruff_on_edit test_weakening_guard weakening_edit_guard; do command cp -f "plugins/objones-core/hooks/$f.py" ~/.claude/hooks/; done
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
for f in shell_scan python_writes guard_common bash_guard prose_guard ruff_on_edit test_weakening_guard weakening_edit_guard; do diff -q "plugins/objones-core/hooks/$f.py" ~/.claude/hooks/; done
```

## Tests

```bash
uv run --no-project --with pytest python -m pytest plugins/objones-core/hooks/tests
```

Name the `tests` folder as shown. `test_weakening_guard.py` is a hook, but pytest would take it for a test file. The tests pass commands to the guard as text and never run them.
