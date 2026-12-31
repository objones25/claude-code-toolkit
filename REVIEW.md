# Mistakes this repository has made

Check a change against each one that fits it.

- **Text that a script parses.** Some Markdown is input to code: `skills/security-audit/attack-classes.cjs` reads the `Signals:` lines right under a title. A contents list added above them made the skill's unit review throw on every run. When a change edits a skill's Markdown, search that skill's scripts for what reads the file.
- **A check that passes without checking.** Scripts have reported files they couldn't parse as clean, and a CI secret scan read staged changes, of which CI has none. Input that is missing, empty or unreadable must fail or be named in the output.
- **A hook that reaches too far.** `bash_guard` refused the only form of commit that `/ship` accepts, and `ruff_on_edit` restyled whole files in projects that use ruff only for linting. For a new or wider block, look for a normal command or project that it now stops.
- **Transcripts counted twice.** Claude Code writes one reply as several lines that each repeat its whole usage, and a resumed session copies the earlier one. Anything that sums transcripts has to count each message id once.
- **State shared between plugin versions.** Sessions running different versions write to the same files under `~/.claude`. An older one once replaced the usage card with its own layout. Ask what an older or newer copy does with a file this change writes.
- **Advice that contradicts the repository's own settings.** `agent-crew` said a subagent's cache lasts 5 minutes while the agents in `agents/` set an hour, so warm agents were thrown away. Compare a number or default in a skill with the file that sets it.
- **Answers within reach of the agent being tested.** A copied repository kept its git history, which can hold the answer. In a skill that scores or blind-tests agents, look for every path to the expected result.
- **Descriptions left behind.** A skill's behaviour is also described in `README.md`, `.claude-plugin/marketplace.json` and `hooks/README.md`. A change to one has shipped without the others.
