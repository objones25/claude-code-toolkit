---
name: "building-effective-agents"
description: "Design and diagnose AI agents: tools, context, memory, evals, security, multi-agent, cost. Use when an LLM calls tools, loops or orchestrates other LLM calls, even if nobody says \"agent\". Triggers: \"should this be an agent or a script\", \"my agent says it succeeded but didn't\", \"it runs out of context\", \"it picks the wrong tool\", \"how do I eval this\", \"why is it slow and expensive\", \"which framework\". Not for writing an MCP server's code (mcp-builder)."
metadata:
  version: "1.4.0"
  test-command: "python3 -m pytest tests -q"
---

# Building Effective Agents

Reference material for agent design decisions. Diagnose first, then load the reference file that covers the broken part.

## How to use this

1. **Diagnose before prescribing.** Name the broken surface (model, tools, or harness), list the candidate causes, and say which one you'd bet on and why. A confident single fix for an undiagnosed problem is a guess. (This three-surface split is the skill's own framing, not a method from a source.)
2. **Load the reference file that covers the broken part** (table below), usually one.
3. **Lead with the verdict.** "No, don't split this yet" or "Stop editing the system prompt" in the first sentence, then the reasoning, then the cheapest test that distinguishes the candidates. Never open with a taxonomy.

The answer is done when it names the surface, the candidate causes, the bet, and the test that separates them.

**Answer the question that was asked.** This skill covers more ground than any one question needs. Pulling in unrelated advice (tool design on an eval question, sanctioned-failure outcomes on an architecture question, context compaction on a tool-naming question) buries the answer. Raise a topic only when the user's reported symptom calls for it, and say the relevant thing once.

**Use the user's facts, not this skill's examples.** The tool names, numbers, and scenarios here are illustrations. Don't restate them as though they describe the user's system, and don't invent specifics they didn't give, such as a count of cases, a tool name, or a failure rate. Ask, or say "assuming X," instead. When inventing an example to illustrate a point, mark it as one so it can't be mistaken for a finding about their system.

**Keep numbers and quotes attached to their source.** Research and vendor figures here name their source on the line or in the file's source note, and each source is listed in `references/sources.md` with its date or version (a year, "Current docs" or "No date on page" where the page gives nothing finer). Numbers in examples and format samples (a 1,483-line file, $0.40 per run) are invented illustrations and are marked as such. A cited figure reflects one team's workload, not a spec. Cite it as a starting point to measure against. Never invent a figure, reword a quoted phrase while still framing it as a quotation, or point a measurement at a comparison its source didn't make. A multiplier measured against chat usage says nothing directly about the marginal cost of a change to a system that is already an agent.

## Reference files

Load the one that matches the problem, occasionally two when the symptom table names two. Do not load all of them.

| Read | When the question is about |
|---|---|
| `references/tools.md` | Tool design, wrong-tool selection, tool responses flooding context, tool evals |
| `references/context.md` | Long sessions degrading, compaction (masking vs summarization), retrieval, notes files, subagent isolation, system prompt structure |
| `references/verification.md` | Agents claiming false success, no way to tell if a run worked, guardrails, human approval, permissions |
| `references/evals.md` | Benchmarking, graders, pass^k, benchmark validity, Inspect AI, "how do I know a change helped" |
| `references/multi-agent.md` | One agent vs many, equal-budget evidence, failure taxonomy, orchestration shapes and infrastructure, subagent task design |
| `references/production.md` | Long-running state, resumption, deploys, tracing, cache hit rate, where durable value sits |
| `references/security.md` | Prompt injection, untrusted content, credentials, data exfiltration, why detectors fail under adaptive attack |
| `references/memory.md` | Remembering across sessions, stale facts, memory stores, whether memory is worth adding |
| `references/mcp.md` | MCP-specific design, spec 2026-07-28 changes, tool poisoning, MCP security |
| `references/frameworks.md` | Choosing or comparing SDKs/frameworks, their caps, approval/resume, state, hooks; provider context features |
| `references/testing.md` | Deterministic tests for harness code (caps, approval, resume, budgets) with a scripted model |

`references/sources.md` lists every source with its date or version, URL, and the claims it supports. Check it before quoting a figure.

## Is this an agent's job at all?

An agent is an LLM that directs its own process in a loop, choosing what to do next from what it observes. If step 2 always follows step 1, that's a workflow (predefined code paths), and workflows are cheaper and more predictable. Anthropic recommends "finding the simplest solution possible, and only increasing complexity when needed. This might mean not building agentic systems at all." (*Building effective agents*, Dec 2024)

Consider an agent when these hold (paraphrased from OpenAI, *A Practical Guide to Building Agents*; check the guide for its exact criteria):

- The task needs judgment that resists enumeration: exceptions, edge cases, gray areas.
- The rules have grown unmaintainable, so updates are costly or error-prone.
- The input is mostly unstructured: documents, natural language, messy logs.

