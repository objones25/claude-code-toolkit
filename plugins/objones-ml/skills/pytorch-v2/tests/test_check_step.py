"""check_step.py: planted bugs are found, correct steps pass, limits are stated."""

import random
import subprocess
import sys

import check_step
import pytest
import step_cases
import torch
import torch.nn.functional as F
from _load import SetupError
from check_step import check, main
from cli import SCRIPTS, TESTS, runner
from step_cases import Net, data
from torch import nn

CAUGHT = ["no_zero_grad", "head_replaced_after_optimizer", "layers_in_list", "detach",
          "unused_layer", "only_head_in_optimizer", "no_optimizer_step", "dead_relu", "nan",
          "reparam_lazy_tensor"]
CORRECT_EXCEPT_MOE = ["ok_plain", "ok_zero_at_end", "ok_accumulate_clip", "ok_grad_scaler",
                      "ok_dropout_bn", "ok_warmup_from_zero", "ok_zero_init_head",
                      "ok_zero_gate", "ok_frozen_backbone", "ok_tied", "ok_stochastic_data"]

FIXTURES = {
    "moe_declared.py": """
import sys
sys.path.insert(0, TESTS_DIR)
import step_cases

def setup():
    reason = "not every expert is used in each batch"
    return (*step_cases.ok_moe_unused_expert(), {"experts.*": reason})
""",
    "plain.py": """
import sys
sys.path.insert(0, TESTS_DIR)
import step_cases

def setup():
    return step_cases.ok_plain()

def broken():
    return step_cases.bug_detach()
""",
    "fresh_batches.py": """
import sys
sys.path.insert(0, TESTS_DIR)
from step_cases import ok_stochastic_data as setup
""",
    "no_setup.py": "x = 1\n",
    "raises.py": "def setup():\n    raise ValueError('no data\\nsecond line')\n",
    "step_raises.py": """
import sys
sys.path.insert(0, TESTS_DIR)
import step_cases

def setup():
    model, optimizer, _ = step_cases.ok_plain()
    def step():
        raise KeyError("labels")
    return model, optimizer, step
""",
    "two_optimizers.py": """
import sys
sys.path.insert(0, TESTS_DIR)
import step_cases

def setup():
    model, optimizer, step = step_cases.ok_plain()
    return model, [optimizer, optimizer], step
""",
    "neighbor.py": "import sys\nsys.path.insert(0, TESTS_DIR)\nfrom step_cases import ok_plain\n",
    "imports_neighbor.py": "from neighbor import ok_plain as setup\n",
    "parses_argv.py": "import argparse\nargparse.ArgumentParser().parse_args(['--nope'])\n",
}


@pytest.fixture
def run_cli(tmp_path, monkeypatch, capsys):
    return runner(main, FIXTURES, tmp_path, monkeypatch, capsys)


def case(name):
    return getattr(step_cases, name)()


@pytest.mark.parametrize("name", CAUGHT)
def test_planted_bug_is_found(name):
    assert check(*case(f"bug_{name}"), expected={}).findings


@pytest.mark.parametrize("name", CORRECT_EXCEPT_MOE)
def test_correct_setup_has_no_findings(name):
    assert check(*case(name), expected={}).findings == []


def test_declared_exception_passes_and_is_printed(run_cli):
    out = run_cli("moe_declared.py")
    assert out.returncode == 0
    assert "experts.*" in out.stdout and "not every expert is used" in out.stdout


def test_declaration_does_not_hide_other_findings():
    model, optimizer, step = case("bug_detach")
    assert check(model, optimizer, step, expected={"head.*": "frozen"}).findings


def test_new_batch_each_call_is_reported_as_not_checked():
    report = check(*case("ok_stochastic_data"), expected={})
    assert any("stale" in line for line in report.not_checked)


@pytest.mark.parametrize("file, words", [
    ("no_setup.py", "setup"), ("raises.py", "ValueError"), ("two_optimizers.py", "one at a time"),
    ("step_raises.py", "KeyError"), ("absent.py", "no such file")])
