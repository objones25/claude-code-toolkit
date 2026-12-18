# objones-research hooks

| Hook | Event | What it does |
| --- | --- | --- |
| [paper_lint_on_edit](paper_lint_on_edit.py) | PostToolUse on `Edit`, `Write` and `MultiEdit` | Runs the paper-writing skill's `paper_lint.py` on an edited `.tex` or `.bib` file and passes the findings to Claude. It never blocks. |

A `.tex` file is only checked when it, or a `main.tex` in its folder or the folder above, contains `\begin{abstract}`. That keeps it off LaTeX that is not a paper, such as worksheets and slides. Only findings in the edited file are reported, and the report stops at about 3,000 characters. An edited section file is checked on its own, so counts that span the paper (dashes, references) cover that file only; run `paper_lint.py` on the project for whole-paper counts.

Settings, as environment variables:

| Variable | Effect |
| --- | --- |
| `PAPER_LINT_HOOK=off` | Switch the hook off |
| `PAPER_LINT_PROFILE=lab` | Add the Zhuang Liu lab's house conventions (see the skill's `references/lab-conventions.md`). Any value other than `core` or `lab` is reported back and nothing runs |

The hook needs `python3` 3.10 or later and uses only the standard library. It imports the linter from `../skills/paper-writing/scripts/`, so the two ship together.

## Tests

```bash
uv run --no-project --with pytest python -m pytest plugins/objones-research/hooks/tests
```
