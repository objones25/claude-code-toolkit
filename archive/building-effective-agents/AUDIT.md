# Audit, 2026-12-18 (version 1.4.0)

## Fact-check

audit-skill run of 2026-12-18, aimed at everything the 2026-12-17 run had not checked, with the scripts and tests checked again by probe and mutation. Report: `audits/building-effective-agents/2026-12-18.md` in the My_Skills repo (gitignored, local only); run folder beside it. Coverage line, verbatim: "Checked 1591 of 1605 items (99%): 1306 confirmed, 45 wrong, 14 stale, 171 disputed, 55 could not be verified. Independent review: stopped at the 3-round cap; 171 item(s) disputed."

The 14 unchecked items are lines a reviewer found uncovered in the last round. In 29 of the 171 disputes the auditor or the final reviewer called the item wrong or stale; the rest disagree on strength, on how an item was split, or on whether the audit's evidence supported a claim both sides called correct.

## How the findings were handled

Every wrong, stale, couldn't-verify, unchecked or disputed item in the skill's other files (250) got a recorded decision: 107 fixed, 90 hedged, 3 removed, 50 left unchanged with a reason. Most unchanged items are evidence-only disputes on claims both sides called correct, or advice the skill gives as its own with no factual claim. The decisions and reasons are in the run folder (`fixes/decisions-*.jsonl`); `CHANGELOG.md` 1.4.0 lists the changes. Items in this file and in `CHANGELOG.md` are handled below.

## Corrections to earlier records

The 1.3.0 records in this file and in `CHANGELOG.md` were written on 2026-12-18 and not released before 1.4.0, so their errors are corrected in place: the 13 disputed items (I-F1-HIS1-006), example 07 (I-F1-HIS1-005), the audit's scope (I-N-0001), "every survivor the audit named is now killed" (I-F1-HIS2-005), "most remaining survivors only change printed text" (I-N-0022), and `testing.md`'s coverage claim (I-C-0248).

Records of 1.2 and earlier are left as written. The audit found these statements in them wrong:

- 2026-12-04 audit: of the "1,401 items outside the reading-list scope", 1,398 were out of scope and 3 in scope but unchecked (I-W1-0174). Of the six disputed items left unchanged, five are eval-case items and one, I-FX-0024, is a `multi-agent.md` claim (I-R1-N042). The refused installs affected eval case 21 only; cases 22 and 23 rest on papers (I-W1-0175, disputed).
- 2026-11-16 audit: not all 12 of the 16 disputes "needed no change"; I-W3-0177, I-W3-0229 and I-G1-0018 led to changes (I-W1-0181, I-R1-N043).
- 2026-11-02 audit: two arXiv rows in `sources.md` (tau-bench, Codex) recorded no read mode (I-F1-HIS1-007).
- 1.1 changelog: the 12 `TestReliability` tests in the first row of its scripts table came with no code change and did not fail first (I-R1-N054). Its `reliability.py` mutation score of 72/84 does not reproduce: `mutate_check.py` gives 80/92 (87%) on the 1.1 commit, with the same 12 survivors (I-W1-0231).
- 1.2 changelog: OpenAI Agents SDK input guardrails run only for the first agent by default; `RunConfig.run_handoff_input_guardrails` changes that (I-W1-0221).
- 20 records of earlier eval runs, eval comparisons and edits could not be verified, because no log of them ships with the skill.

## Not verified

- The 14 unchecked lines, and the 121 disputes where neither side called the item wrong or stale.
- No live API, Docker or real-model runs: Inspect ran against `mockllm`, and the `AnthropicModel` adapter is still untested against the API.
- Some figures kept in `sources.md` (the Fan et al. and Terminal-Bench gaps, the HAL SeeAct and Browser-Use pair) rest on the audit's reading and were not reread during the fixes.
- The independent review of the fixes (`CHANGELOG.md` 1.4.0) sampled the code, the package defaults and three papers; the rest of the changed claims were not reviewed a second time. Evals were not rerun.

## Mechanical checks, 2026-12-19

- Before: `check_skill.py --strict` 0 errors, 0 warnings; tests 100 passed, 1 skipped on 2026-12-19 on macOS arm64 with Python 3.13.2 (inspect-ai not installed).
- After: see `CHANGELOG.md` 1.4.0.

# Audit, 2026-12-17 (version 1.3.0)

## Fact-check

