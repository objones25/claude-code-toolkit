"""check_forward.py: planted bugs are found, correct models pass, limits are stated."""

import random
import subprocess
import sys

import check_forward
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
    "declared_batch.py": """
import sys
sys.path.insert(0, TESTS_DIR)
from forward_cases import ok_transductive

def setup():
    return ok_transductive() | {"expected": {"batch": "attends across the batch"}}
""",
    "valid.py": """
import sys
sys.path.insert(0, TESTS_DIR)
from forward_cases import ok_causal_lm

def setup():
    return ok_causal_lm() | {"valid": "mask"}
""",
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
            return (x[:, :1] * wobble).to(torch.bfloat16)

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


# ---- probes that cannot show anything


def test_leaks_behind_a_zero_initialised_head_are_found():
    class ZeroHead(nn.Module):
        """Mixes the batch and looks ahead, but every output is zero."""

        def __init__(self):
            super().__init__()
            self.emb, self.head = nn.Embedding(30, 16), nn.Linear(16, 30)
            nn.init.zeros_(self.head.weight)
            nn.init.zeros_(self.head.bias)

        def forward(self, ids):
            h = self.emb(ids)
            return self.head(h - h.mean(0) + h.mean(1, keepdim=True))

    torch.manual_seed(0)
    x = ids()
    spec = {"model": ZeroHead(), "inputs": {"ids": x}, "causal": ("ids", 30),
            "padded": {"ids": pad_right(x)}}
    assert len(check(spec).findings) == 3
    spec["model"].head.requires_grad_(False)  # frozen at zero is left alone
    with pytest.raises(SetupError, match="changed no output"):
        check(spec)


class SecondInput(nn.Module):
    def forward(self, tag, x):
        return x


@pytest.mark.parametrize("tags, x, causal, unchecked", [
    (torch.arange(3), torch.ones(3, 5), "x", "batch independence:"),
    (torch.arange(15).reshape(3, 5), torch.randn(3, 5), "tag", "causality:"),
])
def test_probe_that_had_no_effect_is_listed(tags, x, causal, unchecked):
    torch.manual_seed(0)
    spec = {"model": SecondInput(), "inputs": {"tag": tags, "x": x}, "causal": (causal, None)}
    report = check(spec)
    assert report.findings == []
    assert any(line.startswith(unchecked) for line in report.not_checked)


# ---- left padding and the validity mask


class AdditiveMask(Attn):
    """Left-padded causal LM with a finite mask value: only pad outputs depend on padding."""

    def __init__(self, diagonal=0):
        super().__init__()
        self.diagonal = diagonal

    def forward(self, ids, mask):
        T = ids.shape[1]
        x = self.emb(ids) + self.pos((mask.long().cumsum(1) - 1).clamp(min=0))
        q, k, v = self.qkv(x).chunk(3, -1)
        allow = mask[:, None, :] & torch.ones(T, T, dtype=torch.bool).tril(self.diagonal)
        score = (q @ k.transpose(1, 2) / 4).masked_fill(~allow, torch.finfo(x.dtype).min)
        return self.out(x + score.softmax(-1) @ v)


def additive_spec(diagonal=0):
    torch.manual_seed(0)
    spec = left_padded_spec(AdditiveMask(diagonal))
    return spec | {"causal": ("ids", 30)}


def test_differences_only_at_padding_name_the_valid_key():
    findings = check(additive_spec()).findings
    assert findings and all('name the mask in "valid"' in f for f in findings)


def test_valid_mask_leaves_out_the_outputs_at_padding():
    report = check(additive_spec() | {"valid": "mask"})
    assert report.findings == []
    assert any("valid" in line and "'mask'" in line for line in report.declared)
    assert "outputs where 'mask' is 0" in report.not_checked


def test_valid_mask_does_not_hide_a_leak_into_real_positions():
    findings = check(additive_spec(diagonal=1) | {"valid": "mask"}).findings
    assert any("before position" in f for f in findings)
    assert not any('"valid"' in f for f in findings)