def test_cannot_check_exits_2_with_one_line(run_cli, file, words):
    out = run_cli(file)
    assert out.returncode == 2 and words in out.stderr and "Traceback" not in out.stderr
    assert len(out.stderr.strip().splitlines()) == 1


def test_module_that_parses_arguments_on_import_exits_2(run_cli):
    out = run_cli("parses_argv.py")  # argparse prints its own usage first
    assert out.returncode == 2 and "cannot check" in out.stderr and "SystemExit" in out.stderr


def test_file_with_neighbor_imports_works_from_another_folder(run_cli, tmp_path):
    assert run_cli("imports_neighbor.py", cwd=tmp_path).returncode == 0


def test_pass_says_what_it_did_not_check(run_cli):
    assert "Not checked:" in run_cli("plain.py").stdout


@pytest.mark.parametrize("file, args, stale_ran", [
    ("plain.py", (), True), ("plain.py", ("--warmup-steps", "0"), False),
    ("fresh_batches.py", (), False)])
def test_pass_line_says_when_stale_gradients_were_not_checked(run_cli, file, args, stale_ran):
    out = run_cli(file, *args)
    [passed] = [line for line in out.stdout.splitlines() if line.startswith("PASS")]
    assert out.returncode == 0
    assert ("stale gradients were not checked" in passed) is not stale_ran


def test_findings_exit_1_and_function_can_be_named(run_cli):
    out = run_cli("plain.py:broken")
    assert out.returncode == 1 and "FAIL" in out.stdout and "body.0.weight" in out.stdout


def test_runs_as_a_program(tmp_path):
    file = tmp_path / "setup_file.py"
    file.write_text(f"import sys\nsys.path.insert(0, {str(TESTS)!r})\n"
                    "from step_cases import bug_detach as setup\n")
    out = subprocess.run([sys.executable, str(SCRIPTS / "check_step.py"), str(file)],
                         capture_output=True, text=True, cwd=tmp_path, timeout=60, check=False)
    assert out.returncode == 1 and "no gradient" in out.stdout, out.stderr


def test_help_lists_the_known_misses(capsys):
    with pytest.raises(SystemExit):
        main(["--help"])
    text = " ".join(capsys.readouterr().out.split())
    for miss in ("softmax twice", "accumulat", "schedule", "clip", "left frozen"):
        assert miss in text


def adamw_setup(model, loss=None, lr=1e-2, params=None):
    """A correct step around `model`; `loss(model, x, y)` defaults to cross entropy."""
    optimizer = torch.optim.AdamW(params or model.parameters(), lr=lr)
    x, y = data()

    def step():
        optimizer.zero_grad()
        out = loss(model, x, y) if loss else F.cross_entropy(model(x), y)
        out.backward()
        optimizer.step()
        return out.detach()

    return model, optimizer, step


def test_registered_layers_also_kept_in_a_list_are_not_findings():
    class Listed(Net):
        def __init__(self):
            super().__init__()
            self.stages = [self.body, self.head]

        def forward(self, x):
            for stage in self.stages:
                x = stage(x)
            return x

    torch.manual_seed(0)
    assert check(*adamw_setup(Listed()), expected={}).findings == []


@pytest.mark.parametrize("value", [{"loss": 1.0}, None, "ok"])
def test_step_may_return_something_other_than_a_loss(value):
    model, optimizer, step = case("ok_plain")

    def wrapped():
        step()
        return value

    report = check(model, optimizer, wrapped, expected={})
    assert report.findings == []
    assert any("loss" in line and "finite" in line for line in report.not_checked)


def test_update_too_small_for_float32_is_not_a_finding():
    torch.manual_seed(0)
    model = Net()
    with torch.no_grad():
        for p in model.parameters():
            p.add_(64.0 * p.sign())  # spacing between floats here is about 8e-6
    report = check(*adamw_setup(model, lr=1e-8), expected={})
    assert report.findings == []
    assert any("too small" in line for line in report.not_checked)


