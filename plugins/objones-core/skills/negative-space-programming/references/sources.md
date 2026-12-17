# Sources

What the skill relies on and how much of it was read. "Checked 2026-12-17" means a passage the skill relies on was read on the page that day, not that the whole page was checked.

| Source | Used for | Read |
|---|---|---|
| https://github.com/tigerbeetle/tigerbeetle/blob/main/docs/TIGER_STYLE.md | `rules.md`, size limits in `other-languages.md` | Checked 2026-12-17 |
| https://tigerbeetle.com/blog/2023-12-27-it-takes-two-to-contract | Pair assertions | Checked 2026-12-17 |
| https://tigerbeetle.com/blog/2026-08-20-protocol-aware-dst | Assertions stay on in production | Searched for that passage only, 2026-12-17 |
| https://spinroot.com/gerard/pdf/P10.pdf | Power of Ten rules | Checked 2026-12-17 |
| https://www.usenix.org/system/files/conference/osdi14/osdi14-paper-yuan.pdf | Failure study | Checked 2026-12-17 |
| https://double-trouble.dev/post/negativ-space-programming/ | Origin of the name; blog post, weak source | Checked 2026-12-17 |
| https://raw.githubusercontent.com/ziglang/zig/0.15.1/lib/std/debug.zig | What `std.debug.assert` does in each build mode | Doc comment of `assert`, 2026-12-17 |
| https://ziglang.org/documentation/master/ | Illegal behavior with safety checks off | Checked 2026-12-17 |
| https://github.com/kisielk/errcheck (README) | What `errcheck` reports; not run | Checked 2026-12-17 |
| https://staticcheck.dev/docs/checks/ | `SA9003` is non-default; not run | Entry for SA9003, 2026-12-17 |
| https://docs.python.org/3/library/dataclasses.html | What `frozen=True` does not prevent | Checked 2026-12-17 |
| https://modwsgi.readthedocs.io/en/master/configuration-directives/WSGIPythonOptimize.html | `WSGIPythonOptimize` default | Checked 2026-12-17 |
| https://github.com/microsoft/pyright/blob/main/docs/configuration.md | Rule names; `scripts/test_types.py` also pins them | Checked 2026-12-17 |

The TigerStyle conference talk linked in `rules.md` was not watched.

Behavior of Python, NumPy, pytest, ruff, mypy and pyright was checked by running them. The version and date stand beside each claim that depends on one.
