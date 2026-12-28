# Tool use

## Commands you type

- Use absolute paths, and confirm with `ls` that a path exists before you read it or build a longer command on it, unless a result in this session already showed it.
- The Bash tool runs zsh here, which stops at a pattern that matches nothing. Quote any argument with `*`, `?`, `[` or `]` that isn't meant to match files, and use `find` when a pattern may match nothing.
- macOS has BSD tools: write `sed -i '' 's/a/b/' file` and `date -v-1d`. GNU forms such as `sed -i 's/a/b/'`, `sed --in-place` and `date -d` fail.
- The system `python3` has no third-party packages. Use the project's environment (`uv run`), or `uv run --no-project --with <package> python` for a one-off script.
- For anything that runs over a minute, say what is running, how long it should take and what will show it finished. Run it in the background, wait for its notification instead of using `sleep`, and report when it ends or stalls.
