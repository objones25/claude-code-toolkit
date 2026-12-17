#!/usr/bin/env python3
"""
Read a training log and report the stability signals worth acting on, before the loss curve
makes them obvious.

    python spike_monitor.py log.csv                 # columns: step, loss, grad_norm, ...
    python spike_monitor.py log.jsonl --json
    python spike_monitor.py --demo                  # writes and analyses a synthetic log

Columns it knows: step, loss, grad_norm, max_attn_logit, output_norm. Others are ignored, and a log
with none of the last four is an error, because "no findings" would then mean "nothing checked".
The step may also be called global_step, trainer/global_step or _step. Without any of them the rows
are numbered and the report says so; a log where only some rows have a step is an error.
Blank cells are fine (a log with eval rows mixed in). If the step number goes back, the run was
resumed from a checkpoint: the replayed steps are compared with what came before the checkpoint.

What it computes, per column that is present:

  broken values     how many are NaN or infinite, and where the first one is. Reported first
  spike score       percentage of values at least 7 standard deviations from the rolling
                    average of the previous 1,000 values (OLMo 2's definition [2501.00656 §3.2]).
                    Std is the rolling std of the same window. Computed on loss and grad_norm.
                    Early in training the window still contains the loss decay, which inflates
                    the std; a 7-sigma rule then misses real spikes. Use --window 200 (or detrend)
                    for the first few thousand steps.
  spikes            the steps that crossed, so you can pull those batches (OLMo 2 traced many
                    spikes to long repeated n-grams in the data)
  slow growth       least-squares slope of log(grad_norm) against step over the last half of the
                    run, reported as growth per 10k steps. OLMo 2's n-gram filter removed spikes
                    but "had no effect on the slow growth in gradient norm", which is an init and
                    architecture signal, not a data one. Needs 100 values over 1,000 steps
  loss level        whether the last tenth of the loss sits more than 10% above the best earlier
                    tenth, which a 7-sigma rule misses once the window has moved up with the loss
  attention logits  if max_attn_logit is logged: where it passed --logit-limit (default 1,000) and
                    1e4. All of Wortsman et al.'s [2309.14322] points above 1e4 were runs that had
                    diverged, so 1e4 is too late for a warning
  output norm       if output_norm (final-layer output norm) is logged: its growth over the run.
                    Chameleon [2405.09818] found this norm's growth correlated with later divergence
                    in mixed-modal training

The 1.1x growth, 10% loss, 1,000 logit and 2x output-norm cutoffs are heuristics of this script,
not published values.

The script reads CSV (header row) or JSON lines. Only the standard library is used.
"""

from __future__ import annotations

import argparse
import csv
import itertools
import json
import math
import random
import statistics
import sys
from collections import deque
from pathlib import Path

WINDOW, SIGMAS = 1000, 7.0
SERIES = ("loss", "grad_norm", "max_attn_logit", "output_norm")
STEP_NAMES = ("step", "global_step", "trainer/global_step", "_step")    # first one present wins
LOGIT_WARNING, LOGIT_DIVERGED = 1e3, 1e4
MIN_SLOPE_VALUES, MIN_SLOPE_STEPS = 100, 1000
MIN_LOSS_VALUES = 100
Points = list[tuple[float, float]]          # (step, value)