@pytest.mark.parametrize("valid, words", [("nothing", "nothing"), (3, "valid")])
def test_bad_valid_key_cannot_be_checked(valid, words):
    with pytest.raises(SetupError, match=words):
        check(case("ok_causal_lm") | {"valid": valid})


# ---- sampling in eval mode


class Sampler(nn.Module):
    def __init__(self):
        super().__init__()
        self.linear = nn.Linear(4, 4)

    def forward(self, x):
        h = self.linear(x)
        return h + torch.randn_like(h)


def test_sampling_in_eval_is_found_and_names_the_repeat_key():
    findings = check({"model": Sampler(), "inputs": {"x": torch.randn(3, 4)}}).findings
    assert any("repeat" in f for f in findings)


def test_declared_sampling_passes_and_says_what_is_unreliable():
    torch.manual_seed(0)
    spec = {"model": Sampler(), "inputs": {"x": torch.randn(3, 6, 4)},
            "padded": {"x": torch.randn(3, 9, 4)}, "expected": {"repeat": "a VAE"}}
    spec["padded"]["x"][:, :6] = spec["inputs"]["x"]
    report = check(spec)
    assert report.findings == []
    assert any("repeat: a VAE" in line for line in report.declared)
    text = " ".join(report.not_checked)
    assert "dropout" in text and any(line.startswith("padding:") for line in report.not_checked)


def test_pass_line_does_not_deny_a_declared_dependence(run_cli):
    out = run_cli("declared_batch.py")
    assert out.returncode == 0 and "did not depend" not in out.stdout
    assert "beyond the declarations" in out.stdout


# ---- leaks that need a particular probe


class LastSampleLeaks(nn.Module):
    def forward(self, x):
        return torch.cat([x[:-1] + x[-1:], x[-1:]])


def test_every_end_of_the_batch_is_replaced():
    torch.manual_seed(0)
    assert check({"model": LastSampleLeaks(), "inputs": {"x": torch.randn(3, 4)}}).findings


class OnePositionSeesTheNext(nn.Module):
    def __init__(self, position):
        super().__init__()
        self.position = position

    def forward(self, x):
        out = x.clone()
        out[:, self.position] += x[:, self.position + 1]
        return out


@pytest.mark.parametrize("position", [0, 6])
def test_leak_next_to_either_end_is_found(position):
    torch.manual_seed(0)
    spec = {"model": OnePositionSeesTheNext(position), "inputs": {"x": torch.randn(3, 8)},
            "causal": ("x", None)}
    assert any("before position" in f for f in check(spec).findings)


class FaintLeak(nn.Module):
    def forward(self, x):
        return x + 1e-3 * x.mean(0)


def test_faint_batch_leak_is_found():
    torch.manual_seed(0)
    assert check({"model": FaintLeak(), "inputs": {"x": torch.randn(3, 4)}}).findings


def test_state_is_put_back_between_forwards():
    class Drifting(nn.Module):
        def __init__(self):
            super().__init__()
            self.register_buffer("calls", torch.zeros(1))

        def forward(self, x):
            self.calls += 1
            return x + self.calls

    torch.manual_seed(0)
    spec = {"model": Drifting(), "inputs": {"x": torch.randn(3, 4)},
            "expected": {"state": "counts calls"}}
    assert check(spec).findings == []


def test_result_does_not_depend_on_the_callers_seed():
    spec = case("bug_bn_running_stats_off")  # float inputs, so the replaced sample gets noise
    torch.manual_seed(1)
    first = check(spec).findings
    torch.manual_seed(2)
    assert check(spec).findings == first


def test_every_limit_of_a_pass_is_printed():
    spec = case("ok_transductive") | {"expected": {"batch": "by design"}}
    text = "\n".join(check(spec).not_checked)
    for words in ("causality:", "padding:", "batch independence: declared", "training mode:",
                  "other inputs, lengths"):
        assert words in text


# ---- buffers, inputs, bugs in the check, help


