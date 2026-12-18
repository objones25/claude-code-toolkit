# Audit of documentation-expert

## 2026-12-17: risk-scoped audit with audit-skill 0.1.6

Report: `audits/documentation-expert/2026-12-17.md` in the `my-skills` repository (gitignored, local only), run folder beside it.

Coverage as the report states it: "Checked 84 of 910 items (9%): 54 confirmed, 28 wrong, 2 disputed. Independent review: stopped at the 3-round cap; 2 item(s) disputed." No scope was asked for, so it used the risk scope: what changed in 1.1, the scripts, and tool behavior that depends on versions. The other 826 items were inventoried and not checked.

How it was checked: every script ran in a throwaway copy, with the tests on Python 3.10 to 3.15, targeted mutation testing of the three scripts, and probe documents for each suspected false pass or failure. Tool claims ran on Sphinx 9.2.0, TypeScript 7.1.2, redocly 2.95.1, TSDoc 0.17.1, github-slugger 2.0.0, Go 1.27.1, staticcheck 2026.2.2 and cargo 1.94. Sources were fetched raw and every quote string-matched. Three rounds of blind review rechecked the 84 items.

1.2.0 fixes the 26 wrong items found before the review. Four came out of the review and are not fixed yet:
- I-W1-0034, I-W6-0002: `SKILL.md` and the `verify_claims.py` docstring say a verified command comes with a file as evidence; a declared entrypoint shows "declared entrypoint", and npm scripts and make targets show their names.
- I-W1-0001 (disputed): the description lists docs sites, and no reference file has guidance on docs-site tools such as MkDocs or Docusaurus. The reviewer counted the generator and Diataxis guidance as enough.
- R1-0005 (disputed): `audit-rubric.md` says the weights reflect what blocks developers; the paper has no counterpart for the getting-started or tone weights. The reviewer judged "reflect" a fair summary.

Limits of this audit:
- 826 of 910 items are unchecked, including all of `evals/` and `AUDIT.md`.
- The mutation run on `verify_claims.py` was stopped partway (about 181 of its mutants), so its test gaps are only partly measured.
- Rust and Go behavior was checked on cargo 1.94 and Go 1.27.1, not on newer releases.

## 2026-11-15: full audit with audit-skill 0.1.0

Report: `audits/documentation-expert/2026-11-15.md` in the `my-skills` repository (gitignored, local only), run folder beside it.

Coverage as the report states it: "Checked 823 of 823 items (100%): 596 confirmed, 35 wrong, 1 stale, 102 disputed, 89 could not be verified. Independent review: stopped at the 3-round cap; 102 item(s) disputed." That line overstates coverage by one: item R3-0823 (revive's `exported` rule, `evals/evals.json:33`) was reported missing in the last round and never checked, but audit-skill 0.1.0 recorded it as disputed and counted it. The true figure is 822 of 823, a partial audit. The bug is fixed in audit-skill 0.1.1.

How it was checked: 20 checking agents ran every script and command in a throwaway copy (Python 3.13 and 3.15, Rust 1.100.0, Go 1.27, Sphinx 9.2.0, staticcheck 2026.2.2, TypeScript 7.0.2, github-slugger 2.0.0), fetched each cited source raw and string-matched every quote. Fresh Sonnet reviewers rechecked every item blind over 3 rounds.

All 35 wrong items and the stale one are fixed; see CHANGELOG 1.1.

Limits of this audit:
- The web-search budget ran out partway; many owed searches went to Crossref, which returns titles only, so many "could not be verified" verdicts rest on thin searching.
- The Uddin and Robillard paper was read only as the authors' manuscript (a draft comment is still in it); the findings that rest on it are strength C.
- Two reviewers saw some auditor verdicts by accident; fresh reviewers redid those entries and agreed.
- R3-0823 (revive's `exported` rule) is unchecked.
- The 102 disputed items were not resolved; most are reviewers giving "correct, strength D" on practitioner sources where the auditors said "could not verify".