def load(path: Path) -> dict[str, list[float | None]]:
    """The columns this script knows, one entry per row; None where the row has no value."""
    text = path.read_text(encoding="utf-8-sig")         # spreadsheets write a byte order mark first
    rows = ([json.loads(line) for line in text.splitlines() if line.strip()]
            if path.suffix in (".jsonl", ".ndjson") else list(csv.DictReader(text.splitlines())))
    for i, row in enumerate(rows, 1):
        if not isinstance(row, dict):
            raise ValueError(f"{path}: line {i} is not a JSON object")
    if not rows:
        raise ValueError(f"{path} has no rows")

    def cell(row: dict, name: str) -> float | None:
        v = row.get(name)
        try:
            return None if v in ("", None) else float(v)
        except (TypeError, ValueError):
            raise ValueError(f"{path}: {name} is not a number: {v!r}") from None

    cols = {name: [cell(row, name) for row in rows] for name in SERIES}
    cols = {name: values for name, values in cols.items() if any(v is not None for v in values)}
    if not any(name in cols for name in SERIES):
        found = sorted({str(k) for row in rows for k in row})
        raise ValueError(f"{path} has none of the columns {', '.join(SERIES)}. "
                         f"It has: {', '.join(found)}. Rename the ones you want checked")
    for name in STEP_NAMES:
        steps = [cell(row, name) for row in rows]
        if any(v is not None for v in steps):
            lost = sum(s is None and any(values[i] is not None for values in cols.values()) for i, s in enumerate(steps))
            if lost:
                raise ValueError(f"{path}: {lost} row{'s have' if lost != 1 else ' has'} values but no {name}, "
                                 "so they cannot be placed. Log the step on every row")
            return {"step": steps, **cols}
    return cols


def spikes(values: list[float], window: int = WINDOW, sigmas: float = SIGMAS) -> list[int]:
    """Indices i where |v_i - mean(prev window)| >= sigmas * std(prev window).
    Needs at least 30 previous values before it starts judging. NaN and infinite values are
    neither judged nor added to the window."""
    out: list[int] = []
    prev: deque[tuple[float, bool]] = deque()       # (value, was it a spike)
    s = s2 = 0.0
    for i, v in enumerate(values):
        if not math.isfinite(v):
            continue
        n = len(prev)
        is_spike = False
        if n >= 30:
            mean = s / n
            std = math.sqrt(max(s2 / n - mean * mean, 0.0))
            is_spike = std > 0 and abs(v - mean) >= sigmas * std
        if is_spike:
            out.append(i)
        prev.append((v, is_spike))
        s += v
        s2 += v * v
        if len(prev) > window:
            old, old_was_spike = prev.popleft()
            s -= old
            s2 -= old * old
            if old_was_spike:       # subtracting a huge square leaves rounding error behind
                s, s2 = sum(x for x, _ in prev), sum(x * x for x, _ in prev)
    return out


def log_slope_per_10k(steps: list[float], values: list[float]) -> float | None:
    """Growth factor per 10k steps of a positive series, fit on the last half. None for a log too
    short to extrapolate from."""
    if len(values) < MIN_SLOPE_VALUES or steps[-1] - steps[0] < MIN_SLOPE_STEPS:
        return None
    half = len(values) // 2
    xs, ys = steps[half:], [math.log(max(v, 1e-12)) for v in values[half:]]
    slope = statistics.linear_regression(xs, ys).slope
    return math.exp(min(slope * 1e4, 700.0))        # exp overflows a float just above 709


def split_at_restarts(points: Points) -> list[Points]:
    """One list per run segment; a new one starts wherever the step number goes back."""
    segments: list[Points] = []
    for i, point in enumerate(points):
        if i == 0 or point[0] < points[i - 1][0]:
            segments.append([])
        segments[-1].append(point)
    return segments


def find_spikes(points: Points, window: int, sigmas: float) -> tuple[list[float], Points]:
    """Steps that spiked, and the points of the final run with abandoned stretches removed.
    A resumed stretch is judged against the values from before its checkpoint."""
    found: list[float] = []
    kept: Points = []
    for segment in split_at_restarts(points):
        kept = [p for p in kept if p[0] < segment[0][0]]
        before = kept[-window:]
        judged = before + segment
        found += [judged[i][0] for i in spikes([v for _, v in judged], window, sigmas) if i >= len(before)]
        kept += segment
    return found, kept


