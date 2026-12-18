# Audit of paper-writing

Date: 2026-12-17. Reviewer: a fresh Claude subagent that wrote none of this skill, given the skill folder, the hook and the original guide, and asked to break the skill's claims without network access. Every finding below was checked by its author before fixing: each "fixed" row has a test that failed first.

## Errors found

| Claim or behaviour | Evidence | Fix |
|---|---|---|
| L.9 counts every dash | A spaced ` -- ` was skipped as a masking leftover | Fixed: a `--` is skipped only between two commands (`\ref{a}--\ref{b}`). Test `test_spaced_double_hyphen_counts_as_a_dash` |
| L.7 catches contractions | Curly apostrophes (`don’t`) were missed | Fixed. `test_curly_apostrophe_contractions` |
| L.7 checks prose only | `\verb|don't|` and `\texttt{isn't}` were flagged | Fixed: both are masked. `test_code_is_not_checked_for_contractions` |
| L.5 targets self-praise | "novel views", "critical batch size" were flagged | Fixed with a list of terms of art. `test_novel_views_and_critical_batch_size_are_terms_not_praise` |
| S.4 and S.11 see every heading | Headings with three or more brace levels were skipped | Fixed: balanced-brace parsing. `test_heading_with_deeply_nested_braces_is_checked` |
| `\input` handling | A file input twice was reported twice; included files were shown by resolved absolute path | Fixed: each file once, paths relative to the main file. `test_file_included_twice_is_reported_once` |
| `check_citations.py` author check | "van Gool, Luc" vs "Luc Van Gool", `M{\"u}ller` vs "Müller", "Jr." suffixes gave false mismatches | Fixed: `same_surname` strips accents and suffixes and compares the last word. `test_same_surname_across_spellings` |
| `check_citations.py` year check | Compared only the top candidate, so an old arXiv preprint beat the venue version | Fixed: any matching version with the year passes. `test_year_passes_when_any_matching_version_has_it` |
| `check_citations.py` title match | A title without its subtitle gave `not_found` | Fixed: a 4+ word prefix match counts. `test_title_without_its_subtitle_still_matches` |
| arXiv ID detection | `\d{4}\.\d{4,5}` matched inside a DOI | Fixed: only `eprint`, `arXiv:` or arxiv.org URLs. `test_arxiv_id_is_not_read_out_of_a_doi` |
| `--max-entries` | Truncated silently and could exit 0 | Fixed: warns and exits 2. `test_truncation_by_max_entries_is_not_a_pass`; the earlier `test_max_entries_bounds_the_run` expected exit 0 and now expects 2 |
| `--keys` narrows the set | It is a union with `--tex` | Help text corrected |
| Hook profile | `Lab` was rejected while `PAPER_LINT_HOOK` was case-insensitive | Fixed. `test_profile_name_is_case_insensitive` |
| Hook on an include file | Counts such as dashes cover only that file | Documented in `hooks/README.md` |
| "about 5 s an entry" | Pauses sum to 4.6 s at most | Reworded to "up to about 5 s" |
| `sources.md` points to IDs in `AUDIT.md` | `AUDIT.md` was still a template | IDs are below |
| S.10 in `rules.md` | 12 words matched the guide verbatim | Reworded |

Found by the author after the review: an acknowledgments exemption added for S.2 skipped every paragraph after a run-in `\paragraph{Acknowledgements}` until the next heading (the Transformer paper's S.2 findings fell from 45 to 12). Fixed; `test_text_after_an_acknowledgments_paragraph_is_still_checked`.

## Kept as they are, with reasons

| Finding | Reason |
|---|---|
| P.3 and P.5 run in the core profile, though the guide ties them to Overleaf | The guide states both as rules for every paper. P.3 is marked heuristic, and P.5 runs only in folder mode |
| C.5 and C.10 are lab-only | They depend on the lab's reference paper and field; the user chose to keep lab conventions separate |
| The `\hypersetup`, `\UrlBreaks` and comment-macro lines in `lab-conventions.md` and the template match the guide's LaTeX | Short functional configuration with no other way to write it. Raised with the user |
| L.10 quotes "commonly assumed" and "widely believed" | They are the trigger phrases the rule is about |
| A malformed hook input gives a traceback | A visible error is preferable to a silent exit; the hook never blocks |
| Eval 2 depends on live services | Its expectations accept `unchecked` and forbid calling an entry fake |

## How things were checked

- Unit tests: `uv run --isolated --no-project --with pytest python -m pytest tests` in the skill folder, the hook tests, and the repo tests.
- Real papers: `paper_lint.py` on the arXiv LaTeX sources of 12 papers, 2201.03545, 2403.08632, 2503.10622, 1512.03385, 1706.03762, 2010.11929, 2111.06377, 2006.11239, 2106.09685, 2103.00020, 1810.04805, 2203.15556, reading the flagged lines rule by rule. 17 false-positive patterns were fixed, each with a regression test. Findings went from 1,266 to 1,016. S.2 (paragraph length) is 405 of them; most flagged paragraphs are long by the guide's measure, but the words-per-line estimate was not compared with compiled PDFs.
- Live lookups: `check_citations.py` on the template bibliography (all 7 verified), on an invented entry (`not_found` with arXiv and Crossref), on a wrong first author (`mismatch`), and on an arXiv entry with a venue version (reported).
- Fidelity and copying: the reviewer compared every reference file with the guide rule by rule and scanned for shared 6-word sequences.

## Not verified

- The linter's line estimates (10 or 15 words a line) against compiled PDFs.
- `check_citations.py` coverage for venues with neither a DOI nor an arXiv version.
- Whether the AI-word list (L.2) matches what readers perceive as machine-written; it is this skill's choice, not the guide's.
- The hook inside a live Claude Code session (its tests run it as a subprocess with the hook input format).
- Output-quality evals: see `CHANGELOG.md`.