def test_zero_learning_rate_is_found_and_can_be_declared():
    def setup():
        torch.manual_seed(0)
        m = Net()
        groups = [{"params": m.body.parameters(), "lr": 0.0}, {"params": m.head.parameters()}]
        return adamw_setup(m, params=groups)

    report = check(*setup(), expected={})
    assert any("lr is 0" in f and "body.0.weight" in f for f in report.findings)
    assert not any("too small" in line for line in report.not_checked)
    assert check(*setup(), expected={"body.*": "unfrozen later"}).findings == []


def test_optimizer_that_changes_nothing_is_found():
    class Idle(torch.optim.SGD):
        def step(self, closure=None):
            return None

    torch.manual_seed(0)
    model = Net()
    optimizer = Idle(model.parameters(), lr=0.1)
    x, y = data()

    def step():
        optimizer.zero_grad()
        F.cross_entropy(model(x), y).backward()
        optimizer.step()

    findings = check(model, optimizer, step, expected={}).findings
    assert any("did not change" in f for f in findings)


class WithTarget(nn.Module):
    def __init__(self):
        super().__init__()
        self.online, self.target = Net(), Net()
        self.target.requires_grad_(False)

    def forward(self, x):
        return self.online(x)


def ema_setup():
    torch.manual_seed(0)
    model, optimizer, inner = adamw_setup(WithTarget())

    def step():
        loss = inner()
        with torch.no_grad():
            for t, o in zip(model.target.parameters(), model.online.parameters()):
                t.lerp_(o, 0.1)
        return loss

    return model, optimizer, step


def test_moving_average_target_is_found_until_declared():
    findings = check(*ema_setup(), expected={}).findings
    assert any("requires_grad=False" in f and "target.head.weight" in f for f in findings)
    report = check(*ema_setup(), expected={"target.*": "moving average of online"})
    assert report.findings == []
    assert any("moving average" in line for line in report.declared)


def test_grad_scaler_backing_off_is_not_a_finding():
    torch.manual_seed(0)
    model = Net()
    optimizer = torch.optim.AdamW(model.parameters(), lr=1e-2)
    scaler = torch.amp.GradScaler("cpu", init_scale=2.0**126)
    x, y = data()

    def step():
        optimizer.zero_grad()
        # large enough to overflow float32 for the first ten or so steps
        scaler.scale(1000 * F.cross_entropy(model(x), y)).backward()
        scaler.step(optimizer)
        scaler.update()

    assert check(model, optimizer, step, expected={}).findings == []


def test_zero_loss_with_zero_gradients_cannot_be_checked():
    torch.manual_seed(0)
    setup = adamw_setup(Net(), loss=lambda m, x, y: F.relu(m(x) - 1e6).sum())
    with pytest.raises(SetupError, match="loss is 0"):
        check(*setup, expected={})


@pytest.mark.parametrize("changes_at", [lambda n: n >= 5, lambda n: n % 2 == 0, lambda n: n % 3 == 0],
                         ids=["switches_once", "alternates", "every_third"])
def test_loss_that_depends_on_a_call_counter_is_not_called_stale(changes_at):
    torch.manual_seed(0)
    calls = []

    def loss(model, x, y):
        calls.append(1)
        extra = model(x).pow(2).mean() if changes_at(len(calls)) else 0.0
        return F.cross_entropy(model(x), y) + extra

    report = check(*adamw_setup(Net(), loss=loss), expected={})
    assert report.findings == []


def test_zero_grad_keeping_tensors_is_not_stale():
    torch.manual_seed(0)
    model, optimizer, _ = adamw_setup(Net())
    x, y = data()

    def step():
        optimizer.zero_grad(set_to_none=False)
        F.cross_entropy(model(x), y).backward()
        optimizer.step()

    assert check(model, optimizer, step, expected={}).findings == []


def test_sparse_gradients_are_read():
    torch.manual_seed(0)
    model = nn.Embedding(10, 4, sparse=True)
    optimizer = torch.optim.SparseAdam(model.parameters(), lr=1e-2)

    def step():
        optimizer.zero_grad()
        model(torch.tensor([1, 2])).pow(2).sum().backward()
        optimizer.step()

    assert check(model, optimizer, step, expected={}).findings == []


