# Hooks

The hooks of the `objones` plugin. Each one blocks an action with a reason Claude can act on, does a chore itself, or tells Claude something it would miss. None of them asks you to approve anything. They need Python 3.10 or later and only the standard library, and they let the action through if they fail.

| Hook | Event, matcher | What it does |
| --- | --- | --- |
| [bash_guard.py](bash_guard.py) | PreToolUse, `Bash` | Blocks risky git and shell commands (below) |
| [path_guard.py](path_guard.py) | PreToolUse, `Bash\|Read` | Blocks a read or a shell command that names a path that isn't there (below) |
| [merge_guard.py](merge_guard.py) | PreToolUse, GitHub's MCP tools | Blocks merging a pull request and writing files to `main`. bash_guard uses the same checks for commands |
| [config_guard.py](config_guard.py) | PreToolUse, `Edit\|Write` | Blocks changes to an existing ruff, pyright or mypy configuration |
| [ruff_on_edit.py](ruff_on_edit.py) | PostToolUse, `Edit\|Write` | Formats and fixes an edited Python file with ruff and reports what is left. Only in projects that configure ruff, and it formats only a file whose committed version is already format-clean |
| [load_warning.py](load_warning.py) | PostToolUse and PostToolUseFailure, `Bash` | When the 1-minute load average is over twice the number of cores, tells Claude to hold off browser runs, long test suites and builds, and shows you the load |
| [notify_idle.py](notify_idle.py) | Notification, `idle_prompt` | Shows a desktop notification when Claude is waiting for you |
| [recall.py](../skills/recall/scripts/recall.py) `recap` | SessionStart, `startup` and `clear` | Lists this folder's five latest sessions: date, title, how each ended and its pull requests. It lives with the recall skill, which searches the same index |
| [card_hook.py](../skills/usage-plate/scripts/card_hook.py) | SessionStart (`startup`, `resume`, `clear`) and SessionEnd | Draws the usage card from the ledger, then refreshes the ledger and the page in the background. Opens the page once a day. Does nothing in scripted runs. It lives with the usage-plate skill |
| [compact_context.py](compact_context.py) | SessionStart, `compact` | Gives Claude the branch, uncommitted files and recent commits after compaction |

[shell_scan.py](shell_scan.py) finds the commands inside a line of shell, and [commit_guard.py](commit_guard.py) holds bash_guard's checks on `git add` and `git commit`. Type errors are not a hook: install the `pyright-lsp` plugin, which sends pyright's diagnostics to Claude after every edit.

## bash_guard

Denied:

- committing to `main` or `master`, except a repo's first commit
- pushing to `main` or `master`, force pushes with or without a lease, deleting a remote branch, `--mirror` and `--all`
- merging a pull request, moving `main` or `master` through the API, and editing or deleting a ruleset or branch protection, by `gh`, `gh api`, GraphQL or `curl`. Merging stays with you, because agents use your GitHub login and GitHub can't tell you apart. Creating a ruleset is allowed
- skipping git hooks with `--no-verify`, or with `core.hooksPath` in a repository that has any installed
- `git reset --hard`, `git checkout -- <path>`, `git restore`, `git clean -f` and `git switch --discard-changes` while there are changes they would lose
- `rm -r` of `/`, `~`, `.`, `..`, a bare glob, any repo's root, the current folder or one above it, or a path that starts with a variable that might be empty (`"$DIR/"`; write `"${DIR:?}/"`)
- `git add` and `git commit` that would take in an ML artifact over 1 MB (`.pt`, `.ckpt`, `.safetensors`, `.npy`, `.parquet` and others), any file over 10 MB, a credential file, or a file containing an API key, token or private key
- reading or copying credential files such as `.env`, `*.pem`, `*.key` and anything in `~/.ssh` or `~/.aws`

It looks inside quotes, `$(...)`, `bash -c`, `eval` and heredocs, and follows `cd` and `git switch` within one command. It catches mistakes and will not stop someone working around it. These get through:

- text piped into a shell, such as `cat x | bash`, and script files
- a GraphQL merge whose query is read from a file, and a default branch with a name other than `main` or `master`
- inline Python, `grep -r KEY .`, `printenv`, and `find -exec cat`
- a folder named by a variable, as in `cd "$DIR" && git commit`
- `git commit <paths>`: only staged files and `-a` are checked

Permission deny rules in `~/.claude/settings.json` cover Claude's own Read tool.

## path_guard

Denied: a Read of a missing file, and a shell command that gives one to `cat`, `head`, `tail`, `wc`, `sed`, `grep` or `cd`. The reason lists what the nearest existing folder holds, closest name first, so Claude can correct the path without another `ls`. A blocked command doesn't run at all, so Claude has to send all of it again.

These pass, because the text alone doesn't show a mistake:

- a command written to cope with a missing file: `||`, `if`, `test`, `2>/dev/null`
- anything after a command that might have created the file, such as a script or `mkdir`
- paths with a variable or a glob, and files opened inside a script
- `ls` and `stat`, which are how to check whether a path exists

## Tests

From the repo root:

```bash
uv run --isolated --no-project --with pytest python -m pytest hooks/tests
```