audit-skill run of 2026-12-17, risk scope aimed at what earlier audits had not checked: every script, `tests/test_scripts.py` and its fixtures (not `tests/test_skill_integrity.py`), the framework table in `frameworks.md`, and `testing.md`. Report: `audits/building-effective-agents/2026-12-17.md` in the My_Skills repo (gitignored, local only); run folder beside it, including the probe scripts and `suggestions.jsonl` (8 suggestions). Coverage line, verbatim: "Checked 144 of 1215 items (12%): 114 confirmed, 4 wrong, 11 stale, 15 disputed. Independent review: stopped at the 3-round cap; 15 item(s) disputed."

Of the 15 disputed items, 13 were ones both the auditor and the reviewer called wrong (script bugs and test gaps); 12 stayed open because the reviewers filed their reproductions as problems, and I-C-0415 because its reviewer judged that the quoted hooks-table row did not support the claim. All 13 are fixed in 1.3.0. The two real disagreements: I-C-0097 (auditor wrong, reviewer correct) is fixed regardless, since the camelCase bug and the 10-tool threshold were reproduced; I-C-0249 (auditor correct, reviewer wrong) needed no text change, and the missing budget test it pointed to was added. Every wrong and stale item, and R3-1215 (added at the review cap, unchecked by the audit, reproduced here), is fixed (`CHANGELOG.md`, by item id).

## Independent review of the fixes

A fresh agent that wrote none of the fixes probed them in a copy, including a crash-at-every-event resume fuzz. It found that resume still broke the "every call answered once, nothing run twice" invariant when a turn was cut off around a `finish` call, that the new signature check crashed on builtins, and four budget edge cases. Each was confirmed with a failing test and fixed; the fuzz is now `test_resume_from_every_crash_point_keeps_the_invariants`, which fails on the 1.2.1 `agent_loop.py`. Not fixed: `fields=[]` keeps all fields (unchanged behaviour). The reworked fixes were not reviewed a second time.

## Not verified

