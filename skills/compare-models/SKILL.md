---
name: compare-models
description: Picks the model and threshold for one step of a pipeline (screening, scoring, classifying, reviewing) by replaying a labeled set through several models and comparing quality, cost and speed. Use when the user asks which model to use for a step, whether a cheaper model is good enough, how to set a cut-off, or to build an eval or a labeled set.
---

# Compare models on a labeled set

Cost across models is a priority for the user, who prefers open-weight models on OpenRouter. Most steps don't need the strongest one: in the first use of this, a comparison model scored 16/20 where one costing 55 times more scored 15/20.

## 1. Agree what a right answer means

Ask what the pipeline is for before writing labels. The first labels here sorted videos into good, hype and off-topic; the user threw them out because the only question that mattered was "is this worth my time?". Prefer one yes-or-no question tied to the goal over a set of categories.

Then say which mistake costs more, losing a good item or keeping a bad one, and set that as the target ("keep at least 90% of the good ones").

## 2. Label

- Draw items from every source the pipeline really uses, plus searches likely to return bad ones. About 170 items were enough to separate models 15 points apart, not 5.
- A strong model can label first. Have it write plain facts about the item before its verdict, so a person can judge from the facts.
- Offer the user a blind sheet (facts, no verdict) and a prefilled one. If they accept prefilled labels unchanged, the results measure **agreement with the labeling model**, not the user's judgement. Say so in every report.
- Estimate the cost from this model's earlier calls on the same kind of text. Assuming 4 characters a token projected $5.82 for a job that cost $12.86.

## 3. Replay

- Use saved inputs, never live fetches, so every model sees the same thing.
- Give prompts the task, not a description of the user.
- Store each answer with the model and a hash of the prompt and schema, so a changed prompt is asked again and an interrupted run resumes without paying twice.
- Run every step on every item, even those an earlier threshold would drop. Then thresholds can be changed without new calls.
- Keep rejected answers (wrong shape, over a limit) as results. They count against the model.

## 4. Compare

Write one row per item and model to a CSV with the columns `item,label,model,score,cost_usd,latency_ms` (label 1 or 0; score empty when the answer was rejected), then:

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/compare.py" results.csv --keep-min 0.9
```

It picks each model's cut on half the items and scores it on the other half, because a cut looks better than it is on the items that chose it. It prints 95% intervals, rejected answers, cost and time, next to a "keep everything" baseline. For a step with two thresholds, sweep them together: here no single change reached the target and moving both did.

## 5. Report

Give a recommendation first, then the table, then the limits: who made the labels, groups too small to judge, one run per model. When intervals overlap, call it a tie and take the cheaper model. Project the cost of a normal day, not only of the eval.
