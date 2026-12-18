# Changelog

## 0.1.0, 2026-12-17

First version. It is based on the Zhuang Liu Lab writing guide (https://github.com/zlab-princeton-internal/writing-guide), with every rule paraphrased and credited. The upstream repository has no license, so no text is copied from it.

- `SKILL.md` and `references/`: the guide's rules with IDs, reasons and checks. Lab-only conventions are in `lab-conventions.md`.
- `scripts/paper_lint.py`: checks for 33 rule IDs in `.tex` and `.bib` files, follows `\input`, and has `core` and `lab` profiles and `draft` and `submit` stages.
- `scripts/check_citations.py`: looks up bibliography entries on Semantic Scholar, arXiv and Crossref.
- `agents/paper-reviewer.md`: a read-only reviewer for the rules that need judgement.
- `assets/templates/`: a paper skeleton with 7 verified references.
- The plugin's PostToolUse hook, `paper_lint_on_edit.py`, lints edited paper files without blocking.

### Test results by machine

| Date | Machine | Versions | Result |
|---|---|---|---|
| 2026-12-17 | macOS arm64 | Python 3.13.2 | 117 skill tests passed; 12 hook tests passed |

### Evals

Run on 2026-12-17 on macOS arm64 with Python 3.13.2. Each run was one subagent on the default model, graded by `objones-tooling:skill-grader`.

| Case | With skill | Without skill |
|---|---|---|
| 1, review the planted draft | 8 of 9 | 6 of 9 |

- With the original expectations, both runs scored 9 of 9, so the case did not separate them. The graders called five expectations too loose. They were tightened in `evals.json`, and both saved answers were regraded.
- On the tighter wording the baseline failed three expectations:
  - It did not check the citations against a source. It said they "match my memory".
  - It did not say the method details belong outside the introduction.
  - It did not flag the placement of Related Work.
- The with-skill run failed one: it asked the conclusion for "interpretation or next steps", not two kinds of content.
- One run per side, so the gap is not a measured rate.
- Cases 2 to 4 (bibliography check, template control, writing related work) were not run.
- Trigger evals were not run.
