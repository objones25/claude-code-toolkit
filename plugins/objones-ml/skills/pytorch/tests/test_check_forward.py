"""check_forward.py: planted bugs are found, correct models pass, limits are stated."""

import random
import subprocess
import sys

import forward_cases
import pytest
import torch
from _load import SetupError
from check_forward import check, main
from cli import SCRIPTS, TESTS, runner
from forward_cases import Attn, ids, pad_right
from torch import nn

CAUGHT = ["view_heads", "no_pad_mask", "off_by_one_causal", "softmax_dim", "functional_dropout",
          "batch_mean", "mean_pool_over_padding", "reshape_instead_of_transpose",
          "bn_running_stats_off"]

FIXTURES = {
    "batch_of_one.py": """
import torch

def setup():
    return {"model": torch.nn.Identity(), "inputs": {"input": torch.randn(1, 4)}}
""",
    "good.py": "import sys\nsys.path.insert(0, TESTS_DIR)\n"
               "from forward_cases import ok_causal_lm as setup\n",
    "bad.py": "import sys\nsys.path.insert(0, TESTS_DIR)\n"
              "from forward_cases import bug_batch_mean as setup\n",
    "not_a_dict.py": "def setup():\n    return ()\n",
    "forward_raises.py": """
import torch

class Bad(torch.nn.Module):
    def forward(self, x):
        raise RuntimeError("shapes do not match")

def setup():
    return {"model": Bad(), "inputs": {"x": torch.randn(2, 4)}}
""",
}


@pytest.fixture
def run_cli(tmp_path, monkeypatch, capsys):
    return runner(main, FIXTURES, tmp_path, monkeypatch, capsys)


def case(name):
    return getattr(forward_cases, name)()


@pytest.mark.parametrize("name", CAUGHT)
def test_planted_bug_is_found(name):
    assert check(case(f"bug_{name}")).findings


@pytest.mark.parametrize("name", ["causal_lm", "bidirectional", "cnn_bn", "torch_encoder"])
def test_correct_model_has_no_findings(name):
    assert check(case(f"ok_{name}")).findings == []


@pytest.mark.parametrize("name, key", [("transductive", "batch"), ("lazy_cache", "state")])
def test_intended_behavior_passes_once_declared(name, key):
    spec = case(f"ok_{name}")
    assert check(spec).findings
    report = check(spec | {"expected": {key: "by design"}})
    assert report.findings == [] and any("by design" in line for line in report.declared)


def test_missing_padded_and_causal_inputs_are_listed_as_not_checked():
    spec = {k: v for k, v in case("ok_causal_lm").items() if k in ("model", "inputs")}
    assert {"padding", "causality"} <= {line.split(":")[0] for line in check(spec).not_checked}


def test_single_sample_batch_exits_2(run_cli):
    out = run_cli("batch_of_one.py")
    assert out.returncode == 2 and "at least 2" in out.stderr


def test_exit_codes_and_output(run_cli):
    good, bad = run_cli("good.py"), run_cli("bad.py")
    assert good.returncode == 0 and "Not checked:" in good.stdout
    assert bad.returncode == 1 and "FAIL" in bad.stdout


def test_error_in_the_model_exits_2_with_one_line(run_cli):
    out = run_cli("forward_raises.py")
    assert out.returncode == 2 and "shapes do not match" in out.stderr
    assert len(out.stderr.strip().splitlines()) == 1


def test_runs_as_a_program(tmp_path):
    file = tmp_path / "setup_file.py"
    file.write_text(f"import sys\nsys.path.insert(0, {str(TESTS)!r})\n"
                    "from forward_cases import bug_off_by_one_causal as setup\n")
    out = subprocess.run([sys.executable, str(SCRIPTS / "check_forward.py"), str(file)],
                         capture_output=True, text=True, cwd=tmp_path, timeout=60, check=False)
    assert out.returncode == 1 and "before position" in out.stdout, out.stderr


def test_help_lists_the_known_miss(capsys):
    with pytest.raises(SystemExit):
        main(["--help"])
    assert "only in training mode" in " ".join(capsys.readouterr().out.split())


def test_findings_name_the_input():
    findings = check(case("bug_off_by_one_causal")).findings
    assert any("ids" in f and "position" in f for f in findings)


class MaskPositions(Attn):
    """Positions counted from the mask, so left padding does not shift them."""

    def positions(self, mask):
        return (mask.cumsum(1) - 1).clamp(min=0)


def left_padded_spec(model):
    x = pad_right(ids(), 0)
    x[1, :3] = 0  # an uneven batch, padded on the left
    longer = nn.functional.pad(x, (4, 0))
    return {"model": model, "inputs": {"ids": x, "mask": x != 0},
            "padded": {"ids": longer, "mask": longer != 0}}


def test_left_padding_is_compared_from_the_end():
    torch.manual_seed(0)
    assert check(left_padded_spec(MaskPositions(causal=False))).findings == []
    torch.manual_seed(0)
    assert check(left_padded_spec(Attn(causal=False))).findings  # positions shift


def test_nan_at_masked_positions_is_listed():
    torch.manual_seed(0)
    report = check(left_padded_spec(MaskPositions(causal=True)))
    assert report.findings == []
    assert any("NaN" in line for line in report.not_checked)


def test_per_position_output_of_torch_encoder_with_uneven_batch():
    # in eval mode nn.TransformerEncoder may cut the output to the longest real length
    spec = forward_cases.encoder("none")
    x = spec["inputs"]["ids"].clone()
    x[0, 5:] = 0
    x[1:, 7:] = 0
    long = pad_right(x)
    spec |= {"inputs": {"ids": x, "pad": x == 0}, "padded": {"ids": long, "pad": long == 0}}
    assert check(spec).findings == []


