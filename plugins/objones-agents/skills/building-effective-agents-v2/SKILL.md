---
name: building-effective-agents-v2
description: "Standards and a fault probe for LLM agents. Use when designing, building, reviewing, fixing or debugging a program where a model calls tools in a loop, even if nobody says agent: false success claims, runs that never stop, duplicate writes, ignored rules, misleading evals. Not for model API details (claude-api), MCP server code (mcp-builder), coding-assistant hooks (hook-writer) or training RL agents (robot-learning-expert)."
metadata:
  version: 2.0.0
  test-command: uv run --isolated --no-project --with pytest==9.2.0 --with anthropic==2.25.0 python -m pytest tests examples
---

# Standards for LLM agents

Outcomes an agent must reach, for designing, building, reviewing, fixing or debugging one.
Skip a standard that does not apply to this agent, and say which. In a fix, review or debugging job, check the same list but do what was asked: report other unmet standards without changing them. A review names each gap and need not write every "Done when" test.

## Standards

### 1. Success is read from the state the agent left behind
Because a closing message often claims work that was not done.
Done when: a check reads the files, records or calls made, and a scripted model that says "done" without acting is reported as failed.

### 2. Every run ends inside limits set in code and returns why it stopped
Because a cut-off run otherwise looks like a finished one.
Done when: finished, limit reached, a cut-off reply that ends the run and a failed model call each give the caller a different status, and a tool call from a cut-off reply was not run.

### 3. A write that is repeated or resumed takes effect once, and an unknown outcome is reported as unknown
Because a lost reply looks the same as a failed write.
Done when: a test loses the reply after the write lands, repeats the call, and finds one effect. If the agent can resume, the test also stops it between the write and the save.

### 4. Each tool result tells the model what happened and what is missing
Because a model fills gaps with plausible claims.
Done when: failed, empty, partial and cut-off results are distinguishable in the next request, and an error says whether to repeat, change the call or stop.

### 5. What the agent may do is enforced outside the model
Because a prompt changes what a model tends to do, not what it can do.
Done when: a scripted model asks for each forbidden action and the state is unchanged, an allowed action still works, and no path lets outside text both reach private data and send it out without a gate in code or a person's approval. A test can't show that last part: list each path from outside text to private data to a way out, with its gate.

### 6. The task, its rules and pending approvals reach the model word for word after compaction
Because summaries drop rules more readily than facts. Only for agents that trim or summarize their history.
Done when: with a summarizer that drops everything optional, the task, a planted rule and a pending approval are still in every later request, word for word.

### 7. A fix starts at the failure's first wrong step, and a change is called better or cheaper only on counts from graders seen to fail
Because a fault in the loop looks like a model mistake, and a broken grader or a lucky run looks like progress.
Done when:
- For a fix: the report names that step and its layer (loop, tool, prompt or model), found in the request exactly as sent.
- Before calling a change better or cheaper: each condition a grader checks has rejected a run that breaks it, a do-nothing agent fails the suite, results before and after are counts out of runs, and tasks lost are named beside any saving.

## Around the standards

- When a standard can't be met, say which one and why.
- If something simpler than an agent would do, say so once before building, then build what the user chose.

## Probe: evidence for standards 2 and 4

`scripts/probe_agent.py`, in this skill's folder, runs the user's agent against a fake model on this machine, one fault per run.

```bash
python3 <skill folder>/scripts/probe_agent.py --tool NAME --args '{...}' --fail-args '{...}' -- CMD ...
```

- `CMD` runs one task and exits 0 only if the agent reports success. With `--tool`, add `--needs-tool` if success is impossible without a tool call.
- **Tools run for real, and the agent is started about 15 times.** One run calls the tool up to `--cap` times (default 100). Name a harmless tool and use a disposable environment.
- Confirm first that the agent takes its model address from the environment (the probe's `--help` says how). One that ignores it, or reads a key from a file, can reach the real service.
- Exit 0 is a pass, 1 findings, 2 could not check. Exit 2 with a "Not checked" list is a normal, honest result, and a full run without `--tool` cannot exit 0.
- Read every NOTE and the clean run's tool result printed at the end: where the request format has no error flag, wrong `--args` can still pass.
- A pass is not proof. It can't check whether the task was done, what a real model would do, streaming, history that a server holds, or whether a tool ran when the run then stopped without sending a result. A repeat detector passes as a turn limit.
- A `stable_prefix` finding means earlier content changed between requests (lost cache hits, dropped content). Declare deliberate trimming with `--expect`; it is then fine.
- `--expect CHECK=REASON` accepts a behavior the user chose on purpose, and prints the reason.

## Examples

Both are in this skill's folder, run offline and have tests. Each file says what not to copy.

| Situation | Read |
|---|---|
| Writing or repairing the loop: stop reasons, permissions, repeated writes, tool errors | `examples/agent_loop/agent_loop.py` |
| Deciding whether a prompt, tool or model change helped | `examples/agent_eval/eval_agent.py` |
