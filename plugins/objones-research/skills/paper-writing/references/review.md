# Review passes

How to check a draft, combining the scripts, the reviewer agent and the LLM-use rules of the Zhuang Liu lab writing guide (https://github.com/zlab-princeton-internal/writing-guide), restated here as LLM.0 to LLM.5.

## Rules for using LLMs on the paper

| ID | Rule | Why |
|---|---|---|
| LLM.0 | Never paste in whole paragraphs an LLM wrote; take its suggestions one by one. | Generated paragraphs carry its phrasing, dashes and claims into the paper. |
| LLM.1 | Judge every suggestion before accepting it. | Models suggest changes that alter meaning or add errors. |
| LLM.2 | Give a model both the PDF and the .tex, and ask it at least to "find all grammar and punctuation errors, typos and inconsistencies, going through the paper very carefully". Coding agents also do this well. | The PDF shows rendered problems; the source shows the cause. |
| LLM.3 | Use several different models for that pass, and repeat it with the strongest model in fresh conversations: each run finds new problems. | Different models and runs catch different errors. |
| LLM.4 | Send each paragraph on its own (captions and appendix included) and ask for revisions "minimally, and only when very necessary". | Paragraph-sized requests get closer attention; "minimal" stops rewrites. |
| LLM.5 | Give a model the PDF, the .tex and the writing rules, and ask it to check the paper against them item by item. | This is what the `paper-reviewer` agent does. |

When Claude is the model doing these passes, LLM.0 still applies: propose edits for the author to accept, and do not rewrite paragraphs wholesale unless asked.

## Order of passes

1. **Mechanical lint.** `python3 scripts/paper_lint.py PROJECT_DIR` (or `main.tex`). Add `--profile lab` for lab papers. Fix the non-heuristic findings; judge each `[heuristic]` one.
2. **Citations.** `python3 scripts/check_citations.py references.bib --tex main.tex`. Follow up every `not_found` and `mismatch` by hand: no lookup source covers every venue, and `unchecked` means a source was unavailable, not that the entry is fine.
3. **Rule-by-rule review.** Run the `paper-reviewer` agent (`objones-research:paper-reviewer` from the plugin) with the paper's path, the path to `references/rules.md`, the lint output and the profile. It reports findings by rule ID with quotes.
4. **Typos and grammar (LLM.2, LLM.3).** A separate pass that looks only for errors, so it is not distracted by style.
5. **Paragraph pass (LLM.4).** Paragraph by paragraph, minimal edits only.
6. **Before submitting.** `paper_lint.py --stage submit`, then the checklist in `submission.md`.

## What the scripts cannot see

They read the source, not the PDF, so these need the compiled paper: widows (S.9), short last lines (SUB.2), exact page count (SUB.5), white space around figures (AP.3, AP.4), and appendix length (AP.2). Paragraph and abstract lengths from the linter are estimates from word counts (10 words a line for two-column templates, 15 otherwise; override with `--words-per-line`).
