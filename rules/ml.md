---
paths:
  - "**/train*.py"
  - "**/eval*.py"
  - "**/sweep*.py"
  - "**/rollout*.py"
  - "**/experiments/**"
  - "**/configs/**"
  - "**/*.ipynb"
---

# ML experiments

- Choose features, hyperparameters, checkpoints and methods on validation data only. Fit preprocessing on the training split. Say which split each reported number comes from.
- If a run fails or can't be done at the size asked for, stop and say so. Never fill in with synthetic data, a subsample, fewer steps or placeholder numbers, and list every departure from the plan.
- Take every reported number from a saved output file. Give its path and say what it covers (runs, seeds, model).
- Give the baseline the same tuning trials, seeds, steps and code path as the method, and rerun it instead of quoting it. Report the number of trials for each.
- Don't claim an improvement from fewer than 5 seeds. Report every seed's result with an interval. Five is a floor, and noisy or skewed results need more.
- Don't pick or drop a method on one seed, an early curve or its place in a list. Rerun the winner on fresh seeds and say how many were tried.
- Score a do-nothing policy, a random policy or a constant predictor with the metric first. If one looks good, fix the metric.
- Check a reimplemented method against a published or known number before a large run.
