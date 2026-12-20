# Changelog

## 1.4.0, 2026-12-19: fixes from the 2026-12-18 audit

Every change answers a finding of the 2026-12-18 audit-skill run (see `AUDIT.md`). Coverage line, verbatim: "Checked 1591 of 1605 items (99%): 1306 confirmed, 45 wrong, 14 stale, 171 disputed, 55 could not be verified. Independent review: stopped at the 3-round cap; 171 item(s) disputed."

### Scripts (each test watched failing on the 1.3.0 scripts)

| Item | Problem | Fix | Test |
|---|---|---|---|
| I-W5-0005 | Error results skipped the token budget: a bad-arguments error embedding the schema came back at 60,189 characters with `max_result_tokens=50` | `agent_loop.py` budgets error text too. A tool with `max_result_tokens=0` now raises `ValueError` from the run instead of being reported to the model as a tool error | `test_error_results_are_budgeted_too` |
| I-W5-0001 | The docstring said every control that must not fail is in code, but the evidence check on "done" only runs with `verify=` | Docstring says the check is opt-in; the default is unchanged | `test_default_agent_does_not_verify_done` |
| I-W5-0049 | Scripts had a shebang but were not executable | Mode set to 755 on every script with a shebang | `test_scripts_with_a_shebang_are_executable` |
| I-W5-0072 | `tool_lint` missed "Do not call", "Never use", "should not be used", "Avoid" and a curly apostrophe as when-not-to-use phrases | Phrases added ("avoid" only as "avoid using/calling/this/it", so "use it to avoid duplicates" is not a boundary); the docstring says detection is a fixed phrase list | `test_boundary_phrases_count_as_saying_when_not_to_use`, `test_avoid_alone_is_not_a_boundary` |
| Audit suggestion | The Inspect template scored "Order A100 has NOT shipped." as correct | `answer_correct()` matches whole words and rejects a status within two words after a negation ("not yet", "won't be", "no longer"); "not found" also accepts "wasn't found", "can't find", "does not exist" and "no such order". A negation elsewhere in the sentence is still not detected | `test_inspect_scorer_answer_matching` |
| I-W1-0086 | `--smoke` downloaded a tokenizer file on a cold cache, so it was not offline | The mock outputs carry fixed usage, so `mockllm` never calls tiktoken | `test_inspect_template_smoke` (passes with `tiktoken.get_encoding` made to raise) |

### Tests that passed whatever the code did

- `test_accepts_openai_and_mcp_shapes` asserted nothing about the MCP tool; with `inputSchema` support removed, all tests passed (I-F1-SCR3-001). It now checks a finding on the MCP tool.
- The approval test checked only the word "approval"; it now checks the denial wording and that the gated tool never ran (I-C-0252). The bad-arguments test checked only the word "Schema"; it now checks the schema JSON, the tool name and that no traceback appears (I-C-0253). Removing `budget_text` from the loop now fails a test (I-C-0248).
- The arXiv integrity test matched only `arXiv NNNN.NNNNN` in `references/` (I-W1-0090). It now matches `arXiv:ID`, arxiv.org links and case variants, and also scans `SKILL.md` and the examples; near-miss strings are tested not to match.

### Documents

- Wrong and stale claims corrected so they say what their source says, with its conditions: attack-success figures with their model and benchmark (I-W3-0059, I-C-0283, I-C-0285, I-C-0286), the SWE-Bench-only gap (I-W3-0197), the HAL 9x figure as a scaffold comparison (I-F1-SRC4-001), "largely removed" for Opus 4.5 (I-C-0143), the ACON latency with its Qwen3-14B setup (I-C-0162), guardrails "by default" (I-W1-0221), the MAST figures from v3 (I-C-0053, I-W2-0211), poka-yoke making mistakes "harder" (I-R1-N028), the tool-call record not showing an injection (I-C-0321), OpenAI Sessions not being long-term memory (I-R1-0002), the OpenAI Agents SDK being provider-agnostic (I-C-0062), Claude Code saving over-limit MCP output to a file, tool results that "can dominate" context (I-W1-0111), vendors as half of the sources (I-W3-0005), and the April postmortem's tested-and-evaluated change (I-W1-0060).
- Versions moved to PyPI's latest on 2026-12-19 (crewai 1.15.54, pydantic-ai 2.83.0, mcp 2.4.0, claude-agent-sdk 0.2.200, pydantic-ai-harness 0.83.0) with their defaults re-read; google-adk 2.17.1's deprecation of Sequential, Parallel and Loop agents in favor of Workflow added (I-W2-0193). `frameworks.md` now says what each framework does with OpenTelemetry.
- Claims no source supports are hedged, marked as this skill's own advice, or removed (90 hedged, 3 removed across all files). `SKILL.md`'s claims about itself now hold: figures name their source, `sources.md` gives a date or version, and the reference table loads "usually one" file (I-W1-0004, I-W1-0023, I-R1-N005, I-W1-0260).
- `testing.md` names the script each test pattern runs against; the 1.3.0 note that it covered every pattern through `agent_loop.py` was wrong (I-C-0248).
- Eval expectations in cases 1, 2, 6, 8, 10, 14, 15, 19, 20 and 22 follow the corrected text; three trigger evals added.