class Lengths(nn.Module):
    """Takes an integer length per sample, which random values would make invalid."""

    def forward(self, x, lengths):
        assert ((lengths >= 1) & (lengths <= x.shape[1])).all()
        keep = torch.arange(x.shape[1])[None] < lengths[:, None]
        return (x * keep).sum(1) / lengths


def test_other_samples_are_replaced_with_valid_inputs():
    torch.manual_seed(0)
    inputs = {"x": torch.randn(3, 6), "lengths": torch.tensor([6, 2, 4])}
    assert check({"model": Lengths(), "inputs": inputs}).findings == []


def test_cache_filled_on_the_first_call_is_not_reported():
    class Cached(nn.Module):
        def __init__(self):
            super().__init__()
            self.register_buffer("table", torch.zeros(0), persistent=False)

        def forward(self, x):
            if self.table.numel() < x.shape[1]:
                self.table = torch.linspace(0, 1, x.shape[1])
            return x + self.table[: x.shape[1]]

    torch.manual_seed(0)
    assert check({"model": Cached(), "inputs": {"x": torch.randn(3, 6)}}).findings == []


def test_low_precision_rounding_is_tolerated():
    class Rounds(nn.Module):
        def forward(self, x):
            wobble = 1.0 + (x.shape[1] % 8) / 128  # one bfloat16 step with longer inputs
            return (torch.ones(x.shape[0], 1) * wobble).to(torch.bfloat16)

    x = torch.randn(3, 8)
    spec = {"model": Rounds(), "inputs": {"x": x}, "padded": {"x": pad_right(x, 1, 0.0)}}
    assert check(spec).findings == []


def test_model_random_state_and_mode_are_left_as_found():
    spec = case("ok_lazy_cache")
    model = spec["model"].train()
    torch.manual_seed(5)
    random.seed(5)
    expected = torch.rand(3), random.random()
    torch.manual_seed(5)
    random.seed(5)
    check(spec)
    assert torch.equal(torch.rand(3), expected[0]) and random.random() == expected[1]
    assert model.training and model.calls.item() == 0


@pytest.mark.parametrize("change, words", [
    ({"casual": ("ids", 30)}, "casual"),
    ({"expected": {"padding": "x"}}, "padding"),
    ({"causal": ("tokens", 30)}, "tokens"),
    ({"causal": "ids"}, "causal"),
    ({"inputs": {"ids": torch.tensor(1)}}, "batch first"),
    ({"output": lambda out: out.flatten(0, 1)}, "output"),
    ({"output": lambda out: (out, out)}, "output"),
    ({"output": lambda out: out * float("nan")}, "NaN"),
])
def test_bad_specs_cannot_be_checked(change, words):
    with pytest.raises(SetupError, match=words):
        check(case("ok_causal_lm") | change)


def test_identical_samples_cannot_be_checked():
    spec = {"model": nn.Identity(), "inputs": {"input": torch.ones(3, 4)}}
    with pytest.raises(SetupError, match="identical"):
        check(spec)


def test_padded_that_is_not_longer_is_not_checked():
    spec = case("ok_causal_lm")
    spec["padded"] = spec["inputs"]
    assert any(line.startswith("padding:") for line in check(spec).not_checked)


def test_integer_outputs_are_compared_exactly():
    class Lengthwise(nn.Module):
        def forward(self, x):  # token ids that move by one when the input gets longer
            return torch.full((x.shape[0], 1), 30000 + (x.shape[1] > 6))

    x = torch.randn(3, 6)
    spec = {"model": Lengthwise(), "inputs": {"x": x}, "padded": {"x": pad_right(x, 2, 0.0)}}
    assert check(spec).findings


def test_float_inputs_with_a_valid_range_can_still_be_checked():
    class Timesteps(nn.Module):
        def forward(self, x, t):
            assert ((t >= 0) & (t <= 1)).all(), "t must be in [0, 1]"
            return x * t[:, None]

    torch.manual_seed(0)
    inputs = {"x": torch.randn(3, 4), "t": torch.tensor([0.1, 0.5, 0.9])}
    assert check({"model": Timesteps(), "inputs": inputs}).findings == []


@pytest.mark.skipif(not torch.backends.mps.is_available(), reason="needs MPS")
def test_model_on_another_device_can_be_checked():
    torch.manual_seed(0)
    mps_random = torch.mps.get_rng_state()
    model = nn.Linear(4, 4).to("mps")
    x = torch.randn(3, 4).to("mps")
    assert check({"model": model, "inputs": {"input": x}}).findings == []
    assert torch.equal(torch.mps.get_rng_state(), mps_random)


def test_batch_maximum_is_found_although_copying_a_sample_keeps_it():
    class OverBatch(nn.Module):
        def forward(self, x):
            return x - x.amax(0)

    torch.manual_seed(0)
    x = torch.randn(3, 8)
    x[1] += 10  # the only sample that sets the maximum, and never the one replaced
    assert check({"model": OverBatch(), "inputs": {"x": x}}).findings


def test_setup_that_does_not_return_a_dict_exits_2(run_cli):
    out = run_cli("not_a_dict.py")
    assert out.returncode == 2 and "must return a dict" in out.stderr


def test_model_that_writes_into_its_inputs_is_compared_on_fresh_copies():
    class InPlace(nn.Module):
        def forward(self, x):
            return x.mul_(2)

    x = torch.arange(12.0).reshape(3, 4)
    assert check({"model": InPlace(), "inputs": {"x": x}}).findings == []
    assert torch.equal(x, torch.arange(12.0).reshape(3, 4))