Otherwise take the lightest pattern that works. Anthropic's *Building effective agents* describes these patterns; the use-when and don't-when columns are this skill's own summary:

| Pattern | Use when | Don't when |
|---|---|---|
| Single LLM call | One well-defined transformation | Steps depend on each other |
| Prompt chain | Fixed, decomposable subtasks | The sequence varies by input |
| Router | Distinct input categories | Classification is unreliable |
| Parallel fan-out | Independent subtasks, or votes raise confidence | Subtasks are coupled |
| Orchestrator–workers | Decomposition unknown until runtime | The decomposition is static |
| Evaluator–optimizer | Criteria are clear *and* iteration demonstrably improves output | First pass already clears the bar |
| Autonomous agent | Open-ended, unpredictable step count, trusted environment | Errors are costly and can compound |

When someone asks for an agent but describes a script, say so and name what they're buying: latency, token spend, and a new failure surface. Build the deterministic parts deterministically even inside an agent.

## The three surfaces

Every agent is a model, its tools, and the harness around them. Name which one is broken before changing anything (the skill's own advice).

```
HARNESS   loop · context management · state · guardrails · verification · permissions
   └── MODEL  ⇄  TOOLS        model reasons and decides; tools act and observe
```

- **Model**: baseline on the strongest model available, get it working, then test whether cheaper models hold for narrow sub-calls. Keep the loop-steering model strong until an eval shows a cheaper one holds.
- **Tools**: the agent-computer interface deserves the effort a human interface gets. See `references/tools.md`.
- **Harness**: everything that keeps runs grounded: verification, context management, state, guardrails. See `references/verification.md` and `references/context.md`.

Every harness component encodes an assumption about what the model can't do, and those assumptions expire. Context resets that Sonnet 4.5 needed became dead weight on Opus 4.5 (Anthropic, *Scaling Managed Agents*, Apr 2026). On each model upgrade, remove components one at a time and keep only those that still move the eval.

## Diagnose by symptom

| Symptom | Usual cause | Start here |
|---|---|---|
| Claims success on a failed task | Likely: nothing checks the claim (inferred, not measured) | `verification.md` |
| Picks the wrong tool | Overlapping tools, too many loaded at once, vague descriptions | `tools.md` |
| Insists data doesn't exist when it does | Likely: output truncated or paged where the agent can't see it (inferred; see `scripts/tool_budget.py`) | `tools.md` |
| Degrades over long sessions | Context rot | `context.md` |
| Loops, drifts, or declares done early late in a task | Likely: no step bounds (loops), no progress artifact (drift, early "done"), or context-limit anxiety (early "done") (inferred, not measured) | `context.md`, `verification.md` |
| Slow and expensive | Round-trips, oversized tool results | `tools.md` |
| Fabricates when data is missing | Likely: no sanctioned way to give up (inferred, not measured) | `verification.md` (sanctioned failure outcome) |
| Acts on instructions found in a document, web page, or tool result | Untrusted content and authority to act in one session | `security.md` |
| Worked in the demo, fails in prod | Capability shipped without reliability | `evals.md` |
| Unclear whether a change helped | No evals | `evals.md` |
| Uses an outdated fact or preference | Memory without revocation | `memory.md` |
| Got worse after adding memory or summarization | Retrieved memory crowding out the task, or detail lost in a summary | `memory.md`, `context.md` |
| Behaves differently after an MCP server update | Tool description changed (poisoning or drift) | `mcp.md`, `security.md` |
| Costs jumped after a context change | Prompt-cache prefix broken | `production.md` |
| Multi-agent version "wins" but costs more | Unequal compute budget in the comparison | `multi-agent.md` |
| Harness change quietly broke behavior | Code bug or prompt shift that the tests and evals did not cover | `testing.md`, `evals.md` |

Before prompting harder, check whether changing a tool's response shape, adding a deterministic verify step, or swapping the model driving the loop fixes it. These are the skill's first checks, not measured to be the usual fix.

## Capability is not reliability

Capability is "it can do this sometimes" (pass@k). Reliability is "it does this every time" (pass^k). Agents demo on capability and fail in production on reliability. Rabanser et al. (arXiv 2602.16666) report a capability-reliability gap and small reliability gains from recent capability gains; whether engineering or better models close it is not settled there, so measure it with evals and add checks rather than assume the model will improve. A one-in-five failure rate (an illustration, not a measurement) is not "80% working" for a user-facing task. When a user reports a working demo and a failing deployment, look at verification and evals before the prompt. Pass^k covers consistency only; `evals.md` lists the other reliability axes.

## Red flags

- **Success reported without evidence.** Assume it will happen; add a deterministic check.
- **Fine-tuning before tools, harness, and evals are fixed.** A QCon talk by OpenAI, as reported by InfoQ (secondary), puts prompt and task optimization before changing model weights; RL fine-tuning needs a grader, so evals come first.
- **Tool responses dumped at full verbosity.** Truncate, paginate, choose a format.
- **No sanctioned way to say "I can't."** An agent that must always answer has no honest way to fail and may answer wrong. Anthropic advises an "Unknown" way out for LLM judges; for agents this is the skill's inference.
- **Irreversible actions with no human checkpoint.**
- **Untrusted input, private data, and an outbound channel in one session.** That is the setup prompt-injection exfiltration needs (`security.md`).
- **Multi-agent reached for before a single agent hit a named wall.**
- **Agent personas standing in for a reason to split.** A persona alone ("frontend agent", "QA agent") is not a reason to split. Context isolation and independent judgment (an evaluator that didn't do the work) are.
- **A "harness" that is only more prompting.** Put what a rule can check, such as verification, guardrails, and state, in code (the skill's advice).
- **No evals.** See `evals.md`.
- **A loop cap nobody set.** Several framework defaults allow hundreds or thousands of model calls (`frameworks.md`).
- **Memory that only appends.** Old facts stay retrievable beside the new ones (`memory.md`).
- **A prompt-injection defense validated only against static attacks** (`security.md`).

## Scripts, examples, and tests

Run scripts from the skill root; each prints usage with `--help` or no arguments. They use only the standard library, with two exceptions: the Inspect template needs `inspect_ai`, and `agent_loop.py`'s optional `AnthropicModel` adapter imports `anthropic` (`--demo` does not need it). `agent_loop.py` also imports its sibling `tool_budget.py`.

| Script | Use it to |
|---|---|
| `scripts/agent_loop.py` | Show or copy a minimal harness: step and token caps, `finish` tool with sanctioned failure, approval gate, verify hook, budgeted tool results, append-only event log with resume. `--demo` runs offline |
| `scripts/tool_budget.py` | Cap and page tool output with a visible "call again with offset=N" hint |
| `scripts/tool_lint.py` | Screen tool definitions for overlap, missing boundaries, vague params, unannotated side effects, catalog size |
| `scripts/rule_of_two_audit.py` | Check a session manifest for untrusted input + private data + outbound action in one session |
| `scripts/triage_transcripts.py` | Sort "claimed success" runs into never-called / silent failure / empty result / wrong id / retry / verified |
| `scripts/reliability.py` | pass@k, pass^k, paired bootstrap comparison of two versions, eval run budgets |
| `scripts/cache_prefix_check.py` | Find what breaks prompt-cache reuse between consecutive requests |
| `scripts/inspect_eval_template.py` | Inspect AI task with outcome-plus-evidence scoring and pass@k / pass^k; `--smoke` needs no API key and no network |

`examples/` holds worked diagnoses (inputs, the reasoning, the fix; examples 01-04 also show real script output, which a test reruns). They are illustrations with invented systems; never present them as findings about the user's system. `tests/test_scripts.py` covers every script (`python -m pytest tests -q`); its fixtures double as example inputs.

When a script would answer the user's question faster than prose (sizing an eval, checking a manifest, sorting transcripts), run it on their data or offer it. Don't paste script output the user didn't ask for.

## Extend this skill

1. A new or upgraded framework: update its row in `references/frameworks.md` and its row in `references/sources.md` with the version and release date from PyPI. Confirm any default you state (loop caps especially) in the released package, and put the check date in the `sources.md` row.
2. A new cited figure: add the source to `references/sources.md` with its date and how deeply it was read. `tests/test_skill_integrity.py` fails if `SKILL.md`, an example, or a reference file other than `sources.md` cites an arXiv id (as `arXiv NNNN.NNNNN`, `arXiv:NNNN.NNNNN`, or an arxiv.org link) that has no `arxiv.org/abs/` link in `sources.md`.
3. A new script: add tests in `tests/test_scripts.py`. If it imports a third-party package, add it to `OPTIONAL_IMPORTS` in `tests/test_skill_integrity.py` and name the package in the Scripts section above; the test fails otherwise.
4. A new example that shows script output: paste the real output (mark omissions with `...`). The integrity test reruns each block in a plain triple-backtick fence whose first line starts with `$ python ` (a `$ python3` block is skipped) and compares it. It also asserts how many example files hold such blocks (four now), so update that count when you add one.
5. A new eval: add it to `evals/evals.json` with at least three `expectations`, and turn each bug you fix into a case.
6. After any change: run `python3 -m pytest tests -q`, then add a line to `CHANGELOG.md`.

## Sources

Every source, with its date, URL, how it was checked, and the claims it supports, is in `references/sources.md`, whose header records when its rows were last verified. The corrections from the 2026-11-15 audit are in `AUDIT.md`.
