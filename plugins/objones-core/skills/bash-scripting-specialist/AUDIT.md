# Audit record

## 2026-12-21: partial fact-check (audit-skill, risk scope)

Checked 164 of 1033 claims (16%), highest risk first: 142 confirmed, 4 wrong, 6 stale, 11 disputed
and 1 that could not be verified. The blind review stopped at its 3-round cap. The other 869 claims
were not checked and are not verified. The report is kept outside the repository.

Tests ran on macOS 26.5.1 (arm64) with bash 3.2.57 and 5.3.9, and with 4.0, 4.1, 4.2, 4.3.30,
4.4.18, 5.0, 5.1, 5.2.21 and 5.3 built from the ftp.gnu.org sources, whose signatures were not
checked. Other tools: ShellCheck 0.11.0 and bats 1.14.0.

What held up:

- Each feature tested from the 4.0 to 5.3 rows of the version table in `portability.md` first works
  in the version the table gives. The older rows (2.02 to 3.1) were not tested.
- All 10 tests in `assets/template.bats` pass on bash 3.2.57, 4.3.30, 4.4.18, 5.2.21, 5.3 and 5.3.9.

What happened to the findings (fixes are listed in `CHANGELOG.md`):

| Finding | Outcome |
|---|---|
| Wrong: `test_matrix.sh` exit code, `flock` message, `xargs` exit status, ssh remote shell | Fixed; the two script changes have tests |
| Stale: ShellCheck, shfmt and kcov versions | Updated to 2026-12-21 |
| Stale: Alpine 3.24.3 for the BusyBox results | Kept as a dated record and labelled as one |
| Disputed, but both sides found an error: style guide criteria, source of the `set -e` table, title of the Holen post, two "GNU-only" messages | Fixed; the messages have tests |
| Disputed: four records of the author's own test runs | Left as dated records. No log of those runs exists, and 5.3.20 and bats 1.13.0 were not run |
| Disputed: `ps` shows another process's arguments, and the version table result above | Left as they are. The disagreement was about how much the evidence shows |
| Not verifiable: every *tested* behavior ran on five bash versions | Left as a dated record |

Not run at all: shfmt, and `test_matrix.sh` with a working Docker daemon.
