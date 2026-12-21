# Audit record

## 2026-12-20: partial fact-check (audit-skill, risk scope)

Checked 203 of 519 claims (39%), highest risk first: 169 confirmed, 14 wrong, 8 stale, 6 disputed
and 6 that could not be verified. The blind review stopped at its 3-round cap. The other 316 claims
were not checked and are not verified. The report is kept outside the repository.

The reference was a copy fetched on 2026-12-20, with Claude Code 2.1.353 installed. No hook was run
inside a live Claude Code session, so statements about Claude Code's own behaviour rest on the docs.

What happened to the findings (fixes are listed in `CHANGELOG.md`, 2026-12-21):

| Finding | Outcome |
|---|---|
| `hookspec.py` lacked PreSkillShellCommand and Interrupt, both added after 2026-10-25 | Added to every table, with tests |
| Wrong `onFailure` and exit 1 warnings in `check_hooks.py` | Fixed, with tests |
| Wrong stdout, stderr, exit 1 and missing-script results in `dry_run.py` | Fixed, with tests |
| Wrong or outdated entries in `gotchas.md`, `SKILL.md` and `recipes.md` | Text corrected |
| Disputed: stale or wrong, and claims joining two facts | Reworded so each statement holds by itself |
| Disputed: where `watchPaths` nests on CwdChanged and FileChanged | The reference does not say. `dry_run.py` no longer reports a top-level one as ignored |
| Not verifiable: PermissionRequest discards stderr | Removed from `gotchas.md` and both scripts |
| Not verifiable: the check and transcription dated 2026-10-25 | Left as dated records |

Not checked at all: `format_on_edit.py`, `protect_paths.py`, `session_context.py`, `fetch_reference.py`
and the test files. The test suite passed during the audit.
