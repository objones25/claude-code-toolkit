# Sources

What this skill's facts rest on, and how each was checked. All on 2026-12-14, macOS arm64, Python 3.13.2, uv 0.13.7.

| Fact | Source | Checked by |
|---|---|---|
| Plain stdout from a SessionStart hook is added to Claude's context; matchers are `startup`, `resume`, `clear`, `compact` and `fork`, and no matcher means all of them | Claude Code hooks reference, https://code.claude.com/docs/en/hooks.md, sections "SessionStart" and "Exit code 0" | Read live through `hook-writer/scripts/fetch_reference.py --refresh`, and run with hook-writer's `dry_run.py` |
| `argparse` exits 2 on bad arguments, which is why partial is 4 | Python 3.13.2 | Run |
| `uv run --script` passes the script's exit code through, and `uv lock --script` writes `run.py.lock` | uv 0.13.7 | Run |
| pytest exits 5 when it collects no tests | pytest under uv | Run |
| Without `--isolated`, `uv run --no-project` picked up packages from an active virtual environment | uv 0.13.7 | Run |
| Closing a persistent context closes its browser, and automating Chrome's default profile is not supported | Docstring of `launch_persistent_context`, https://github.com/microsoft/playwright-python/blob/main/playwright/sync_api/_generated.py | Read through Context7, as excerpts |
| `playwright install --no-remove` does not remove unused browsers | `playwright install --help`, 1.65.2 | Run |
| Playwright 1.65.2 with Chromium build 1255 runs the example | `examples/signup-form/` | Run |

## Judgment calls, not sourced

These numbers are the owner's or this skill's own choices, with no measurement behind them: the 70% fixed-steps threshold, 3 drifts, half residue over 3 runs, the 60 minute permit, the 600 second timeout, and the caps on the session-start list. The only measurement of token use is in `CHANGELOG.md`, and it found no saving on a very small task.