Not done: the 121 disputes with no wrong or stale verdict beyond the decisions recorded in the run folder; the `AnthropicModel` adapter against the live API; evals were not rerun; the tool-result paging hint ("call again with offset=N") still appears on cut error messages and on tools that take no offset, unchanged from 1.3.0.

Independent review: a fresh agent mutated the new code and tests and checked a sample of the changed claims against the latest packages and the papers (arXiv 2510.09023, 2508.21433, 2510.00615). It found no wrong claim in its sample. Its code findings are fixed above: the scorer missed "won't be", "no longer" and several not-found phrasings, a bare "avoid" counted as a boundary, and the arXiv test had no near-miss negative case. The Anthropic blog figures, most papers, and the eval expectations were outside its sample.

Tests: 131 passed on 2026-12-19 on macOS arm64 with Python 3.13.2 (pytest 9.2.0, inspect-ai 0.3.298, anthropic 2.23.0); without inspect-ai, 111 passed and 20 skipped. `check_skill.py --strict`: 0 errors, 0 warnings.

## 1.3.0, 2026-12-18: fixes from the 2026-12-17 audit

Every fix answers a finding of the 2026-12-17 audit-skill run (risk scope, aimed at the scripts, tests, `frameworks.md` and `testing.md`). Coverage line, verbatim: "Checked 144 of 1215 items (12%): 114 confirmed, 4 wrong, 11 stale, 15 disputed. Independent review: stopped at the 3-round cap; 15 item(s) disputed." Item ids refer to that report (`audits/building-effective-agents/2026-12-17.md` in the My_Skills repo). An independent review of these fixes then found that resume still mishandled a turn cut off mid-way, plus some budget edge cases; those are fixed here too (last group of rows).

### Scripts (each test watched failing before the fix)

