# Writing rules

These rules restate the Zhuang Liu lab writing guide (https://github.com/zlab-princeton-internal/writing-guide) in this skill's own words. The guide has no license, so its text is not copied here. Read the original when the exact wording matters, and check it for rules added since 2026-12-17.

Rule IDs follow the guide, with two changes: its code-release rules (also numbered C.x there) are CR.x here, and its LLM-use rules (numbered G.x there) are LLM.x here. Rules that only fit the lab's own setup are in `lab-conventions.md`.

The **Check** column says who checks the rule:

- `lint`: `scripts/paper_lint.py` checks it mechanically.
- `lint (h)`: the linter guesses, and a person or the reviewer agent must confirm.
- `review`: needs judgement. The `paper-reviewer` agent checks it.
- `process`: a step to do, not a property of the text.

## Contents

- Focus
- Structure and flow
- Citations and related work
- Language and tone
- Numbers
- Terms and consistency
- Project hygiene
- Appendix
- Figures and tables

## Focus

The principle behind every other rule: the paper is for its readers, so make each point as easy to take in as possible.

| ID | Rule | Why | Check |
|---|---|---|---|
| G.1 | Avoid jargon and new terms unless no existing word works. Strong papers usually coin at most one name. | Every new term is something the reader must decode each time it appears. | review |
| G.2 | State the main contributions explicitly, in two or three sentences, in the abstract and the introduction, and restate them in other sections. A bullet list of contributions is optional. | Readers should never have to infer what the paper claims. | review |
| G.3 | Most experiments should be evidence for the main claims: several datasets or settings, and every baseline a reviewer would expect. Side findings go elsewhere. | Experiments that do not support the claims dilute them. | review |
| G.4 | Do not overclaim. Add the conditions under which a result holds; when unsure, claim less. | A smaller, true claim is worth more than an exaggerated one. | review |
| G.5 | The section holding the main contribution (method, benchmark construction or analysis) must be long and detailed enough. | It is the reason the paper exists. | review |

## Structure and flow

| ID | Rule | Why | Check |
|---|---|---|---|
| S.1 | Put related work just before the conclusion, not right after the introduction, unless readers cannot follow the method without it. Short background usually fits in the introduction. | Keeps the motivation flowing straight from the introduction into the method. | lint (h) |
| S.2 | Paragraphs of 5 to 8 lines, 9 at most, excluding citations. One point per paragraph, summarizable in one short sentence. Merge paragraphs under 3 lines. | Long paragraphs hide their point; very short ones fragment the argument. | lint (h): estimated from word count |
| S.3 | Abstract of at most 15 to 17 lines in single-column format. | A short abstract gets read. | lint (h) |
| S.4 | Section and subsection titles of 1 to 4 words. No `\subsubsection`. Put a summary sentence at the start of the text, optionally in bold, not in the title. | Short titles scan; deep nesting fragments the paper. | lint |
| S.5 | Do not compress the paper to fit the page limit until the last day. Keep it uncrowded until then. | Early squeezing makes the draft hard to read and to edit. | process |
| S.6 | Keep method details (data versions, tools, hyperparameters) out of the introduction. If a phrase needs context the reader has not had yet, move it later. | The introduction is for the problem, motivation and contribution. | review |
| S.7 | Prefer specific, engaging section titles over generic labels; a question works well for analysis sections ("Where is the signal?" rather than "Interpretability"). | Generic titles say nothing and are forgotten. | review |
| S.8 | The conclusion must add interpretation, implications or next steps beyond the abstract. "Conclusion and Discussion" invites this. | A conclusion that repeats the abstract wastes space. | review |
| S.9 | No single line of a section spilling onto the next page. | It looks careless. | process: needs the PDF |
| S.10 | Include examples where the method fails, in the appendix if the main text has no room. This matters most for vision-language, visual question answering and generation papers. | Papers that show only successes are trusted less. | review |
| S.11 | No section with exactly one subsection: merge it or add another. | A lone subsection adds a level with nothing to separate. | lint |

## Citations and related work

| ID | Rule | Why | Check |
|---|---|---|---|
| C.1 | Cite precisely: each citation must support the sentence and be the most relevant work. Use `\citet` when the citation is part of the sentence ("\citet{x} show"), `\citep` otherwise; if deleting the citation leaves a grammatical sentence, it is `\citep`. List several citations in time order. | Wrong citation commands produce ungrammatical text; order helps readers trace the history. | lint (h) for `\citep` as subject; lint for time order (needs the .bib); review for relevance |
| C.2 | In related work, use `\paragraph{}` for topic titles, not subsections. | Keeps related work compact. | lint |
| C.3 | Keep citation density even: not too many or too few, and not crowded in one place and missing in another. | Uneven citing suggests uneven reading. | review |
| C.6 | Put a space (or `~`) between the text and every citation. | Missing spaces are easy to overlook. | lint |
| C.7 | Related work of 2 to 3 solid paragraphs (6 to 8 lines each), 4 at most. | Long related work buries the contribution. | review |
| C.8 | Set paragraph spacing so paragraphs are neither cramped nor far apart. | Layout affects readability. | process |
| C.9 | Use one capitalization style for all bold or `\paragraph{}` titles. | Mixed styles look careless. | lint |
| C.11 | No duplicate references, including the same paper under two keys (an arXiv and a venue version, for example). | Duplicates happen more often than authors expect. | lint |
| C.12 | Make sure each citation points to the intended paper; different papers can share a method name. | A wrong target misattributes credit. | review; `check_citations.py` confirms title and authors |
| C.13 | Every reference must exist, with correct title, authors and year. Never trust an LLM-generated BibTeX entry without checking it. | A fabricated or wrong reference badly damages credibility. | lint for missing fields; `check_citations.py` for existence |

C.4, C.5 and C.10 are lab conventions: see `lab-conventions.md`.

## Language and tone

| ID | Rule | Why | Check |
|---|---|---|---|
| L.1 | Cut every word that carries no meaning ("X is a method that does" becomes "X does"). | Shorter text is read faster. | review |
| L.2 | Avoid words that sound machine-generated or clichéd; use plain, specific words. | They signal filler and lower trust. | lint (h): fixed word list |
| L.3 | Mix long and short sentences. Do not chain clauses with "which", "that", "and" or trailing "-ing" phrases ("..., highlighting"); start a new sentence instead. | Long chained sentences are hard to parse. | lint (h): sentences over 50 words and "-ing" tails |
| L.4 | Use the simple present tense consistently within a section; related work may use the past. | Tense shifts confuse the timeline. | review |
| L.5 | Do not call your own work novel, critical, great or similar; "new" or "comprehensive" are fine where true. | Self-praise does not persuade reviewers. | lint (h): only in sentences with "we", "our" or "this paper" |
| L.6 | Bold and capitalize only when needed; usually no capital after a colon or dash. | Extra capitals look messy. | lint (h): common sentence openers after a colon |
| L.7 | No contractions ("is not", not "isn't"). | Formal register. | lint |
| L.9 | At most a couple of dashes in the whole paper; remove dashes an AI tool adds. | Dash-heavy prose reads as machine-written. | lint |
| L.10 | Never write that something is "commonly assumed" or "widely believed" without a citation; otherwise rephrase. | A reviewer will ask: believed by whom? | lint |

L.8 (Grammarly) is a lab convention.

## Numbers

| ID | Rule | Why | Check |
|---|---|---|---|
| N.1 | Report results at sensible precision: 81.2%, not 81.23%. | Extra digits imply precision the experiment does not have. | lint (h): percentages with two or more decimals |
| N.2 | Write numbers either in math mode (`$82.8$`) or as plain text (82.8), consistently. | Mixed formats look different in print. | lint (h): decimals only |

## Terms and consistency

| ID | Rule | Why | Check |
|---|---|---|---|
| T.1 | Spell out every abbreviation at first use, unless it names a specific cited work. | Readers may not know it. | lint (h): misses lower-case abbreviations; skips names with digits or hyphens (GPT-4, R-CNN) |
| T.2 | Write "i.e." and "e.g." correctly. | Common typo. | lint |
| T.3 | Be consistent: "e.g." always italic or never; one kind of dash; one spelling for each name (not "GPT-5-thinking" in one place and "GPT-5 (thinking)" in another). | Inconsistency reads as carelessness. | lint for italic "e.g."; review for names |

## Project hygiene

| ID | Rule | Why | Check |
|---|---|---|---|
| P.3 | Keep the paper in one .tex file, not one file per section, and delete unused .tex files. | Search across the whole paper works, and collaborators know which file to edit. | lint (h) |
| P.4 | Define LaTeX commands for the method name and its short form. | The name may change late. | review |
| P.5 | Exactly one .tex file in the project root, named `main.tex`; keep other versions out of the shared project. | Nobody edits the wrong file. | lint (folder mode) |
| P.6 | Remove outdated figures, unused .bib files, old submissions and rebuttal files before sharing or submitting. | A clean project avoids mistakes. | process |

P.1 (plot template) and P.2 (Overleaf and Dropbox) are lab conventions.

## Appendix

| ID | Rule | Why | Check |
|---|---|---|---|
| AP.1 | The appendix follows every rule above. | Reviewers read it too. | every check runs on the appendix, under its own ID |
| AP.2 | Add a table of contents when the appendix exceeds 5 pages. | Long appendices need navigation. | review: needs page count |
| AP.3 | No page holding one small figure and empty space. | Wastes space and looks unfinished. | process: needs the PDF |
| AP.4 | No excess white space around figures. | Same reason. | process: needs the PDF |
| AP.5 | One paragraph-heading style throughout (`\paragraph{}` run-in, or a bold heading on its own line). | Consistency. | lint: flags `\paragraph{}` mixed with `\textbf{}` lead-ins |
| AP.6 | Appendix paragraphs may be shorter than main-text ones but should not all be 1 to 3 lines. | Fragments read like notes. | reported as S.2 |
| AP.7 | Consider `\newpage` at appendix section breaks so a moved figure does not shift every later page, unless it leaves a page more than half empty. | Isolates layout changes. | process |

## Figures and tables

The guide puts these in a separate figure guide (https://github.com/zlab-princeton-internal/figure-guide), which this skill does not restate. Two rules from the submission list apply here: SUB.3 (each figure or table sits next to the text that describes it) and SUB.4 (no appendix section that is only a figure or table). The linter checks SUB.4.
