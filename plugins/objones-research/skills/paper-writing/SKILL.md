---
name: paper-writing
description: "Write, revise and check research papers in LaTeX to the Zhuang Liu lab's writing guide: contributions, structure, citations, wording, numbers, submission and arXiv. Use when drafting or editing a paper, abstract, introduction, related work or conclusion, reviewing a draft, fixing \\citet and \\citep or a .bib, checking for fake references, or preparing to submit. Not for figure design, slides or posters, grant proposals, or LaTeX in course handouts."
license: Apache-2.0
metadata:
  version: 0.1.0
  test-command: "uv run --isolated --no-project --with pytest python -m pytest tests"
---

# Paper writing

Help write a research paper that its readers can take in with the least effort. That principle, from the Zhuang Liu lab writing guide (https://github.com/zlab-princeton-internal/writing-guide), settles close calls: when two phrasings are both correct, pick the one a reader decodes faster.

This skill restates the guide in its own words (the guide has no license). Read the original at the URL above when the exact wording matters, or to look for rules added after 2026-12-17.

## Rules that matter most

These cause the worst reviews when broken. Full list with IDs and reasons: `references/rules.md`.

- **State the contribution in two or three sentences** in the abstract and the introduction, and restate it elsewhere (G.2). A reader who skims should still find it.
- **Do not overclaim** (G.4). Add the conditions a result holds under. A smaller true claim beats an inflated one.
- **Make most experiments evidence for the main claim** (G.3): several settings and every expected baseline.
- **Never add a reference you have not confirmed exists** (C.13), and never trust a BibTeX entry an LLM wrote, including one you wrote. Run `scripts/check_citations.py`.
- **Propose edits; do not rewrite whole paragraphs** unless asked (LLM.0). The authors take suggestions one at a time.
- **Keep the paper plain**: no contractions, at most a couple of dashes, no self-praise ("novel"), no AI-sounding words, abbreviations spelled out at first use.

## Workflow

1. **Find out what stage the paper is at and whose conventions apply.** Drafting, revising, or about to submit? Ask whether the author follows the lab's house style (`references/lab-conventions.md`); if not, use the core rules only.
   *Done when:* you know the stage and the profile (`core` or `lab`).
2. **When drafting, start from the template's structure.** Copy `assets/templates/main.tex` and `references.bib` if the author has no project yet. Otherwise follow its order: introduction, method, experiments, related work, then "Conclusion and Discussion". Write the contribution sentences first.
   *Done when:* the contribution is stated in two or three sentences the author agrees with.
3. **Run the linter.**
   ```bash
   python3 scripts/paper_lint.py PAPER_DIR_OR_MAIN_TEX [--profile lab] [--stage submit]
   ```
   It follows `\input` files and reads the `\bibliography` files. Exit 0 means no findings, 1 findings, 2 could not check. Fix the plain findings; judge each `[heuristic]` one rather than obeying it.
   *Done when:* every finding is fixed or has a stated reason to keep it.
4. **Check the references.**
   ```bash
   python3 scripts/check_citations.py references.bib --tex main.tex
   ```
   It needs network access to Semantic Scholar, arXiv and Crossref and pauses between calls (up to about 5 s an entry). Report every `not_found` and `mismatch` to the user; `unchecked` means a source was down, not that the entry is fine.
   *Done when:* each cited entry is verified, or the user knows which ones are not.
5. **Review the rules that need judgement.** Run the `paper-reviewer` agent (`objones-research:paper-reviewer` from the plugin; otherwise give a fresh subagent the text of `agents/paper-reviewer.md`). Pass it the main .tex path, the path to `references/rules.md`, the lint output, and the profile. Check its findings against the text before passing them on, because reviewers are sometimes wrong.
   *Done when:* each finding you report quotes the paper.
6. **Before submitting**, run the linter with `--stage submit` and go through `references/submission.md`.
   *Done when:* the checklist items that need a human (page count, abstract on the submission site) are listed for the author.

When the plugin is installed, a hook runs the linter after each edit to a paper's .tex or .bib file and reports findings. It skips .tex files with no abstract nearby. `PAPER_LINT_HOOK=off` switches it off; `PAPER_LINT_PROFILE=lab` adds the lab conventions.

## Reference files

| Read | When |
|---|---|
| `references/rules.md` | Writing or reviewing any part of a paper; looking up a rule ID from the linter |
| `references/lab-conventions.md` | The author follows the Zhuang Liu lab's style, or asks for its BibTeX format, colours or LaTeX setup |
| `references/submission.md` | Preparing a conference submission, an arXiv upload, a code release or announcements |
| `references/review.md` | Planning review passes, using LLMs on the paper, or reading what the scripts cannot check |
| `examples/README.md` | Seeing before-and-after rewrites for common rules |
| `assets/templates/main.tex` | Starting a new paper; seeing every rule applied at once |
| `agents/paper-reviewer.md` | Running the judgement review |

## Scripts

| Script | Does | Exit codes |
|---|---|---|
| `scripts/paper_lint.py` | Mechanical and heuristic checks for 33 rule IDs on .tex and .bib, with file and line | 0 clean, 1 findings, 2 could not check |
| `scripts/check_citations.py` | Looks up .bib entries online; flags missing papers, wrong first authors or years, and arXiv entries with a published version | 0 all verified, 1 problems found, 2 some entries could not be checked |

Both use only the Python standard library.

## Limits

- The scripts read LaTeX source, not the PDF. Widows, short last lines, page count and white space need the compiled paper (`references/review.md`).
- Paragraph and abstract lengths are estimates from word counts. Pass `--words-per-line` for an unusual template.
- `check_citations.py` cannot prove a reference is fake: `not_found` means no source has it. Venues without DOIs or arXiv versions can be missed.
- Figures and tables follow the lab's separate figure guide (https://github.com/zlab-princeton-internal/figure-guide), which this skill does not cover.

## Extend this skill

1. A new rule from the guide: add it to `references/rules.md` (or `lab-conventions.md`) with its ID, reason and check. If a script can check it, add a failing test to `tests/test_paper_lint.py` first, including a clean twin it must pass, then run the linter on real arXiv sources to look for false positives (see `AUDIT.md`).
2. A false positive: add the text as a test that must not raise the rule, then fix the check.
3. A new lookup source for citations: add a parser with a fixture test in `tests/test_check_citations.py`, add its host to `ALLOWED_HOSTS`, and add it to `SOURCES`.
4. A changed rule count: update the count in the Scripts table; `tests/test_skill_structure.py` compares it with the linter.
5. After any change: run the test command, `check_skill.py --strict`, and add a `CHANGELOG.md` entry.

## Reporting

Lead with what blocks submission: unverified references, overclaims, a missing contribution statement. Then give the lint findings by rule ID, grouped, with counts. Say which checks did not run (no network, no PDF) and which findings are heuristic.
