---
paths:
  - "**/agent/**"
  - "**/agents/**"
  - "**/*agent*.py"
  - "**/prompts/**"
  - "**/evals/**"
---

# LLM apps and agents

Use the `building-effective-agents-v2` skill for design and diagnosis. These apply even when it isn't loaded.

- Check an agent's result against real state (a test, a query, the file). Never accept its own "done" or a single LLM judge as proof.
- Make failed, empty and truncated tool results visible to the agent. Retry a bounded number of times, then report the failure. Never answer from a result that didn't arrive.
- Read the docs for the installed SDK version before writing model names, parameters or imports, then run the code once.
- Give every eval a do-nothing agent and an empty answer, and confirm both score zero. Read failing transcripts before blaming the agent.
- Run each eval task several times and report the spread. Don't call a change better from one run.
- Never combine untrusted content, private data and a way to send data out in one session. Enforce permissions in code, because prompts and detectors fail against adaptive attacks.
