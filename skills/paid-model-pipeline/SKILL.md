---
name: paid-model-pipeline
description: Builds pipelines that make many paid model calls so that every dollar is recorded, spending stops at a limit, one bad item never loses the run, and a rerun doesn't pay twice. Use when writing or reviewing a batch, agent or scheduled job that calls models through OpenRouter or another paid API, when a run stops on a 402 or a rejected answer, or when recorded cost doesn't match the bill.
---

# Paid model pipelines

Reference implementation, with offline tests: the user's private repo `objones25/youtube-agent`, files `costs.py`, `chat.py`, `skips.py` and `in_flight.py` in `src/youtube_agent/`. Read those before writing new ones; copy the design, not the project specifics.

Ask before any paid run, with an estimate and the ceiling. Tests in the default run fake every provider.

## Record every call's real cost

- Take the cost the provider reports, not a price table. A reply with no cost stops the run: an unbilled call makes every later total wrong.
- Read the cost **before** checking the answer. A reply that fails the schema was still paid for, and so was the first attempt when a retry fails. Carry the bill on the exception.
- Write the cost row to the local database first and the trace (Langfuse) second, outside the transaction that stores the result, so nothing can roll the bill back.

## Stop at a limit

- Give each run a ceiling in dollars and a deadline. When either is reached, start no new paid call, keep the answer that crossed it, and finish with what is there. Say in the output that the run stopped early.
- Always send `max_tokens`. Without it OpenRouter holds the model's whole output limit against the balance (128k tokens, about $2.56 a call, for Opus 5.5), and a few calls in a row exhaust it. It also caps runaways: 2 of 46 review calls ran to 65k tokens when the rest needed under 4k.

## Skip the item or stop the run

| What happened | Do |
| --- | --- |
| 5xx, 429, timeout, network, blocked fetch | Skip the item, record why, try it again next run |
| Answer rejected after one retry that names the problem | Skip the item and remember it for this prompt, so a rerun doesn't pay again |
| OpenRouter 402 with `limit_source: openrouter_in_flight_budget` | Free and temporary: wait `Retry-After`, a few times at most |
| Any other 402, any other 4xx, no cost, an unexpected shape | Stop the run: it is out of money or our bug |

Show skips in the output as a count by reason. A skip nobody sees is a silent failure.

## Don't pay twice

- Cache by item, model and a hash of the prompt and schema. Without the hash, a prompt edit silently reuses old answers.
- Commit after each item, so an interrupted run resumes.
- Store scores, not only pass or fail, so thresholds can change without new calls.

## Model quirks met here

- Models break length limits written in a schema. State the limit in the prompt, and trim an over-long free-text field at a word boundary; rejecting it threw away good reviews.
- Opus 5.5 refuses `temperature` and a forced tool choice with a 400. Ask it for structured output with a JSON schema. Keep request options per model in one place.
- With `langchain-openrouter`, the cost is in `raw.response_metadata["cost"]` when `include_raw=True` (checked on 0.3.0).
- A model given numbered references will invent some. Drop any that weren't in the input.
