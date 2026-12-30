# Tool use

## Commands you type

- Use absolute paths, and confirm with `ls` that a path exists before you read it or build a longer command on it, unless a result in this session already showed it.
- The Bash tool runs zsh here, which stops at a pattern that matches nothing. Quote any argument with `*`, `?`, `[` or `]` that isn't meant to match files, and use `find` when a pattern may match nothing.
- macOS has BSD tools: write `sed -i '' 's/a/b/' file` and `date -v-1d`. GNU forms such as `sed -i 's/a/b/'`, `sed --in-place` and `date -d` fail.
- The system `python3` has no third-party packages. Use the project's environment (`uv run`), or `uv run --no-project --with <package> python` for a one-off script.
- For anything that runs over a minute, say what is running, how long it should take and what will show it finished. Run it in the background, wait for its notification instead of using `sleep`, and report when it ends or stalls.
- When the last checks on a change will take more than a few minutes, start them, then send the user a short account to judge while they run: what you built and how it works, the choices you made that they didn't ask for, and why the checks need to cover that much. If they object, stop the run. Passing tests can't show that a choice was wrong: one results page passed 727 while its ranking rule hid the leader in 8 of 10 groups.
- Start a command that commits, pushes or opens a pull request with `set -e -o pipefail`. Without it, one went on after its check and its `cd` had failed, and committed a leftover conflict marker under another repository's message.
- When a long job fails part-way, make it resume from where it stopped before you relaunch it. Don't start it again from the beginning to see whether it works.
- Read an existing file before you Write to it, even one your own shell command just made. Touching it in Bash doesn't count.

## Files that need the user's approval

- Before building in a project, read `permissions.ask` in its `.claude/settings.json`: each edit to those paths stops until the user answers. Write and test the file in the scratchpad, put it in place with one edit through the normal tool, and say beforehand that an approval is coming. A script created there and then edited several more times once left a session waiting over 20 minutes. Never write there through the shell to skip the prompt.

## Output size

- Before printing or reading files you haven't seen, list the folder (`find <dir> -maxdepth 2 | head -40`) and check sizes (`wc -c <files>`), then use the Read tool on the ones you need. When they come to more than 20,000 characters, find the part with `grep -n`, then read that range. A range can be too long as well: 860 lines of one report were 88,000 characters. Read it all only when the task needs every part, such as a plan to carry out or a guide to apply.
- Send the output of tests, builds, linters and any script you haven't sized to a file, then look inside it: `cmd > "$log" 2>&1; echo "exit $?"; wc -c < "$log"; tail -n 5 "$log" | cut -c1-200; grep -nE -m 20 'FAILED|Error' "$log" | cut -c1-200`. A call whose last command fails keeps about 10,000 characters and drops the middle, so don't chain `cat`, `head` and `ls -R` with `;` either. For a linter, ask for one line per finding (`ruff check --output-format concise`) and count by rule before reading any.
- `head` limits lines, not characters. For JSONL, minified or scraped text, add `| cut -c1-200`.
- When a result says the output was saved to a file, search that file with `grep -n`. Don't rerun the command or carry on from the preview.

## Subagents

- Ask for a reply under 4,000 characters: the verdict, the worst findings with file and line, what wasn't checked, and the path of a file with the full evidence. Name that file for its contents, because Claude Code stops a subagent from writing `report.md`.
- If you are a subagent, run a command that takes up to 10 minutes as one foreground call with `timeout: 600000`. Don't put it in the background and check on it with `sleep`: every check rereads your whole conversation. Claude Code sometimes moves it to the background after 180 seconds anyway: then end your turn, and its notification resumes you. Leave anything longer to the session that started you, and say so in your report.

## Long sessions

- When a task is finished and its results are saved in files, and the conversation has been compacted or is very long, end the reply by suggesting `/clear` before unrelated work. Name the files the next session should read. Every reply rereads the whole conversation: in one session of about ten job applications, storing and rereading it made up 89% of the main conversation's cost.