class Buffered(nn.Module):
    def __init__(self, buffer):
        super().__init__()
        self.register_buffer("extra", buffer)

    def forward(self, x):
        return x * 2


@pytest.mark.parametrize("buffer", [torch.ones(1, 4).expand(8, 4), torch.eye(4).to_sparse()],
                         ids=["expanded", "sparse"])
def test_expanded_and_sparse_buffers_are_supported(buffer):
    torch.manual_seed(0)
    assert check({"model": Buffered(buffer), "inputs": {"x": torch.randn(3, 4)}}).findings == []


@pytest.mark.parametrize("start, new", [
    (torch.ones(1, 4).expand(8, 4), lambda old: (old[:1] + 1).expand(8, 4)),
    (torch.eye(4).to_sparse(), lambda old: old * 2),
], ids=["expanded", "sparse"])
def test_replaced_buffer_is_reported_and_put_back(start, new):
    class Rebinds(Buffered):
        def forward(self, x):
            self.extra = new(self.extra)
            return x * 2

    model = Rebinds(start)
    findings = check({"model": model, "inputs": {"x": torch.randn(3, 4)}}).findings
    assert any("extra" in f for f in findings)
    assert torch.equal(model.extra.to_dense(), start.to_dense())


def test_list_inputs_are_told_to_be_wrapped():
    with pytest.raises(SetupError, match="wrap"):
        check({"model": nn.Identity(), "inputs": {"images": [torch.rand(3, 4, 4)] * 2}})


def test_a_bug_in_the_check_exits_3_with_a_traceback(run_cli, monkeypatch):
    def broken(*args, **kwargs):
        raise RuntimeError("boom")

    monkeypatch.setattr(check_forward, "mismatch", broken)
    out = run_cli("good.py")
    assert out.returncode == 3 and "bug in the check" in out.stderr and "Traceback" in out.stderr


def test_help_names_the_per_sample_rule(capsys):
    with pytest.raises(SystemExit):
        main(["--help"])
    text = " ".join(capsys.readouterr().out.split())
    assert "[T, T]" in text and "wrap" in text and "list" in text


def test_pass_line_with_a_valid_mask_does_not_deny_the_ignored_dependence(run_cli):
    out = run_cli("valid.py")
    assert out.returncode == 0 and "did not depend" not in out.stdout
    assert "beyond the declarations" in out.stdout


# ---- branches that start at or near zero


class Gated(nn.Module):
    """A residual attention branch behind a gate, as in ReZero or LayerScale."""

    def __init__(self, gate, causal):
        super().__init__()
        self.emb, self.query = nn.Embedding(30, 16), nn.Linear(16, 16)
        self.gate = nn.Parameter(torch.full((16,), gate))
        self.head = nn.Linear(16, 30)
        nn.init.zeros_(self.query.bias)
        self.causal = causal

    def forward(self, ids):
        h = self.emb(ids)
        q = self.query(h)
        score = q @ q.transpose(1, 2)
        if self.causal:
            later = torch.ones_like(score, dtype=torch.bool).triu(1)
            score = score.masked_fill(later, float("-inf"))
        return self.head(h + self.gate * (score.softmax(-1) @ q))


def gated(gate, causal=False):
    torch.manual_seed(0)
    x = ids()
    return {"model": Gated(gate, causal), "inputs": {"ids": x}, "causal": ("ids", 30),
            "padded": {"ids": pad_right(x)}}


@pytest.mark.parametrize("gate", [0.0, 1e-6])
def test_leak_behind_a_small_gate_is_found(gate):
    spec = gated(gate)
    report = check(spec)
    assert any("before position" in f for f in report.findings)
    assert any("random values" in line and "gate" in line and "bias" not in line
               for line in report.declared)
    assert torch.equal(spec["model"].gate, torch.full((16,), gate))


@pytest.mark.parametrize("gate", [0.0, 1e-6])
def test_correct_model_with_a_small_gate_passes(gate):
    assert check(gated(gate, causal=True)).findings == []


