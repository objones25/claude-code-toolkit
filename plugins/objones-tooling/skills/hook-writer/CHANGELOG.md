# Changelog

## 0.2.0, 2026-12-21: fixes from the 2026-12-20 audit

A partial audit compared the skill with the hooks reference fetched on 2026-12-20 (Claude Code 2.1.353). `AUDIT.md` has the summary. Ids in brackets are the audit's own item ids.

Scripts (each change has a test in `tests/test_audit_2026_12_20.py`):

- `scripts/hookspec.py` (I-W3-0002, I-W3-0004, I-W3-0016, I-W3-0019, I-F2-0017): added the events `PreSkillShellCommand` (2.1.332) and `Interrupt` (2.1.335), so the table has 35 events. `PreSkillShellCommand` blocks on exit 2, takes `tool_name` matchers and `if` rules; `Interrupt` ignores exit 2 and matches on `source`. The header and the unknown-event warning now say the tables were re-checked on 2026-12-20, not only transcribed on 2026-10-25.
- `scripts/hookspec.py` (I-W3-0022): `TOP_LEVEL_DECISION` now includes `TeammateIdle`, `TaskCompleted` and `PreSkillShellCommand`.
- `scripts/hookspec.py` (I-W3-0027, I-W3-0029): `Interrupt` has a 30 s default timeout.
- `scripts/hookspec.py`, `scripts/dry_run.py` (I-W3-0126, I-F1-0031): plain stdout on exit 0 from PreCompact is reported as instructions for the compaction summary, and from WorktreeCreate as the worktree path. Other events still say debug log.
- `scripts/dry_run.py` (I-F1-0029): on exit 2 the output says who receives stderr: the user for PreModelSwitch, PreCompact, UserPromptExpansion and UserPromptSubmit, nobody for ConfigChange, Elicitation and ElicitationResult, Claude for the rest.
- `scripts/dry_run.py` (I-W3-0128): any non-zero exit on WorktreeCreate and WorktreeRemove is reported as a failure that blocks, and the "exit 1 does not block" note is not printed when `onFailure` is `block`.
- `scripts/dry_run.py` (I-W2-0047): the missing-script exemption for exit 2 now covers Stop, SubagentStop, TaskCompleted, TeammateIdle and a plugin's UserPromptSubmit (a `hooks.json` file), and matches `No such file` and `can't open` in any letter case.
- `scripts/dry_run.py` (I-F2-0003): a top-level `watchPaths` on CwdChanged and FileChanged is no longer reported as ignored, because the reference does not say where that field nests there.
- `scripts/check_hooks.py` (I-W3-0052): `onFailure` on an `mcp_tool` hook no longer warns; the note names v2.1.328 for `mcp_tool` and v2.1.295 for command and http.
- `scripts/check_hooks.py` (I-W3-0063): the "exit 1 does NOT block" warning is not shown for WorktreeCreate, WorktreeRemove or handlers with `onFailure: "block"`.
- `scripts/dry_run.py`, `scripts/check_hooks.py`: `dry_run.py` accepts `PreSkillShellCommand` (with `--tool`) and `Interrupt` events, and reads a PreSkillShellCommand JSON deny, ask or defer as a block. The "script not found" message in `check_hooks.py` now says 127 only applies when the missing script is the command itself.

Docs:

- `references/gotchas.md` and the PermissionRequest messages in `check_hooks.py` and `dry_run.py` no longer say stderr is discarded. The reference does not say what happens to it.
- `references/gotchas.md` line 3 (I-W2-0003, I-F2-0016): entries are tagged with their section or marked Observed, not all named; the date line says what was re-checked on 2026-12-20. The untagged user-level formatter entry is marked as an inference.
- `references/gotchas.md` exit-code entries (I-W2-0013, I-F1-0007, I-F2-0015): the exit 2 list includes `PreSkillShellCommand` (blocks) and `Interrupt` (ignored). The exit 1 entry names the `onFailure: "block"` exception.
- `references/gotchas.md` (I-W2-0022): exit 2 plus JSON still blocks with most JSON; `continue: false` takes precedence on Stop and SubagentStop; `hookSpecificOutput` is ignored on Elicitation and ElicitationResult.
- `references/gotchas.md` (I-W2-0042, I-W2-0047): 127 only when the missing script is the command itself; `sh -c 'python3 missing.py'` exits 2; the exemption list has five hooks, with its exact stdout and stderr condition.
- `references/gotchas.md` (I-W2-0078): the 10,000-character preview rule excludes PreCompact stdout. The plain-stdout entry at the end lists PreCompact and WorktreeCreate.
- `references/gotchas.md`: default timeouts list `Interrupt`; `onFailure` entries mention `mcp_tool` and v2.1.328; the `if` entry lists `PreSkillShellCommand`. These follow from the new events and the reference text, not from separate audit items.
- `SKILL.md` (I-F2-0014): step 5 of the ladder no longer claims an early exit makes the hook fire less often.
- `SKILL.md` (I-F1-0002, I-F1-0003): the gotchas are described as mostly citing the reference, a few marked Observed, not as all verified reference warnings.
- `SKILL.md` (I-F2-0015): the dated claim says what the 2026-12-20 audit corrected.
- `references/recipes.md` (I-W1-0059): `check_migration_target.py` is an illustrative example with no template in `assets/templates/`.
- `SKILL.md`: added `metadata.test-command`.