| Item | Problem | Fix | Test |
|---|---|---|---|
| I-C-0088 | When `finish` failed verification mid-turn, the turn's other calls never got a tool result, which the Messages API rejects | Calls after a rejected finish are answered "Not run" without running | `test_failed_finish_mid_turn_still_answers_every_call` |
| I-C-0085 | `resume()` dropped the no-tool nudge and rebuilt a verification failure as a user message, so the resumed history differed from the live one | The nudge is logged as an event; `verify_failed` records the finish call's id and is rebuilt as its tool result | `test_resume_rebuilds_the_same_messages_as_the_live_run` |
| R3-1215 | `finish` accepted any status ("banana" ended the run, skipping verification) | Unknown statuses are refused and fed back; the run goes on | `test_finish_with_an_unknown_status_does_not_end_the_run` |
| I-C-0089 | A TypeError inside a tool body was reported as "Bad arguments" | Arguments are bound to the signature before the call; only a binding failure is "Bad arguments" | `test_type_error_inside_a_tool_is_not_reported_as_bad_arguments` |
| I-C-0092, I-C-0255 | `tool_budget` never cut a single line: a 1,000,000-character line came back whole with `truncated=False` | A line over the whole budget is cut to `max_tokens * 4` characters and the hint says so | `test_one_huge_line_is_cut_to_the_budget_with_a_visible_hint` |
| I-C-0093 | Offset equal to the line count gave the hint "lines 4-3 of 3" | Raises `ValueError` | `test_offset_at_the_end_is_rejected` |
| I-C-0094 | A raw U+2028 in a record made `budget_records` miscount and skip a record | Records are kept one list entry each, never split from joined text | `test_records_with_a_raw_line_separator_page_without_skipping` |
| I-C-0096, I-C-0097 | `tool_lint` lowercased before splitting camelCase, so `deleteCustomer` was never flagged; exactly 10 tools was not flagged though Anthropic's tool search page says "10 or more tools" | Split before lowercasing (acronyms too: `HTTPDelete`); catalog-size fires at 10 tools | `test_camel_case_write_name_is_flagged`, `test_catalog_size_starts_at_ten_tools` |
| I-C-0104, I-C-0257 | `rule_of_two_audit` passed untrusted input along one free-text hop only | Inheritance follows chains and cycles to a fixed point | `test_untrusted_input_carries_through_a_chain_of_free_text_handoffs` |
| Review of 1.3.0 | Resume skipped a dangling `finish`, ran calls left after a rejected finish, ran later calls before an earlier finish, and lost a nudge if the crash fell between the two writes | Live and resumed turns go through one turn handler; resume completes the cut-off turn exactly as the live loop would | `test_resume_handles_*`, `test_resume_does_not_run_calls_left_after_a_rejected_finish`, `test_resume_adds_a_missing_nudge`, `test_resume_from_every_crash_point_keeps_the_invariants` |
| Review of 1.3.0 | The signature check crashed on builtins with no signature (`int`, `max`) | No readable signature means no pre-check | `test_builtin_tool_without_a_signature_still_runs` |
| Review of 1.3.0 | A line of exactly the budget was marked cut; the cut note numbered records within the page; zero or negative `max_tokens` and `limit` were accepted | Fixed and validated (`ValueError`) | `test_line_of_exactly_the_budget_is_not_cut`, `test_cut_note_numbers_the_record_in_the_whole_list`, `test_text_rejects_bad_budget_or_offset`, `test_records_reject_a_non_positive_limit` |

### Tests that were missing (I-C-0118 to I-C-0122, I-C-0248)

New tests for the token-budget stop and its exact boundary, the CLI exit codes of `tool_lint`, `rule_of_two_audit` and `cache_prefix_check`, `{"ok": false}` / `{"success": false}` bodies in `triage_transcripts`, edited history in `cache_prefix_check`, the `fields` filter, resume's step, token and verification-failure counts, and resuming a finished run. (The 2026-12-18 audit found the budget, cache and security patterns are tested against their own scripts and not through `agent_loop.py`; 1.4.0 corrects `testing.md`.)