def test_parameters_are_put_back_when_the_check_cannot_run():
    spec = gated(0.0)
    spec["inputs"] = {"ids": torch.ones(3, 8, dtype=torch.long)}
    del spec["causal"], spec["padded"]
    with pytest.raises(SetupError, match="identical"):
        check(spec)
    assert torch.equal(spec["model"].gate, torch.zeros(16))


def test_ordinary_parameters_are_not_touched():
    assert not any("random values" in line for line in check(case("ok_causal_lm")).declared)


# ---- small outputs


class Scaled(nn.Module):
    def __init__(self, leak):
        super().__init__()
        self.linear = nn.Linear(4, 4)
        self.leak = leak

    def forward(self, x):
        y = self.linear(x) * 1e-12
        return y + self.leak * y.mean(0)


@pytest.mark.parametrize("leak, found", [(0.0, False), (0.5, True)])
def test_very_small_outputs_are_compared_at_their_own_scale(leak, found):
    torch.manual_seed(0)
    report = check({"model": Scaled(leak), "inputs": {"x": torch.randn(3, 4)}})
    assert bool(report.findings) == found


class Constant(nn.Module):
    def forward(self, x):
        return (x * 0).argmax(-1) + 3


def test_no_effect_message_gives_the_size_and_asks_for_logits():
    with pytest.raises(SetupError) as error:
        check({"model": Constant(), "inputs": {"x": torch.randn(3, 4)}})
    assert "at most 3" in str(error.value) and "logits, not an argmax" in str(error.value)


# ---- the validity mask


def test_inverted_valid_mask_cannot_be_checked():
    spec = additive_spec()
    for key in ("inputs", "padded"):
        spec[key] = spec[key] | {"pad": ~spec[key]["mask"]}

    class Both(AdditiveMask):
        def forward(self, ids, mask, pad=None):
            return super().forward(ids, mask)

    torch.manual_seed(0)
    with pytest.raises(SetupError, match="inverted") as error:
        check(spec | {"model": Both(), "valid": "pad"})
    assert "wrap the model in a module" in str(error.value)


class Pooled(nn.Module):
    def __init__(self):
        super().__init__()
        self.emb, self.head = nn.Embedding(30, 16), nn.Linear(16, 4)

    def forward(self, ids, mask):
        return self.head(self.emb(ids).mean(1))


def test_valid_on_a_pooled_output_cannot_be_checked():
    torch.manual_seed(0)
    x = ids()
    spec = {"model": Pooled(), "inputs": {"ids": x, "mask": x != 0}, "valid": "mask"}
    with pytest.raises(SetupError, match="time"):
        check(spec)


def test_findings_without_valid_mention_it_and_batch_findings_do_not():
    assert all('"valid"' in f for f in check(case("bug_off_by_one_causal")).findings)
    assert not any('"valid"' in f for f in check(case("bug_reshape_instead_of_transpose")).findings)


def test_batch_control_ignores_a_change_of_mask_alone():
    class MaskOnly(nn.Module):
        def forward(self, ids, mask):
            return mask[..., None].float()

    x = ids()
    x[1, 5:] = 0
    spec = {"model": MaskOnly(), "inputs": {"ids": x, "mask": x != 0}, "valid": "mask"}
    with pytest.raises(SetupError, match="changed no output"):
        check(spec)


def test_declared_sampling_with_python_random_is_reseeded():
    class Jitter(nn.Module):
        def forward(self, x):
            return x + random.random()

    spec = {"model": Jitter(), "inputs": {"x": torch.randn(3, 4)},
            "expected": {"repeat": "test-time jitter"}}
    assert check(spec).findings == []


def test_help_states_the_remaining_limits(capsys):
    with pytest.raises(SystemExit):
        main(["--help"])
    text = " ".join(capsys.readouterr().out.split())
    for words in ("set to small random values", "much larger values", "pooled",
                  "depend on each sample's length"):
        assert words in text


