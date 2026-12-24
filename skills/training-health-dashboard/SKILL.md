---
name: training-health-dashboard
description: Builds a dashboard that judges a Weights and Biases training run, flagging which train, validation, health and system metrics look problematic and comparing the run with a baseline. Use when asked to check a W&B run's health, visualize or analyze a training run, find problematic metrics, compare a run with an earlier one, or add a later stage such as fine-tuning to the dashboard.
---

# Training-health dashboard

The user wants a verdict, not a gallery of charts. The first version (checks plus charts of each metric) got "try being a little more ambitious"; the version that landed answered these questions from the data:

1. **Is anything wrong?** One row per check: value, the rule it is held to, status (problem, watch, ok), and one sentence of why. Sort problems first. Take thresholds from the training code's own alerts where it has them, and name the source in the rule.
2. **Is it better than the baseline run?** If an earlier run of the same task exists (a design doc, a run record, the same W&B project), plot both on matched steps and, where the data mix differs, on real tokens seen. Say which comparison is confounded and why.
   Overlay two runs' losses only when the same evaluation code produced both. When each run logged its own validation (different data, masking or code), one chart invites reading the gap as a quality difference: the user asked whether such a chart was useful at all. Instead, give each run against itself: its first validation, its value at the other run's total real tokens (interpolated, blank when out of range), and its end. Say where the like-for-like number will come from.
3. **Where will it end?** Forecast the final loss and backtest the method on the run's own past, showing the error. A forecast without a backtest is a guess.
4. **What is drifting that no check covers?** Scan every series, not just the ones you thought to check.
5. **What does it cost?** Seconds per step, utilization, real tokens per second, dollars per billion real tokens, time lost to stalls.

Every number names its run id or the script that produced it. Mark inferences (a stall's cause, a memory explanation) as inferences on the page.

## Later stages

A pipeline's next stage (SFT after pretraining) logs the same train and health series under a different validation metric. Run the same checks on it, with the validation column and warmup end as parameters, rather than a second copy. Skip a check whose reference the stage lacks (a throughput baseline from a smoke run), and say on the page which ones were skipped and why. A short stage may have too few health probes for the anomaly scan; say that too, rather than reporting a clean scan.

## Getting the data

- `wandb.Api(timeout=...)`, `run.history(samples=<more than the steps>, pandas=True)`, and `run.history(stream="system", ...)` for GPU and host metrics. `run.config` and `run.metadata` give the settings and the GPU name.
- Take the GPU from the run's W&B metadata, not from docs: here a design doc named the wrong card.
- A run that resumed from a checkpoint spans several W&B runs whose steps overlap. Each later run owns every step from its first one on; drop the earlier run's overlap, and don't count the join as a stall.
- Work from saved parquet files, so analysis reruns don't refetch.

## Method details that went wrong first

- **Stalls:** wall-clock gaps over 3x the median step time. 10x missed the 50 to 80 s checkpoint stalls. Split stalls at validation steps from the rest; a gap shows on the step after its cause.
- **Utilization:** 6 x non-embedding parameters x positions per second over the card's dense BF16 peak. NVIDIA spec pages list the with-sparsity figure; halve it, and open the page rather than recalling the number. Multiply by the real-token share for useful utilization.
- **Anomaly scan:** after warmup, flag a jump when the largest step-to-step change exceeds 12 robust SDs (median and MAD of the differences; 6 for series logged only every probe), and a late drift when the last quarter has rank correlation with time above 0.9 and changes more than 5% of the median. Then:
  - Group flags by metric across blocks. Hundreds of per-block series otherwise bury the one that matters.
  - Discount drifts whose rank correlation with the learning rate is above 0.9: update sizes and gradient norms follow the schedule.
  - Call a family risky only for growth in norms, logits or update sizes, or a fall in entropy or throughput, that the LR does not explain.
  - Ignore timer noise, such as data waits that never pass 0.1 s.
- **Forecast that backtested well (RMSE 0.004 nats):** with a baseline sharing the LR schedule, predict new[at + h] = new[at] - r x (old[at] - old[at + h]), where r = (new[at - h] - new[at]) / (old[at - h] - old[at]). Band: plus or minus 2 x backtest RMSE.

## The page

Publish it as an artifact; a dashboard type with datasets keeps the data inspectable. In a responsive grid of cards, append every card before measuring any of them, then draw: widths read while cards are still arriving overflow into the neighbours. Clip sparklines to their box. Show each verdict once, as a short label with the reason beside it.

Chart defects the user caught on screenshots:
- On a log axis, draw gridlines only at labelled ticks (1, 2 and 5 times a power of ten); a line at every multiple looks uneven.
- The dark end of viridis disappears on a dark theme: start a sequential scale at about 0.35.
- A chart whose metric is chosen by a control elsewhere on the page names that metric in its own legend.

Map uploaded files to datasets by the sha256 the upload returns, not by the order they were sent.

## So it can be rerun

The user wanted to refresh the dashboard when the run finished. Save the analysis in their repo as a script with a pure `build(data) -> datasets` function and tests on small synthetic runs, and read steps, rates and model size from the run's config rather than hard-coding them. Keep its working folder inside the repo: the artifact upload tool only attaches files from the working folder.