- The 1,071 items the audit did not check: `SKILL.md`, the examples (example 07's version labels were updated in 1.3.0 but not checked by the audit), the evals, `sources.md` prose, and most reference text.
- The `AnthropicModel` adapter against the live API (the claim that an unanswered tool_use is rejected is from the API's documented rule, not a call).
- API names for openai-agents, langgraph and agent-framework on their 2026-12-18 releases beyond the names re-imported that day (`sources.md` lists which).
- Evals were not rerun.

## Mechanical checks, 2026-12-18

- Before: `check_skill.py` 0 errors, 0 warnings (2026-12-18); tests 59 passed, 0 skipped (audit workspace, 2026-12-17, macOS arm64, Python 3.13.2, inspect-ai 0.3.298).
- After: see `CHANGELOG.md` 1.3.0.

# Audit, 2026-12-04 (version 1.2)

## Fact-check

audit-skill run of 2026-12-04, scoped to the claims a reading list of 100 sources (Dec 2, 2026) bears on. Report: `audits/building-effective-agents/2026-12-04.md` in the My_Skills repo (gitignored, local only); run folder beside it, including `suggestions.jsonl` (27 suggestions). Coverage line, verbatim: "Checked 73 of 1474 items (5%): 60 confirmed, 1 wrong, 12 disputed. Independent review: stopped at the 3-round cap; 12 item(s) disputed."

The wrong item, the out-of-date MCP status and five unsourced claims were fixed in 1.2 (`CHANGELOG.md`). Yang and Shi (reading list #65) was added.

## Not verified

- The 1,401 items outside the reading-list scope, including every script and test, `frameworks.md`, `tools.md`, `production.md` and `testing.md`.
- Eval cases 21-23: installing `openai-agents` and `pydantic-ai-harness` into the audit workspace was refused, so they were checked against fetched docs and the GitHub API only.
- Disputed items left unchanged: I-FX-0014, I-FX-0020, I-FX-0021, I-FX-0024, I-FX-0029, I-FX-0030 (eval-case expectations and dates; the disputes are about the audit's evidence or splitting, not a contradiction).
- No independent review of the 1.2 changes themselves; evals not rerun.

## Mechanical checks, 2026-12-04

- Before: `check_skill.py` 0 errors, 0 warnings; tests 58 passed, 0 skipped (macOS arm64, Python 3.13.2, inspect-ai 0.3.291).
- After (2026-12-04, macOS arm64, Python 3.13.2): `check_skill.py --strict` 0 errors, 0 warnings; tests 59 passed, 0 skipped; `package_skill.py` tests passed in the unpacked copy.

# Audit, 2026-11-16 (version 1.1)

## Fact-check

audit-skill run of 2026-11-15, risk scope. Report: `audits/building-effective-agents/2026-11-15.md` in the My_Skills repo (gitignored, local only); run folder beside it. Coverage line, verbatim: "Checked 454 of 1208 items (38%): 374 confirmed, 30 wrong, 19 stale, 16 disputed, 15 could not be verified. Independent review: stopped at the 3-round cap; 16 item(s) disputed."

Every wrong and stale item was fixed on 2026-11-16 (`CHANGELOG.md`, by item id). Of the 16 disputed items, 12 disagreed only on how an item was split or quoted and needed no change; the four verdict disputes were handled as follows:

- I-W3-0124 (Building effective agents modified date): row updated to the date the page shows now.
- I-W3-0346 (MAST "every framework"): replaced with what the text states (21.3% share; two models compared).
- I-F2-0004 (LangChain 1.4.8 pin): updated to 1.5.0.
- I-F2-0023 (Tool Search 85%): reworded to what the post measures.

## Not verified

- The 754 items the audit did not check: most recommendations and reference prose, `evals/evals.json`, `scripts/cache_prefix_check.py`, `scripts/triage_transcripts.py`, and the tests beyond running them and mutation-testing `reliability.py`. Nothing here vouches for them.
- The 16 claims the audit's reviewers found missing from its inventory (added, not checked).
- Framework API names in `frameworks.md` other than the loop-cap defaults, on the 2026-11-16 versions.
- Evals were run once per case on 2026-11-16 (results in `CHANGELOG.md`); a single run per case does not establish an improvement.
- No independent review of the 1.1 changes themselves.

## Mechanical checks, 2026-11-16

- `check_skill.py` before the changes: 2 errors (evals schema, `.DS_Store`), 4 warnings (no CHANGELOG, no trigger evals, no test-command, no Extend section). After: see `CHANGELOG.md`.
- Tests before: 42 passed, 0 skipped (pytest 9.2.0, inspect-ai 0.3.290, macOS arm64, Python 3.13.2).

# Audit, 2026-11-02

Previous version: 2026-10-18 (SKILL.md, 8 reference files, 9 evals; no scripts, examples, or tests).

## Gaps found

- No coverage of long-term memory (cross-session state, stale facts, memory stores).
- No framework comparison; frameworks were discussed only as a risk.
- MCP guidance was six bullets inside tools.md; no MCP security (tool poisoning, spec-named attacks) or registry status.
- Context compaction advice predated the 2025-2026 controlled comparisons (masking vs summarization, summary detail loss).
- Multi-agent section lacked equal-budget comparisons and the MAST failure taxonomy.
- Security section lacked adaptive-attack results and structural defenses (CaMeL, design patterns).
- Evals had no benchmark-validity material and no concrete tooling; no deterministic testing guidance for harness code.
- No runnable scripts, worked examples, or tests.

## Corrections to existing text

- MCP multi round-trip requests: elicitation still exists in 2026-07-28 but travels inside `inputRequests`; what was replaced is the server-to-client request. Rewritten in references/mcp.md.
- Em dashes removed throughout for house style.

## Added

- references: memory.md, frameworks.md, mcp.md, testing.md; new sections in context, evals, multi-agent, security, production, verification, tools; 40 new sources with how each was checked.
- scripts: agent_loop, tool_budget, tool_lint, rule_of_two_audit, triage_transcripts, reliability, cache_prefix_check, inspect_eval_template.
- examples: seven worked diagnoses using real script output. [Corrected 2026-11-16: only examples 01-04 show script output; 05-07 are reasoning only (audit I-W1-0092).]
- tests: 33 script tests and 7 skill-integrity tests (links resolve, every cited arXiv id is in sources.md, evals well formed). [Count as of 2026-11-02; later commits added more, see `CHANGELOG.md` for the current result.]
- evals: 11 new A/B prompts (ids 10-20).

## How sources were checked

Papers via Firecrawl's paper tools (abstract or full-text passages, marked per row). Framework versions via the PyPI JSON API; APIs via Context7 docs; some defaults read from released wheels. Inspect AI 0.3.287 (latest on 2026-11-02; 0.3.290 by 2026-11-14) was installed, its signatures read with Python's `inspect` module, and the template run end to end against `mockllm`. MCP spec, security page, and registry fetched directly.

## Not verified

- Native OpenTelemetry export in OpenAI Agents SDK, LangGraph, and CrewAI.
- Long-term memory primitives in OpenAI Agents SDK, Pydantic AI, smolagents (none found). [Wrong, corrected 2026-11-16: openai-agents 0.24.0 has `agents.sandbox.capabilities.Memory`, and the separate `pydantic-ai-harness` has a `memory` capability (audit I-W1-0099, I-G1-0003).]
- Beta-header requirements for Claude tool search and programmatic tool calling (docs pages don't mention one). [Too broad: the Agent SDK tool-search page mentions a required beta header for earlier models on Google Cloud's Agent Platform (audit I-F1-0024).]