def test_model_optimizer_random_state_and_mode_are_left_as_found():
    model, optimizer, step = case("ok_dropout_bn")
    model.eval()
    weights = {k: v.clone() for k, v in model.state_dict().items()}
    torch.manual_seed(5)
    random.seed(5)
    expected_draws = torch.rand(3), random.random()
    torch.manual_seed(5)
    random.seed(5)

    def train_step():
        model.train()
        return step()

    check(model, optimizer, train_step, expected={})
    assert torch.equal(torch.rand(3), expected_draws[0]) and random.random() == expected_draws[1]
    assert not any(m.training for m in model.modules())
    assert all(torch.equal(v, weights[k]) for k, v in model.state_dict().items())
    assert optimizer.state_dict()["state"] == {}


def test_frozen_parameters_are_named_as_not_checked():
    report = check(*case("bug_requires_grad_left_off"), expected={})
    assert any("requires_grad=False" in line and "body.0.weight" in line
               for line in report.not_checked)


def test_pattern_matching_no_parameter_is_said():
    report = check(*case("ok_plain"), expected={"expert.*": "typo"})
    assert any("expert.*" in line and "matches no parameter" in line for line in report.declared)


def test_optimizer_needing_a_closure_cannot_be_checked():
    model = Net()
    with pytest.raises(SetupError, match="closure"):
        check(model, torch.optim.LBFGS(model.parameters()), lambda: None, expected={})


@pytest.mark.parametrize("warmup", [-1, 10_000])
def test_warmup_steps_are_bounded(warmup):
    with pytest.raises(SetupError, match="warmup"):
        check(*case("ok_plain"), expected={}, warmup_steps=warmup)


def test_no_warmup_says_stale_gradients_were_not_checked():
    report = check(*case("ok_plain"), expected={}, warmup_steps=0)
    assert any("stale" in line for line in report.not_checked)


def test_scaler_skipping_every_step_reports_the_loss_and_what_was_skipped():
    torch.manual_seed(0)
    model = Net()
    optimizer = torch.optim.AdamW(model.parameters(), lr=1e-2)
    scaler = torch.amp.GradScaler("cpu")
    x, _ = data()

    def step():
        optimizer.zero_grad()
        loss = (-1 - model(x).abs()).sqrt().mean()  # NaN, gradients too, so the scaler skips
        scaler.scale(loss).backward()
        scaler.step(optimizer)
        scaler.update()
        return loss

    report = check(model, optimizer, step, expected={})
    assert any("loss is not finite" in f for f in report.findings)
    assert any("0 times" in f for f in report.findings)
    assert any("gradients" in line for line in report.not_checked)


# ---- what lives outside `model`


def temperature_setup():
    """A trained loss temperature that the optimizer holds and `model` does not."""
    torch.manual_seed(0)
    model, temperature = Net(), nn.Parameter(torch.ones(()))
    optimizer = torch.optim.SGD([*model.parameters(), temperature], lr=0.1)
    x, y = data()
    calls = []

    def step():
        calls.append(1)
        optimizer.zero_grad()
        F.cross_entropy(model(x) / temperature, y).backward()
        optimizer.step()

    return (model, optimizer, step), temperature, calls


def test_trained_tensor_outside_the_model_is_listed_not_reported():
    setup, _, calls = temperature_setup()
    report = check(*setup, expected={})
    assert report.findings == []
    assert any("outside `model`" in line for line in report.not_checked)
    # 3 warmup, 1 judged, 4 replays: the stale check ran
    assert len(calls) == 8 and not any("stale" in line for line in report.not_checked)


def test_tensor_outside_the_model_and_gradients_are_restored():
    (model, optimizer, step), temperature, _ = temperature_setup()
    step()
    grad = model.head.weight.grad
    assert grad is not None
    before = temperature.detach().clone(), grad.clone()
    check(model, optimizer, step, expected={})
    after = model.head.weight.grad
    assert after is not None
    assert torch.equal(temperature, before[0]) and torch.equal(after, before[1])