def test_low_precision_noise_on_a_value_near_zero_is_tolerated():
    class NearZero(nn.Module):
        def forward(self, x):
            noise = torch.full((x.shape[0],), (x.shape[1] % 8) / 512)  # rounding beside ~1
            return torch.stack([x[:, 0], noise], 1).to(torch.bfloat16)

    x = torch.tensor([1.0, 1.5, 2.0])[:, None].repeat(1, 8)
    spec = {"model": NearZero(), "inputs": {"x": x}, "padded": {"x": pad_right(x, 1, 0.0)}}
    assert check(spec).findings == []


def test_lazy_module_the_forward_never_calls_is_left_alone():
    class Unused(nn.Module):
        def __init__(self):
            super().__init__()
            self.never, self.used = nn.LazyLinear(4), nn.Linear(4, 4)

        def forward(self, x):
            return self.used(x)

    assert check({"model": Unused(), "inputs": {"x": torch.randn(3, 4)}}).findings == []


def test_padding_row_of_a_zero_embedding_stays_zero():
    class Summed(nn.Module):
        def __init__(self):
            super().__init__()
            self.embed = nn.Embedding(12, 4, padding_idx=0)
            nn.init.zeros_(self.embed.weight)

        def forward(self, x):
            return self.embed(x).sum(1)

    x = torch.tensor([[1, 2, 3], [4, 5, 0]])
    model = Summed()
    report = check({"model": model, "inputs": {"x": x}, "padded": {"x": pad_right(x, 2, 0)}})
    assert report.findings == []
    assert any("embed.weight" in line for line in report.declared)
    assert not model.embed.weight.any()


def test_table_cached_from_a_zero_parameter_on_the_first_call_is_not_flagged():
    class Cached(nn.Module):
        def __init__(self):
            super().__init__()
            self.freq, self.table = nn.Parameter(torch.zeros(1)), None

        def forward(self, x):
            if self.table is None or len(self.table) < x.shape[1]:
                self.table = self.freq * torch.arange(x.shape[1])
            return x + self.table[: x.shape[1]]

    x = torch.randn(3, 4)
    spec = {"model": Cached(), "inputs": {"x": x}, "padded": {"x": pad_right(x, 2, 0.0)}}
    assert check(spec).findings == []


def test_zero_weight_that_appears_on_the_first_call_is_still_woken():
    class ZeroLazy(nn.LazyLinear):
        def reset_parameters(self):
            # Linear's constructor also calls this, before there is a bias.
            if self.bias is not None and not self.has_uninitialized_params():
                nn.init.zeros_(self.weight)
                nn.init.zeros_(self.bias)

    class Leak(nn.Module):
        def __init__(self):
            super().__init__()
            self.main, self.side = nn.Linear(4, 4), ZeroLazy(4)

        def forward(self, x):
            return self.main(x) + self.side(x.mean(0, keepdim=True))

    findings = check({"model": Leak(), "inputs": {"x": torch.randn(3, 4)}}).findings
    assert len(findings) == 1 and "other samples" in findings[0]


def test_help_names_the_gates_and_differences_that_are_missed(capsys):
    with pytest.raises(SystemExit):
        main(["--help"])
    text = " ".join(capsys.readouterr().out.split())
    for phrase in ("in a buffer", "a frozen parameter", '"bias" in its name',
                   "sigmoid or log scale", "3% in bfloat16", "0.4% in float16"):
        assert phrase in text


@pytest.mark.parametrize("kind", ["parameter", "buffer"])
def test_model_created_under_inference_mode_cannot_be_checked(kind):
    with torch.inference_mode():
        model = nn.Linear(4, 4)
        if kind == "buffer":
            state = model.state_dict()
    if kind == "buffer":
        model = nn.Linear(4, 4)
        with torch.inference_mode():
            model.register_buffer("count", state["bias"].clone())
    with pytest.raises(SetupError, match="inference_mode"):
        check({"model": model, "inputs": {"input": torch.randn(3, 4)}})