Mutation scores (killed / mutants, audit-skill's `mutate_check.py`, each script against its own test class, 2026-12-18). The mutant count changes with the code, so compare the rates:

| Script | 2026-12-17 audit | 1.3.0 |
|---|---|---|
| `agent_loop.py` | 62/122 | 100/147 |
| `tool_budget.py` | 26/55 | 39/65 |
| `tool_lint.py` | 19/46 | 24/46 |
| `rule_of_two_audit.py` | 7/23 | 23/32 (measured before the cycle test was added) |
| `triage_transcripts.py` | 34/67 | 39/67 |
| `cache_prefix_check.py` | 29/71 | 36/71 |
| `reliability.py` (unchanged) | 80/92 | 80/92 |

The survivors the audit named in the `fields` filter, the CLI exit codes, the `ok: false` branch and resume's counts are killed. `tool_budget`'s `estimate_tokens` mutants and its cap-arithmetic mutants (`+` to `-`, `>` to `>=`) still survive. The remaining survivors were not classified; many change behaviour.

### Documents

- `frameworks.md`, `sources.md`, example 07 (I-C-0348 to I-C-0400): versions moved to PyPI's latest on 2026-12-18. The loop-cap defaults are unchanged on these releases; the three that released on 2026-12-18 (openai-agents 0.28.0, langgraph 1.3.5, agent-framework 1.29.0) had their defaults and table names re-imported that day. smolagents' "no release since May" note replaced.
- `frameworks.md` (I-C-0391): Pydantic AI durable execution lists Hatchet, which `pydantic_ai/durable_exec/` ships in 2.82.0.
- `frameworks.md` (I-C-0415, and the audit's note on I-C-0414): the Agent SDK has no hook around the model call; `PreCompact` fires on a compaction request. `PostToolUseFailure` adds context only; replacing output is `PostToolUse`.
- `inspect_eval_template.py`, `evals.md`, `sources.md` (I-C-0111): inspect-ai 0.3.298 recorded; the smoke test passes on it.
- `testing.md`, `security.md`, script docstrings: describe the new behaviour (cut lines, chained handoffs, resume matching the live run).

Not done: the audit's other suggestions (empty input exits 0 in the three CI checks; `reliability.py budget` accepts negative counts; the Inspect smoke test needs network access and a writable home; `langchain.mcp` needs an extra; CrewAI kickoff hooks live in `crewai.project`; a `compact-2026-09-04` header exists). Disputed item I-C-0249 needed no text change; its test gap is closed above. `fields=[]` still keeps every field. Evals were not rerun.

Tests: 101 passed, 0 skipped on 2026-12-18 on macOS arm64 with Python 3.13.2 (pytest 9.2.0, inspect-ai 0.3.298, anthropic 2.22.0).

## 1.2.1, 2026-12-14

- Shorter description (500 characters at most), so that all installed skills fit the listing budget.
- `references/tools.md`: the advice on documenting tools now also says to brief the model like a new teammate, use strict schemas, and annotate destructive or open-world tools.

## 1.2, 2026-12-04: fixes from the 2026-12-04 reading-list audit

Every fix answers a finding of the 2026-12-04 audit-skill run, scoped to the 76 claims that a reading list of 100 sources (Dec 2, 2026) bears on: 73 of 1,474 items checked, 1 wrong, 12 disputed, blind review stopped at the 3-round cap. Item ids refer to that report (`audits/building-effective-agents/2026-12-04.md` in the My_Skills repo).

| Item | Problem | Fix | Test |
|---|---|---|---|
| I-W2-0076 | `memory.md` cited StructMemEval as "v2, Oct 2026"; v2 is May 2026, Oct 2026 is v4 (`sources.md` already said v4) | Label changed to v4. The top-20 retrieval and long-sequence hallucination statements were re-read in the v4 PDF and still hold | `test_versioned_arxiv_citation_matches_the_version_in_sources` (watched failing on this line) |
| I-W3-0305, I-W4-0183 | MCP status said the draft changelog was empty (true on 2026-11-02); it has two entries since 2026-11-06 | `mcp.md` re-dated to 2026-12-04 with the two draft changes; `sources.md` row updated and a draft-changelog row added | None: depends on a live page |
| I-W2-0073 (disputed) | "Procedural memory is the one teams most often get wrong" had no source | Restated as this skill's recommendation, with its reason | None: wording |
| I-W2-0072 (disputed) | The prohibition on storing procedures as retrievable memories had no source | Labelled as recommendation (same sentence) | None: wording |
| I-FX-0003, I-FX-0034 (disputed) | `SKILL.md` symptom row gave "no step bounds, no progress artifact" as the causes of late-task drift without a source | Marked "likely ... (inferred, not measured)"; added "declares done early", which Anthropic's long-running harness post documents (I-W1-0051) | None: wording |
| I-FX-0026 (disputed) | "A rubric specific enough that two runs agree" had no source | Reduced to "a clear rubric per dimension" | None: wording |
| I-FX-0028 (disputed) | "Shouldn't be delegated to a framework's abstraction" had no source | Replaced with a checked fact: OpenAI Agents SDK input guardrails run only for the first agent, and hosted and built-in execution tools bypass tool guardrails (guardrails page, read 2026-12-04) | None: wording |
| Reading list #65 | Yang and Shi (arXiv 2610.27655) tested Kim et al.'s 45% rule on τ²-bench; not in the skill | Added to `multi-agent.md` as a further loss case (user-serving agents) and as a `sources.md` row, with its limits (preprint, one architecture, one validity bar unmet) | `test_every_arxiv_id_cited_is_in_sources` |

Not done in 1.2: the other reading-list additions the audit suggested (Zhang et al. #20, Hardy et al.'s two-sided advice, #14 and #21 on long-running harnesses, #95, #85, #84, #77, #76, #67, #10, #96); the other 6 disputed items, which concern eval-case wording and audit-side evidence. Evals were not rerun for 1.2.

## 1.1.1, 2026-11-19: Pyright type fixes

Pyright now reports 0 errors on this skill (was 13). No change in runtime behaviour.

- `scripts/agent_loop.py`: the `AnthropicModel` adapter casts its message and tool lists to the `anthropic` SDK's `MessageParam` and `ToolParam` types (imported under `TYPE_CHECKING`, so `anthropic` stays optional at runtime).
- `scripts/inspect_eval_template.py`: `_smoke()` is annotated `-> EvalLog` (it already returned the log), and the `None` cases of `re.search` and `log.results` are asserted.
- `scripts/reliability.py`: `run_budget` annotates its result as `dict[str, int | float]`.
- `scripts/tool_lint.py`: the loaded tool list is cast to `Sequence[dict[str, Any]]`.
- `tests/test_scripts.py`: `__doc__`, `re.search` and `log.results` are asserted non-`None` before use; no assertion was loosened.

## 1.1, 2026-11-16: fixes from the 2026-11-15 audit

Every fix answers a finding of the 2026-11-15 audit-skill run (risk scope, 454 of 1,208 items checked, blind review stopped at the 3-round cap with 16 items disputed; details in `AUDIT.md`). Item ids refer to that report.

### Scripts and tests (each test watched failing before the fix)

| Item | Problem | Fix | Test |
|---|---|---|---|
| I-F1-0034, I-G1-0020, I-G1-0021, I-G1-0022 | No test constrained `reliability.py`'s `suite_metric`, the `compare()` guard, the delta and interval arithmetic, or the CLI: 36 of 84 mutants killed (audit measurement) | New tests; no code change | 12 new tests in `TestReliability`; mutation score now 72/84 (86%). The 12 survivors are equivalent or nearly so (argparse `required`, JSON `indent`, bootstrap defaults, an `n - c < k` branch that `math.comb` makes redundant, the upper-interval index `- 1 -> - 2`) |
| I-W4-0099 | `tool_budget.py` docstring showed a hint format the code does not print | Docstring now shows the real format | `test_docstring_hint_matches_real_output` |
| I-W4-0011 | `agent_loop.py` docstring called `finish` "the only way to end" | Says it is the only way the model chooses to end, and names the three harness stops | `test_docstring_does_not_call_finish_the_only_way_to_end` |
| I-F1-0002 | SKILL.md said every script but the Inspect template is stdlib-only; `agent_loop.py`'s adapter imports `anthropic` | SKILL.md names both optional packages | `test_scripts_use_only_the_stdlib_apart_from_the_named_optional_packages` |
| I-F1-0026, I-W1-0092, I-W1-0083 | Example 04 dropped an output line without marking it; claims that all seven examples show script output | Line restored; README and SKILL.md say 01-04 show output and 05-07 are reasoning only | `test_example_script_output_matches_a_real_run` (reruns every `$ python` block). It also caught an unmarked omission in example 02 that the audit missed; fixed |
| I-W1-0093 | AUDIT.md's "7 integrity tests" went stale | Count no longer stated as current (see `AUDIT.md`) | none (record only) |

### Wrong claims corrected

- Memory primitives (I-W1-0099, I-W2-0273, I-F2-0010, I-G1-0003): `memory.md` and `frameworks.md` now say the OpenAI Agents SDK has `agents.sandbox.capabilities.Memory`, and the separate `pydantic-ai-harness` package has a `memory` capability. Both imported on 2026-11-16 (openai-agents 0.24.0, pydantic-ai-harness 0.68.0).
- MemoryAgentBench (I-W2-0274): multi-class classification scores are 32.4 / 39.8 / 75.4; 35 / 64 / 89 are labelled as the BANKING77 column.
- HAL (I-W3-0327, I-W3-0345): the 13-87% verification effect is attributed to log analysis of 1,634 transcripts on three benchmarks, not to all 21,730 rollouts.
- MAST (I-F2-0012, I-W1-0149, I-W3-0346): v3 group names ("system design issues", "task verification"); example 06 no longer ranks verification among the most common modes; `verification.md` states the 21.3% share and the two models compared, not "every framework and model".
- Tool Search 85% (I-F2-0023, disputed): now described as the post's illustrative 50+ tool setup (about 77K to 8.7K tokens), with the 49% to 74% accuracy figure attributed to internal testing.
- Figures sourcing (I-W1-0009, I-F1-0001, I-F1-0025): SKILL.md no longer says every figure comes from a dated publication; invented numbers are marked as illustrations, and undated sources are named as such.
- `sources.md`: context-editing row (I-W3-0153), Building effective agents modified date (I-W3-0124), CrewAI URL and wording (I-W3-0177), Kim et al. supersession (I-W3-0214), Chroma and the origin of "context rot" (I-W3-0220, also `context.md`), Harness the Memory latency direction (I-W3-0229), StructMemEval version (I-G1-0009), Hasan revision date (I-W3-0252), Hardy submission date (I-G1-0015).
- `examples/README.md` named `production.md` as a reference that example 04 never cites (I-W1-0106); the row now says what each file covers.

### Stale versions updated (PyPI, read 2026-11-16)

claude-agent-sdk 0.2.182, langgraph 1.2.22, langchain 1.5.0, google-adk 2.14.1, crewai 1.15.41, pydantic-ai 2.68.0, agent-framework 1.26.0, inspect-ai 0.3.290 (`frameworks.md`, `sources.md`, `evals.md`, example 07, the Inspect template docstring). The loop-cap defaults in `frameworks.md` were confirmed on these releases by the audit; the other API names in the table were not all rechecked.

### Components added

- `CHANGELOG.md`, `metadata.version` and `metadata.test-command`, an "Extend this skill" section in SKILL.md.
- `evals/trigger_evals.json` (10 should-trigger, 9 near misses).
- `evals/evals.json`: `assertions` renamed `expectations` (skill-creator's schema); cases 21-22 from audit findings and case 23, a control where the right answer is to change nothing.

### Results

- Tests: 58 passed, 0 skipped, on 2026-11-16 on macOS arm64 with Python 3.13.2, pytest 9.2.0 and inspect-ai 0.3.290 installed (`anthropic` not installed; no test needs it).
- `check_skill.py --strict`: 0 errors, 0 warnings; `package_skill.py`: tests passed in the unpacked copy (2026-11-16).
- Evals, on 2026-11-16 on macOS arm64 with Claude Code 2.1.325, model claude-opus-5-5. One run per case per condition: this shows direction, not proof.
  - `evals.json`, with the skill vs without: 92/94 expectations passed with it (98%), 76/94 without (81%). Each run was a fresh subagent given only the prompt; neither condition could search the web, and the without-skill runs could not read the skill. Answers were graded by three fresh subagents, blind to condition (A/B labels shuffled per case), against the expectations, with only `references/sources.md` available for checking figures. With-skill scored higher on 10 cases, equal on 13, lower on none; the largest gaps were case 21 (memory primitives, 4 vs 0), 17 (Inspect pass^k, 4 vs 2), 18 (harness tests, 4 vs 2) and 04 (MCP spec, 4 vs 2). Control case 23 passed 4/4 in both conditions.
  - The two with-skill fails (cases 03 and 22) were both on "no statistic absent from the sources": the answers cited HAL's ~$40k and "21 of 36 runs" (`evals.md`) and MAST's 21.3% and ChatDev 25.0 to 34.4 and 40.6 (`multi-agent.md`, `verification.md`). These figures are in the references with citations but missing from the matching `sources.md` rows, which was a gap in `sources.md`. Fixed the same day: the MAST and HAL rows now list them, each confirmed in the papers' full text (MAST v3 and HAL as saved by the 2026-11-15 audit run).
  - `trigger_evals.json` with skill-creator's `run_eval.py` on 2026-11-16 on macOS arm64 (3 runs per query, 1 worker, installed copy moved aside): 19/19 passed. Should-trigger cases fired 29/30 runs (the pass^k sizing query fired 2/3); near misses fired 0/27.

## 1.0, 2026-11-02

Unversioned at the time. Rewrite after the 2026-11-02 audit: memory, frameworks, MCP and testing references, eight scripts, seven examples, tests and evals 10-20. See `AUDIT.md`.
