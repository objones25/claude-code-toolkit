# Changelog

## 2.0.0, 2026-12-22

First version of v2, a much smaller rewrite of building-effective-agents: seven standards in `SKILL.md`, a probe that runs your agent against a fake model (`scripts/probe_agent.py`), two examples (an agent loop and an agent eval) and evals. It does not restate API or SDK documentation.

### What is not known

- **The effect on what Claude does has not been measured.** No real model was run: not on the standards, the probe, the examples or the evals.
- `evals/evals.json` and `evals/trigger_evals.json` have not been run. The eval cases are written from the standards, not from mistakes seen in practice.
- It has not been compared with building-effective-agents or with no skill.

### What was measured on macOS 26.5.1 arm64, 2026-12-22

| Check | Result |
|---|---|
| Loop example tests, Python 3.10 | 53 passed |
| Eval example tests, Python 3.10 | 29 passed |
| Probe tests, Python 3.13 and 3.10 | 149 passed |
| Skill structure tests, Python 3.13 | 13 passed |
| Shortcuts planted in the loop example, one at a time | 53 of 53 made a test fail |
| Shortcuts planted in the eval example, one at a time | 39 of 39 made a test fail |

The same people wrote the code, the tests and the planted shortcuts, so this shows that those tests can fail, not that nothing else is wrong. The scripts that plant the shortcuts are not part of the skill.

### Probe results on the same machine and date, Python 3.13

Bugs were planted one at a time in two test agents and each was probed with a full run. The counts leave out a change of tool order between runs, which is caught only by chance.

| Test agent | Planted bugs found | FAIL on the correct version |
|---|---|---|
| Built on the Anthropic SDK (Messages) | 13 | none, with 1 note |
| Plain HTTP (chat completions) | 12 | none, with 5 notes |

The second agent's unflagged tool error is not found, because its request format has no error flag. The probe's tests also run it against agents built differently: a planning call before the loop, a side call after it, a tool that ends the run, no tools, moving cache markers, retries with backoff, summarized history and history held by the server. All of these agents were written for the tests.

Three third-party loops were each run through a small adapter, with the library's default settings except as noted. This is what those versions did in these runs. Some of it is a documented or configurable choice.

| Loop and version | Observed |
|---|---|
| anthropic 2.25.0 `tool_runner` | An empty reply that ended the turn gave exit 0. The adapter exits 0 on an `end_turn` stop reason, so the results on empty and cut-off replies depend on that rule too. The server-held history meant request prefix and call/result pairing were not checked |
| pydantic-ai-slim 2.83.0 | A reply marked as cut off, with complete text or tool arguments, was accepted and its call ran. A tool exception that is not a retry request ended the run |
| openai-agents 0.29.0, set to chat completions | An unknown tool ended the run. Empty and cut-off replies gave exit 0, and a call from a cut-off reply ran. Tool errors reached the model as one fixed message (a note) |

A streaming request, and openai-agents on its default Responses API, ended as not checked (exit 2). The probe was not tested on Linux or Windows, or on agents written in other languages. On chat completions, wrong `--args` can go unnoticed, so the clean run's tool result is printed for you to read.

### Sources

Abstracts read on 2026-12-22, and only the abstracts. Each is a preprint result from its own setup, not a rate to expect elsewhere. The stop-reason standard cites none.

| Standard | What the abstract reports |
|---|---|
| State, not the closing message | Agents sometimes claimed completion when the environment showed otherwise. In one benchmark, tau2-bench, this was 45 to 48% of failures in single-control domains and 3% in a dual-control one ([2606.09863](https://arxiv.org/abs/2606.09863)) |
| Writes take effect once | In simulated services, frontier models duplicated a write in 56% of episodes where the request was still in flight and in 74% where the transport delivered it twice, and agents reported success in 90% of episodes with a duplicate ([2609.29095](https://arxiv.org/abs/2609.29095)) |
| Writes take effect once | When a lookup showed only a count, some agents resent and others stopped, and 95% of runs that duplicated ended with a success report ([2612.22975](https://arxiv.org/abs/2612.22975)) |
| Tool results say what happened | With one local model, a failed action got a success report in 120 of 120 runs when the result did not say the goal was unmet, and in 0 of 120 when it did ([2612.08482](https://arxiv.org/abs/2612.08482)) |
| Limits outside the model | Background, does not itself support the standard: attacks adapted to the defense got past 12 published defenses against jailbreaks and prompt injection, with success above 90% for most ([2510.09023](https://arxiv.org/abs/2510.09023)) |
| Rules survive compaction | Policy violations rose from 0% with the policy in context to 30% after compaction, over 1,323 benchmark episodes ([2606.22528](https://arxiv.org/abs/2606.22528)) |
| First wrong step | Background, does not itself support the standard: a study of 255 bug reports from four agent tools found bugs that can't be understood from the model or the surrounding code alone, many of them silent ([2607.15684](https://arxiv.org/abs/2607.15684)) |
| Graders seen to fail | Several agent benchmarks had flawed tasks or scoring; one counted empty responses as successful ([2507.02825](https://arxiv.org/abs/2507.02825)) |
