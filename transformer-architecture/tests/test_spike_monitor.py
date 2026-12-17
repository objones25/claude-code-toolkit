"""spike_monitor.py: the OLMo 2 spike rule, growth, and attention-logit flags."""
from __future__ import annotations

import json
import math
import random
import subprocess
import sys

import pytest


def test_demo_log_spikes_found_at_planted_steps(spikes, skill_root):
    cols = spikes.load(skill_root / "assets" / "example_training_log.csv")
    r = spikes.analyse(cols)
    assert r["series"]["grad_norm"]["spike_steps"] == [3500, 3501, 3502, 3503]
    assert r["series"]["loss"]["spike_steps"] == [4300]


def test_early_spike_needs_a_shorter_window(spikes, skill_root):
    cols = spikes.load(skill_root / "assets" / "example_training_log.csv")
    assert 2100 not in spikes.analyse(cols)["series"]["loss"]["spike_steps"]
    assert 2100 in spikes.analyse(cols, window=200)["series"]["loss"]["spike_steps"]


def test_constant_series_has_no_spikes(spikes):
    assert spikes.spikes([1.0] * 500) == []


def test_single_outlier_in_noise_is_found(spikes):
    import random
    rng = random.Random(1)
    series = [rng.gauss(0, 1) for _ in range(300)]
    series[250] = 20.0
    assert spikes.spikes(series) == [250]


def test_growth_factor_of_exponential(spikes):
    steps = [float(s) for s in range(0, 20000, 10)]
    values = [2 ** (s / 10000) for s in steps]
    assert abs(spikes.log_slope_per_10k(steps, values) - 2.0) < 1e-6


def test_attention_logit_flag(spikes):
    r = spikes.analyse({"step": [0.0, 1.0, 2.0], "max_attn_logit": [10.0, 2e4, 3e4]})
    assert r["series"]["max_attn_logit"]["steps_over_1e4"] == [1, 2]


def test_jsonl_input_and_json_output(spikes, skill_root, tmp_path):
    log = tmp_path / "run.jsonl"
    log.write_text("\n".join(json.dumps({"step": i, "loss": 3.0 - i * 1e-3}) for i in range(100)))
    out = subprocess.run([sys.executable, str(skill_root / "scripts" / "spike_monitor.py"), str(log), "--json"],
                         capture_output=True, text=True, check=True)
    assert json.loads(out.stdout)["series"]["loss"]["spike_score_pct"] == 0.0


# --- it must not call a broken or unread log healthy -----------------------------------

NAN = float("nan")


def noisy(n, level=2.0, seed=0):
    rng = random.Random(seed)
    return [level + rng.gauss(0, 0.01) for _ in range(n)]


def findings(spikes, **cols):
    n = len(next(iter(cols.values())))
    cols.setdefault("step", [float(i) for i in range(n)])
    return " | ".join(spikes.analyse(cols)["findings"])


def test_a_loss_that_turns_nan_is_the_first_finding(spikes):
    text = findings(spikes, loss=noisy(500) + [NAN] * 100)
    assert text.startswith("loss: 100 values are NaN or infinite, the first at step 500")


@pytest.mark.parametrize("bad", [NAN, float("inf")])
def test_one_bad_value_does_not_hide_a_later_spike(spikes, bad):
    loss = noisy(800)
    loss[400], loss[600] = bad, 7.0
    r = spikes.analyse({"step": [float(i) for i in range(800)], "loss": loss})
    assert r["series"]["loss"]["spike_steps"] == [600]


def test_a_bad_value_does_not_break_the_json_output(spikes, skill_root, tmp_path):
    log = tmp_path / "run.csv"
    log.write_text("step,max_attn_logit,output_norm,grad_norm\n"
                   + "".join(f"{i},{'nan' if i == 5 else 3},{'inf' if i == 5 else 4},1\n" for i in range(50)))
    out = subprocess.run([sys.executable, str(skill_root / "scripts" / "spike_monitor.py"), str(log), "--json"],
                         capture_output=True, text=True, check=True)

    def refuse(name):
        raise AssertionError(f"{name} is not JSON")
    assert json.loads(out.stdout, parse_constant=refuse)["series"]["max_attn_logit"]["max"] == 3


