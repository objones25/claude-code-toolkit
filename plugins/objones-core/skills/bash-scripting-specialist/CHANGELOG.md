# Changelog

## 2026-12-21: fixes from the 2026-12-21 audit

A partial audit checked 164 of the skill's 1033 claims. `AUDIT.md` has the summary.

Scripts (each change has a test in `scripts/tests/test_audit_bash.py`):

- `scripts/test_matrix.sh`: exits 2 when docker is installed but its daemon is not running. It exited 1, which the header defines as "a run differed". The header now covers this case.
- `scripts/audit_bash.py`, rule B204: the message for `xargs --no-run-if-empty` says it needs macOS 14 or later, and the one for `base64 -w` says macOS 15 or later. Both called the flag GNU-only. The versions come from Apple's published source for macOS 13.0, 14.0, 15.0 and 26.0.
- `scripts/audit_bash.py`, rule B204: the `flock` message no longer says "util-linux only", because the Homebrew `flock` it suggests is a separate implementation.

Docs:

- `SKILL.md`: only the 100-line and control-flow threshold is credited to the Google Shell Style Guide. JSON, nested data, floating point and unit-testable internals are this skill's own criteria.
- `SKILL.md`, `references/tooling.md`: current versions are ShellCheck 0.12.0, shfmt 3.15.0 and kcov v44, as of 2026-12-21.
- `references/errors-and-traps.md`: the `set -e` table names its actual sources. It was credited to one section of the bash manual, which does not cover every row.
- `references/patterns.md`: when a command fails, GNU `xargs` exits 123 and macOS `xargs` exits 1. The text gave only 123.
- `references/security.md`: corrected the title of Vidar Holen's 2018 post.
- `references/security.md`: the two quoted ssh forms work with a bash or zsh login shell on the remote side, and with dash unless an argument has control characters. The text said the remote shell must be bash.
- `references/tooling.md`: a script function named `run` makes the bats test that sources it vanish, with a warning. The text said it silently aborted the suite.
- `references/portability.md`: the BusyBox results are dated to October 2026 on Alpine 3.24.3, which later releases have replaced.