def two_optimizer_setup():
    torch.manual_seed(0)
    model = nn.Sequential(nn.Linear(8, 16), nn.ReLU(), nn.Linear(16, 3))
    first = torch.optim.SGD(model[0].parameters(), lr=0.1)
    second = torch.optim.AdamW(model[2].parameters(), lr=0.01)
    x, y = data()

    def step():
        first.zero_grad()
        second.zero_grad()
        F.cross_entropy(model(x), y).backward()
        first.step()
        second.step()

    return model, first, step


def test_parameters_of_a_second_optimizer_are_listed_not_reported():
    report = check(*two_optimizer_setup(), expected={})
    assert report.findings == []
    assert any("AdamW" in line and "2.weight" in line for line in report.not_checked)


@pytest.mark.parametrize("zero_grad", [True, False])
def test_several_optimizer_steps_in_one_call_cannot_be_checked(zero_grad):
    model, optimizer, inner = adamw_setup(Net())

    def step():
        for _ in range(4):
            inner()

    with pytest.raises(SetupError, match="one inner update"):
        check(model, optimizer, step, expected={})


def test_no_optimizer_step_mentions_accumulation():
    findings = check(*case("bug_no_optimizer_step"), expected={}).findings
    assert any("every k calls" in f for f in findings)


def test_state_outside_the_model_is_not_blamed_on_the_batch():
    torch.manual_seed(0)
    model, teacher = Net(), Net().requires_grad_(False)
    optimizer = torch.optim.AdamW(model.parameters(), lr=1e-2)
    x, _ = data()

    def step():
        optimizer.zero_grad()
        F.mse_loss(model(x), teacher(x)).backward()
        optimizer.step()
        with torch.no_grad():
            for t, p in zip(teacher.parameters(), model.parameters()):
                t.lerp_(p, 0.5)

    report = check(model, optimizer, step, expected={})
    assert report.findings == []
    assert any("stale" in line and "outside `model`" in line for line in report.not_checked)


# ---- the stale check


def counted(model, extra=None, clear=None):
    """A step that records its calls. `clear(model, optimizer)` replaces zero_grad."""
    optimizer = torch.optim.AdamW(model.parameters(), lr=1e-2)
    x, y = data()
    calls = []

    def step():
        calls.append(1)
        if clear:
            clear(model, optimizer)
        else:
            optimizer.zero_grad()
        loss = F.cross_entropy(model(x), y)
        if extra:
            loss = loss + extra(model)
        loss.backward()
        optimizer.step()

    return (model, optimizer, step), calls


def stale_lines(report):
    return [line for line in report.not_checked if "stale" in line]


def dropout_net():
    return nn.Sequential(nn.Linear(8, 16), nn.ReLU(), nn.Dropout(0.5), nn.Linear(16, 3))


def augment(model):
    return model[0].weight.sum() * random.random()


@pytest.mark.parametrize("build, extra", [(Net, None), (dropout_net, None), (dropout_net, augment)],
                         ids=["plain", "torch_random", "python_random"])
def test_stale_check_really_runs_on_a_fixed_batch(build, extra):
    torch.manual_seed(0)
    setup, calls = counted(build(), extra)
    report = check(*setup, expected={})
    assert report.findings == [] and stale_lines(report) == [] and len(calls) == 8


def test_noise_at_rounding_level_does_not_stop_the_stale_check():
    torch.manual_seed(0)
    noise = torch.Generator().manual_seed(1)

    def jitter(model):  # moves a gradient by about one part in ten million
        return 1e-7 * torch.rand((), generator=noise) * model.head.bias.sum()

    setup, calls = counted(Net(), jitter)
    report = check(*setup, expected={})
    assert report.findings == [] and stale_lines(report) == [] and len(calls) == 8


def test_small_share_of_the_old_gradient_is_found():
    def decay(model, optimizer):  # keeps 1% of the last gradient instead of clearing it
        for p in model.parameters():
            if p.grad is not None:
                p.grad.mul_(0.01)

    torch.manual_seed(0)
    setup, _ = counted(Net(), clear=decay)
    assert any("previous step" in f for f in check(*setup, expected={}).findings)