def test_rows_without_a_column_do_not_shift_its_steps(spikes, tmp_path):
    rows = []
    for i, v in enumerate(noisy(600)):
        rows.append({"step": i, "loss": 9.0 if i == 500 else v})
        if i % 50 == 0:
            rows.append({"step": i, "eval_loss": 2.0})
    log = tmp_path / "run.jsonl"
    log.write_text("\n".join(json.dumps(r) for r in rows))
    assert spikes.analyse(spikes.load(log))["series"]["loss"]["spike_steps"] == [500]


def test_blank_cells_do_not_crash_the_growth_fit(spikes, tmp_path):
    log = tmp_path / "run.csv"
    log.write_text("step,grad_norm\n" + "".join(f"{10 * i},{'' if i % 3 == 0 else 1.0}\n" for i in range(600)))
    growth = spikes.analyse(spikes.load(log))["series"]["grad_norm"]["growth_per_10k_steps"]
    assert growth == pytest.approx(1.0)


@pytest.mark.parametrize(("text", "message"), [
    ("", "no rows"), ("step,loss\n", "no rows"),
    ("step,train/loss\n0,1.0\n1,1.0\n", "train/loss"),
])
def test_a_log_with_nothing_to_check_is_an_error(skill_root, tmp_path, text, message):
    log = tmp_path / "run.csv"
    log.write_text(text)
    proc = subprocess.run([sys.executable, str(skill_root / "scripts" / "spike_monitor.py"), str(log)], check=False,
                          capture_output=True, text=True)
    assert proc.returncode == 2
    assert message in proc.stderr and "Traceback" not in proc.stderr


def test_a_loss_that_never_comes_back_is_reported(spikes):
    assert "has not come back" in findings(spikes, loss=noisy(4000) + noisy(2000, level=3.0))


def test_a_spike_that_recovers_is_not_reported_as_lasting(spikes):
    loss = noisy(4000)
    loss[3000] = 4.0
    text = findings(spikes, loss=loss)
    assert "1 spike" in text and "has not come back" not in text


def test_a_replayed_stretch_is_not_a_spike(spikes):
    decay = [2.0 + 8.0 * math.exp(-i / 1500) + n for i, n in enumerate(noisy(6000, level=0.0))]
    steps = [float(i) for i in [*range(4000), *range(3000, 6000)]]
    loss = decay[:4000] + decay[3000:]
    r = spikes.analyse({"step": steps, "loss": loss})
    assert r["series"]["loss"]["spike_steps"] == []
    assert "goes back from step 3999 to 3000" in " ".join(r["findings"])


def test_spikes_before_a_restart_are_kept(spikes):
    loss = noisy(4000) + noisy(3000, seed=1)
    loss[3900] = 9.0
    steps = [float(i) for i in [*range(4000), *range(3000, 6000)]]
    assert spikes.analyse({"step": steps, "loss": loss})["series"]["loss"]["spike_steps"] == [3900]


def test_no_growth_rate_from_a_handful_of_rows(spikes):
    r = spikes.analyse({"step": [0.0, 1.0, 2.0, 3.0, 4.0], "grad_norm": [1.0, 2.0, 4.0, 8.0, 16.0]})
    assert r["series"]["grad_norm"]["growth_per_10k_steps"] is None
    assert not any("grows" in f for f in r["findings"])


# --- numbers and thresholds ---------------------------------------------------------------

def test_spike_score_is_a_percentage_of_the_values(spikes):
    loss = noisy(500)
    loss[300] = 9.0
    assert spikes.analyse({"step": [float(i) for i in range(500)], "loss": loss}
                          )["series"]["loss"]["spike_score_pct"] == 0.2


@pytest.mark.parametrize(("rate", "reported"), [(1.05, False), (1.2, True)])
def test_gradient_growth_is_reported_above_ten_percent(spikes, rate, reported):
    steps = [10.0 * i for i in range(2000)]
    text = findings(spikes, step=steps, grad_norm=[rate ** (s / 10000) for s in steps])
    assert ("grad_norm grows" in text) is reported


@pytest.mark.parametrize(("last", "reported"), [(1.9, False), (2.1, True)])
def test_output_norm_is_reported_when_it_doubles(spikes, last, reported):
    r = spikes.analyse({"step": [float(i) for i in range(100)], "output_norm": [1.0] * 50 + [last] * 50})
    assert r["series"]["output_norm"]["last_tenth_over_first_tenth"] == last
    assert any("output norm grew" in f for f in r["findings"]) is reported