def loss_rise(values: list[float]) -> tuple[float, float] | None:
    """(best earlier tenth, last tenth) when the last is more than 10% above the best, else None."""
    if len(values) < MIN_LOSS_VALUES:
        return None
    q = len(values) // 10
    tenths = [statistics.median(values[i * q:(i + 1) * q]) for i in range(9)]
    best, last = min(tenths), statistics.median(values[-q:])
    return (best, last) if last > best + 0.1 * abs(best) else None


def analyse(cols: dict, window: int = WINDOW, sigmas: float = SIGMAS,
            logit_limit: float = LOGIT_WARNING) -> dict:
    n_rows = len(next(iter(cols.values())))
    steps = cols.get("step") or [float(i) for i in range(n_rows)]
    report: dict = {"steps": n_rows, "window": window, "sigmas": sigmas, "series": {}, "findings": []}
    findings = report["findings"]

    series: dict[str, Points] = {}
    for name in SERIES:
        logged = [(s, v) for s, v in zip(steps, cols.get(name, []), strict=False)
                  if s is not None and v is not None]
        if not logged:
            continue
        series[name] = [(s, v) for s, v in logged if math.isfinite(v)]
        report["series"][name] = {}
        bad = [s for s, v in logged if not math.isfinite(v)]
        if bad:
            report["series"][name]["non_finite_values"] = len(bad)
            findings.append(
                f"{name}: {len(bad)} {'value is' if len(bad) == 1 else 'values are'} NaN or infinite, the first "
                f"at step {int(bad[0])}. Find the first bad tensor before changing the recipe; "
                "see 'Finding the source of a NaN' in stability.md")

    segments = split_at_restarts([(s, 0.0) for s in steps if s is not None])
    for before, after in itertools.pairwise(segments):
        findings.append(f"the log goes back from step {int(before[-1][0])} to {int(after[0][0])}: a resume from a "
                        "checkpoint. Growth and levels below use the resumed run only")

    for name in ("loss", "grad_norm"):
        if not series.get(name):
            continue
        found, series[name] = find_spikes(series[name], window, sigmas)
        n_values = sum(v is not None and math.isfinite(v) for v in cols[name])
        score = 100.0 * len(found) / n_values
        report["series"][name] |= {"spike_score_pct": round(score, 4), "spike_steps": [int(s) for s in found][:50]}
        if found:
            findings.append(
                f"{name}: {len(found)} spike{'s' * (len(found) != 1)} (spike score {score:.3f}%), first at step "
                f"{int(found[0])}. Pull those batches and check for long repeated n-grams before touching the model")
    if series.get("loss"):
        rise = loss_rise([v for _, v in series["loss"]])
        if rise:
            findings.append(
                f"loss rose to {rise[1]:.3g} and has not come back (best earlier tenth of the log: {rise[0]:.3g}). "
                "Unless the data mix changed, go back to a checkpoint from before the rise")
    if series.get("grad_norm"):
        g = log_slope_per_10k([s for s, _ in series["grad_norm"]], [v for _, v in series["grad_norm"]])
        report["series"]["grad_norm"]["growth_per_10k_steps"] = None if g is None else round(g, 4)
        if g is not None and g > 1.1:
            findings.append(
                f"grad_norm grows {g:.2f}x per 10k steps over the second half. Slow growth is an "
                "init / norm-placement signal (OLMo 2: data filtering did not fix it); see stability.md")
    if series.get("max_attn_logit"):
        points = series["max_attn_logit"]
        warned = [int(s) for s, v in points if v > logit_limit]
        over = [int(s) for s, v in points if v > LOGIT_DIVERGED]
        report["series"]["max_attn_logit"] |= {"max": max(v for _, v in points),
                                               "first_step_over_limit": warned[0] if warned else None,
                                               "steps_over_1e4": over[:50]}
        fix = "Add QK-norm (or softcapping / QK-clip) or lower the LR"
        if over:
            findings.append(
                f"max attention logit passed 1e4 at step {over[0]}. In Wortsman et al. every point above 1e4 "
                f"was a run that had diverged. {fix}")
        elif warned:
            findings.append(
                f"max attention logit passed {logit_limit:,.0f} at step {warned[0]}. Kimi K2 saw logits pass "
                f"1,000 quickly without a cap, and capped them at 100. {fix}")
    if series.get("output_norm"):
        o = [v for _, v in find_spikes(series["output_norm"], window, sigmas)[1]]
        q = max(1, len(o) // 10)
        first, last = statistics.mean(o[:q]), statistics.mean(o[-q:])
        ratio = last / first if first > 0 else 0.0
        if first > 0:
            report["series"]["output_norm"]["last_tenth_over_first_tenth"] = round(ratio, 3)
        else:
            findings.append(f"output_norm starts at {first:g}, so its growth was not checked. A norm should be above 0: "
                            "check what is logged")
        if ratio > 2:
            findings.append(
                f"final-layer output norm grew {ratio:.1f}x from the first to the last tenth of the log; "
                "Chameleon saw this growth precede divergence in mixed-modal runs. Consider z-loss and "
                "norm reordering")
    if not findings:
        findings.append(f"no spikes or growth signals found in {', '.join(series)}")
    if "step" not in cols:
        findings.append("the log has no step column, so every step above is a row number")
    return report


def demo_log(n: int = 6000, seed: int = 0) -> list[dict]:
    """Synthetic run: smooth loss decay, two loss spikes, one burst of grad-norm spikes,
    slow grad-norm growth, and attention logits that drift past 1e4 near the end."""
    rng = random.Random(seed)
    rows = []
    for t in range(n):
        loss = 2.2 + 8.6 * math.exp(-t / 400) + rng.gauss(0, 0.01)
        grad = 0.25 * math.exp(t / 20000) * (1 + rng.gauss(0, 0.03))
        attn = 120 * math.exp(t / 1000)
        outn = 40 + 0.004 * t
        if t in (2100, 4300):
            loss += 0.9
        if 3500 <= t < 3504:
            grad *= 6
        rows.append({"step": t, "loss": round(loss, 5), "grad_norm": round(grad, 5),
                     "max_attn_logit": round(attn, 2), "output_norm": round(outn, 3)})
    return rows


def render(r: dict) -> str:
    lines = [f"# Training log: {r['steps']} rows, spike rule = {r['sigmas']:g} sigma vs previous {r['window']}", ""]
    lines += ["| series | value |", "|---|---|"]
    for name, s in r["series"].items():
        for k, v in s.items():
            if isinstance(v, list) and len(v) > 6:
                v = f"{v[:5]} ... ({len(v)}{'+' if len(v) == 50 else ''} total)"
            if v is None:
                v = "not reached" if k == "first_step_over_limit" else "log too short to tell"
            lines.append(f"| {name}.{k} | {v} |")
    lines += ["", "## Findings", ""] + [f"- {f}" for f in r["findings"]]
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("log", nargs="?", type=Path)
    ap.add_argument("--window", type=int, default=WINDOW)
    ap.add_argument("--sigmas", type=float, default=SIGMAS)
    ap.add_argument("--logit-limit", type=float, default=LOGIT_WARNING,
                    help="warn when max_attn_logit passes this (default 1,000)")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--demo", metavar="OUT_CSV", nargs="?", const="demo_training_log.csv",
                    help="write a synthetic log to OUT_CSV and analyse it")
    a = ap.parse_args()
    if a.demo:
        rows = demo_log()
        with open(a.demo, "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
        a.log = Path(a.demo)
    if not a.log:
        ap.error("give a log file or --demo")
    try:
        cols = load(a.log)
    except (OSError, ValueError) as e:
        ap.error(str(e))
    r = analyse(cols, a.window, a.sigmas, a.logit_limit)
    print(json.dumps(r, indent=2) if a.json else render(r))
    return 0


if __name__ == "__main__":
    sys.exit(main())