def test_nan_gradient_behind_a_finite_loss_is_found():
    def masked_root(model):  # forward is finite, the backward of the unused branch is NaN
        w = model.head.weight
        return torch.where(w > 1e9, torch.sqrt(w), torch.zeros_like(w)).sum()

    torch.manual_seed(0)
    setup, _ = counted(Net(), masked_root)
    findings = check(*setup, expected={}).findings
    assert any("non-finite gradient" in f and "head.weight" in f for f in findings)


def test_python_and_cuda_random_states_are_restored(monkeypatch):
    restored = []
    monkeypatch.setattr(torch.cuda, "is_available", lambda: True)
    monkeypatch.setattr(torch.cuda, "get_rng_state_all", lambda: ["cuda state"])
    monkeypatch.setattr(torch.cuda, "set_rng_state_all", restored.append)
    torch.manual_seed(0)
    setup, _ = counted(dropout_net(), augment)
    random.seed(7)
    expected = random.random()
    random.seed(7)
    check(*setup, expected={})
    assert random.random() == expected and restored[-1] == ["cuda state"]


def test_every_limit_of_a_pass_is_printed():
    report = check(*case("bug_requires_grad_left_off"), expected={})
    text = "\n".join(report.not_checked)
    for words in ("requires_grad=False", "learning-rate schedule", "other batches, devices"):
        assert words in text


# ---- buffers, bugs in the check, help


class Expanded(nn.Module):
    def __init__(self, buffer):
        super().__init__()
        self.linear = nn.Linear(8, 3)
        self.register_buffer("extra", buffer)

    def forward(self, x):
        return self.linear(x)


@pytest.mark.parametrize("buffer", [torch.ones(1, 8).expand(4, 8), torch.eye(4).to_sparse()],
                         ids=["expanded", "sparse"])
def test_expanded_and_sparse_buffers_are_supported(buffer):
    torch.manual_seed(0)
    assert check(*adamw_setup(Expanded(buffer)), expected={}).findings == []


@pytest.mark.parametrize("inside", ["grads_of", "stale_gradients"],
                         ids=["inside_the_optimizer_hook", "elsewhere"])
def test_a_bug_in_the_check_exits_3_with_a_traceback(run_cli, monkeypatch, inside):
    def broken(*args, **kwargs):
        raise RuntimeError("boom")

    monkeypatch.setattr(check_step, inside, broken)
    out = run_cli("plain.py")
    assert out.returncode == 3 and "bug in the check" in out.stderr and "Traceback" in out.stderr
    assert "step() raised" not in out.stderr


def test_help_says_what_is_left_advanced(capsys):
    with pytest.raises(SystemExit):
        main(["--help"])
    text = " ".join(capsys.readouterr().out.split())
    assert "schedulers, GradScaler and objects outside `model` are left advanced" in text


def test_frozen_tensor_the_optimizer_holds_outside_the_model_is_not_a_finding():
    torch.manual_seed(0)
    backbone, head = nn.Linear(8, 8).requires_grad_(False), Net()
    optimizer = torch.optim.SGD([*backbone.parameters(), *head.parameters()], lr=0.1)
    x, y = data()

    def step():
        optimizer.zero_grad()
        F.cross_entropy(head(backbone(x)), y).backward()
        optimizer.step()

    assert check(head, optimizer, step, expected={}).findings == []


def test_optimizer_without_a_learning_rate_cannot_be_checked():
    class Plain(torch.optim.Optimizer):
        def __init__(self, params):
            super().__init__(params, {})

        def step(self, closure=None):
            raise AssertionError("the check must stop before any step")

    model = Net()
    with pytest.raises(SetupError, match="'lr'"):
        check(model, Plain(model.parameters()), lambda: None, expected={})


def test_help_says_what_is_not_restored(capsys):
    with pytest.raises(SystemExit):
        main(["--help"])
    text = " ".join(capsys.readouterr().out.split())
    assert "including tensors the optimizer holds outside `model`" in text
    assert "another optimizer's state and other parameters outside `model` are not" in text


def test_model_created_under_inference_mode_cannot_be_checked():
    with torch.inference_mode():
        model = Net()
    optimizer = torch.optim.SGD(model.parameters(), lr=0.1)
    with pytest.raises(SetupError, match="inference_mode"):
        check(model, optimizer, lambda: None, expected={})