def test_attention_logits_warn_before_the_level_where_runs_had_diverged(spikes):
    early = findings(spikes, max_attn_logit=[10.0, 500.0, 2000.0])
    assert "passed 1,000 at step 2" in early and "diverged" not in early
    assert "passed 1e4 at step 1" in findings(spikes, max_attn_logit=[10.0, 2e4, 3e4])
    assert "no spikes" in findings(spikes, max_attn_logit=[10.0, 20.0, 30.0])


def test_a_huge_spike_does_not_blind_the_rule_after_it_leaves_the_window(spikes):
    loss = noisy(1200)
    loss[300], loss[900] = 1e12, 7.0
    assert spikes.spikes(loss, window=200) == [300, 900]


# --- logs it would misread -------------------------------------------------------------

def spiky_loss() -> list[float]:
    loss = noisy(200)
    loss[150] = 50.0
    return loss


def test_loss_rows_without_a_step_are_refused_when_other_rows_have_one(skill_root, tmp_path):
    rows = [{"loss": v} for v in spiky_loss()] + [{"step": 200, "eval_loss": 1.0}]
    log = tmp_path / "run.jsonl"
    log.write_text("\n".join(json.dumps(r) for r in rows))
    out = subprocess.run([sys.executable, str(skill_root / "scripts" / "spike_monitor.py"), str(log)],
                         capture_output=True, text=True, check=False)
    assert out.returncode == 2
    assert "200 rows have values but no step" in out.stderr


@pytest.mark.parametrize("name", ["step", "global_step", "trainer/global_step", "_step"])
def test_steps_are_read_under_the_names_trainers_use(spikes, tmp_path, name):
    log = tmp_path / "run.csv"
    log.write_text(f"{name},loss\n" + "".join(f"{i * 10},{v}\n" for i, v in enumerate(spiky_loss())))
    assert spikes.analyse(spikes.load(log))["series"]["loss"]["spike_steps"] == [1500]


def test_a_log_without_steps_says_that_row_numbers_are_used(spikes, tmp_path):
    log = tmp_path / "run.csv"
    log.write_text("loss,lr\n" + "".join(f"{v},0.1\n" for v in spiky_loss()))
    r = spikes.analyse(spikes.load(log))
    assert r["series"]["loss"]["spike_steps"] == [150]
    assert "no step column" in " ".join(r["findings"])


def test_a_byte_order_mark_does_not_hide_the_first_column(spikes, tmp_path):
    log = tmp_path / "excel.csv"
    log.write_text("step,loss\n" + "".join(f"{i * 10},{v}\n" for i, v in enumerate(spiky_loss())), encoding="utf-8-sig")
    assert spikes.analyse(spikes.load(log))["series"]["loss"]["spike_steps"] == [1500]


def test_an_output_norm_that_starts_at_zero_is_reported(spikes):
    r = spikes.analyse({"step": [float(i) for i in range(20)], "output_norm": [0.0] * 5 + [1.0] * 15})
    assert "starts at 0" in " ".join(r["findings"])


@pytest.mark.parametrize(("line", "message"), [("[1, 2.0]", "line 1 is not a JSON object"), ('{"step": 1, "loss": [2.0]}', "loss is not a number")])
def test_json_lines_of_the_wrong_shape_are_refused_with_the_reason(skill_root, tmp_path, line, message):
    log = tmp_path / "run.jsonl"
    log.write_text(line + "\n")
    out = subprocess.run([sys.executable, str(skill_root / "scripts" / "spike_monitor.py"), str(log)],
                         capture_output=True, text=True, check=False)
    assert out.returncode == 2
    assert message in out.stderr


def test_the_logit_limit_option_moves_the_warning(skill_root, tmp_path):
    log = tmp_path / "run.csv"
    log.write_text("step,max_attn_logit\n0,10\n1,300\n2,320\n")
    script = str(skill_root / "scripts" / "spike_monitor.py")
    shown = {limit: subprocess.run([sys.executable, script, str(log), "--logit-limit", limit],
                                   capture_output=True, text=True, check=True).stdout for limit in ("200", "400")}
    assert "passed 200 at step 1" in shown["200"]
    assert "no spikes or growth signals" in shown["400"]
