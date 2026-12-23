"""Check that a model's eval-mode forward keeps samples, padding and positions apart.

usage: python check_forward.py FILE.py[:setup]

setup() returns a dict:
  model     the nn.Module
  inputs    dict passed as model(**inputs). Tensors are batch first, with at least 2
            different samples; other values are passed unchanged.
  output    optional: function(raw output) -> tensor [batch, ...]
  causal    optional: (input name, vocabulary size or None). The output [batch, time, ...]
            at time t must not depend on that input after t.
  padded    optional: `inputs` with extra padding, and the mask saying so. Outputs at the
            original positions must not change (compared from the start and from the end,
            so either padding side works).
  expected  optional: {"batch": reason} if samples are meant to see each other,
            {"state": reason} if eval forward is meant to change buffers or weights.

If outputs at padding positions mean nothing and may vary, zero them in a wrapper module.
Use a batch with samples of different lengths: padding bugs hide in an even one.

Exit 0 pass, 1 findings, 2 could not check.
"""

import argparse
import sys

import torch
from _load import (
    Report,
    SetupError,
    call_user,
    emit,
    load_setup,
    preserved,
    restore,
    shorten,
    snapshot,
)

KNOWN_MISSES = """\
known misses (a pass says nothing about these):
  - a leak that happens only in training mode (the forward runs in eval mode)
  - cached generation that disagrees with the full forward
  - a leak that these inputs, lengths and cut positions do not happen to show
"""

SPEC_KEYS = {"model", "inputs", "output", "causal", "padded", "expected"}
EXPECTED_KEYS = {"batch", "state"}
ATOL, RTOL = 1e-5, 1e-4
# Another input shape picks other kernels, so results move by a few units of precision.
ULPS = 4


def validate(spec) -> None:
    if unknown := sorted(set(spec) - SPEC_KEYS):
        raise SetupError(f"unknown keys from setup(): {shorten(unknown)}")
    if not isinstance(spec.get("model"), torch.nn.Module):
        raise SetupError("setup() must give a torch.nn.Module as 'model'")
    expected = spec.get("expected", {})
    if not isinstance(expected, dict) or set(expected) - EXPECTED_KEYS or not all(expected.values()):
        raise SetupError(f"expected takes only 'batch' and 'state', each with a reason: {expected}")
    causal = spec.get("causal", ("", None))
    if not (isinstance(causal, (tuple, list)) and len(causal) == 2 and isinstance(causal[0], str)
            and (causal[1] is None or isinstance(causal[1], int))):
        raise SetupError(f"causal must be (input name, vocabulary size or None), got {causal!r}")
    for key in ("inputs", "padded"):
        if key in spec:
            batch_size(spec[key], key)
    if "padded" in spec and batch_size(spec["padded"], "padded") != batch_size(spec["inputs"],
                                                                              "inputs"):
        raise SetupError("'padded' must hold the same samples as 'inputs'")


def batch_size(inputs, key) -> int:
    if not isinstance(inputs, dict):
        raise SetupError(f"'{key}' must be a dict of the model's keyword arguments")
    sizes = {k: v.shape[0] if v.ndim else 0 for k, v in inputs.items() if torch.is_tensor(v)}
    scalar = any(v.ndim == 0 for v in inputs.values() if torch.is_tensor(v))
    if not sizes or scalar or len(set(sizes.values())) != 1:
        raise SetupError(f"'{key}' needs tensors that are all batch first, got first dimensions "
                         f"{sizes}; bind shared tensors in a wrapper module")
    size = next(iter(sizes.values()))
    if size < 2:
        raise SetupError("need a batch of at least 2 to tell samples apart")
    return size


class Forward:
    """Runs the model, and returns it to `reference` after each call."""

    def __init__(self, spec):
        self.model = spec["model"]
        self.pick = spec.get("output", lambda out: out)
        self.size = batch_size(spec["inputs"], "inputs")
        self.reference: dict | None = None

    def __call__(self, inputs, during):
        # A model that writes into its inputs must not change what the next call is given.
        inputs = {k: v.clone() if torch.is_tensor(v) else v for k, v in inputs.items()}
        with torch.no_grad():
            raw = call_user(f"the model ({during})", self.model, **inputs)
            out = call_user("output()", self.pick, raw)
        if not torch.is_tensor(out):
            raise SetupError(f"the model output is a {type(out).__name__}: add an 'output' "
                             "function that returns a tensor")
        if not out.ndim or out.shape[0] != self.size:
            raise SetupError(f"output shape {tuple(out.shape)} is not batch first: add an "
                             "'output' function that returns [batch, ...]")
        out = out.detach().clone()
        if self.reference is not None:
            restore(self.model, self.reference)
        return out


def mismatch(a, b):
    """None if `b` agrees with `a`, else where and by how much it differs.

    Where lengths differ, the common part is compared from the start and from the end.
    """
    if a.ndim != b.ndim:
        return f"shape {tuple(a.shape)} became {tuple(b.shape)}"
    rtol = atol = 0.0  # token ids and masks have to be equal
    if a.dtype.is_floating_point:
        eps = torch.finfo(a.dtype).eps
        rtol, atol = max(RTOL, ULPS * eps), max(ATOL, ULPS * eps)
    worst = None
    for from_end in (False, True):
        x, y = a, b
        for dim in range(1, a.ndim):
            length = min(a.shape[dim], b.shape[dim])
            x = x.narrow(dim, x.shape[dim] - length if from_end else 0, length)
            y = y.narrow(dim, y.shape[dim] - length if from_end else 0, length)
        x, y = x.cpu().double(), y.cpu().double()  # MPS has no float64
        bad = ~torch.isclose(x, y, rtol=rtol, atol=atol, equal_nan=True)
        if not bad.any():
            return None
        if worst is None or bad.sum() < worst[0]:
            largest = (x - y).abs()[bad].nan_to_num(nan=float("inf")).max()
            where = bad.nonzero()[0].tolist()
            worst = (bad.sum(), f"max difference {largest:.3g}, first at output index {where}")
        if a.shape == b.shape:
            break
    return worst[1]


def state_changed(before, after) -> bool:
    if before.shape != after.shape:
        return True
    return not ((before == after) | (before.isnan() & after.isnan())).all()


def scramble(x, vocab, name):
    """Other values of the same shape and type, for positions the past must not see."""
    if x.is_floating_point():
        spread = x[x.isfinite()].std() if x.isfinite().sum() > 1 else 0.0
        return x + torch.randn_like(x) * (spread + 1.0)
    high = vocab or int(x.max()) + 1
    if x.dtype == torch.bool or high < 2:
        raise SetupError(f"causal input '{name}' needs token ids or floating values")
    return (x + torch.randint_like(x, 1, high)) % high


def replace_sample(inputs, j, donor, noise):
    """`inputs` with sample j replaced by the donor's, which is a valid input by construction."""
    other = {}
    for name, value in inputs.items():
        if torch.is_tensor(value):
            value = value.clone()
            value[j] = value[donor]
            # Noise as well, for statistics that a repeated sample would leave unchanged.
            # Not for 0/1 or infinite values, which are masks.
            if noise and value.is_floating_point() and value.isfinite().all() and \
                    not ((value == 0) | (value == 1)).all():
                value[j] += torch.randn_like(value[j]) * (value.std() + 1.0)
        other[name] = value
    return other


def check_batch(forward, inputs, base):
    """Change one sample and see whether the others' outputs move."""
    tensors = [v for v in inputs.values() if torch.is_tensor(v)]
    replaced = False
    for j in (0, forward.size - 1):
        donor = next((k for k in range(forward.size) if any(
            not torch.equal(v[j], v[k]) for v in tensors)), None)
        if donor is None:
            continue
        replaced = True
        try:
            out = forward(replace_sample(inputs, j, donor, noise=True), "batch check")
        except SetupError:  # the noise left the range the model accepts
            out = forward(replace_sample(inputs, j, donor, noise=False), "batch check")
        keep = [i for i in range(forward.size) if i != j]
        if seen := mismatch(base[keep], out[keep]):
            names = shorten(k for k, v in inputs.items() if torch.is_tensor(v))
            return (f"changing sample {j} of inputs {names} changes the other samples' "
                    f"outputs ({seen}). Likely a reshape, softmax or statistic across the batch")
    if not replaced:
        raise SetupError("the samples in the batch are identical: give different ones")
    return None


def check_causal(forward, inputs, base, name, vocab):
    """Change the input from each cut on and see whether earlier outputs move."""
    x = inputs.get(name)
    if not torch.is_tensor(x) or x.ndim < 2 or x.shape[1] < 2:
        raise SetupError(f"causal input '{name}' must be a tensor [batch, time, ...] in 'inputs'")
    length = x.shape[1]
    if base.ndim < 2 or base.shape[1] != length:
        raise SetupError(f"causal needs output [batch, time, ...] with time {length}, got "
                         f"{tuple(base.shape)}; use an 'output' function")
    for cut in sorted({1, length // 2, length - 1}):
        changed = x.clone()
        changed[:, cut:] = scramble(x[:, cut:], vocab, name)
        out = forward(inputs | {name: changed}, "causality check")
        if seen := mismatch(base[:, :cut], out[:, :cut]):
            return (f"outputs before position {cut} depend on '{name}' at or after it ({seen}). "
                    "Likely a causal mask that is off by one or missing, or pooling over time")
    return None


def longer(padded, inputs) -> bool:
    return any(torch.is_tensor(v) and v.numel() > inputs[k].numel()
               for k, v in padded.items() if k in inputs)


def check(spec: dict) -> Report:
    validate(spec)
    with preserved(spec["model"]):
        spec["model"].eval()
        torch.manual_seed(0)
        return _inspect(spec)


def _inspect(spec) -> Report:
    report, expected = Report(), spec.get("expected", {})
    inputs, forward = spec["inputs"], Forward(spec)
    seen = {key: None for key in expected}

    def found(key, message):
        if key in expected:
            seen[key] = message
        else:
            report.findings.append(message)

    forward(inputs, "first call")  # lets lazy layers and caches fill before state is compared
    reference = snapshot(forward.model)
    base = forward(inputs, "second call")
    now = snapshot(forward.model)
    if changed := [n for n, v in now.items()
                   if n not in reference or state_changed(reference[n], v)]:
        found("state", f"eval-mode forward modified model state: {shorten(changed)}. Likely an "
                       "update that does not check self.training")
    forward.reference = reference
    restore(forward.model, reference)

    if not base.isfinite().any():
        raise SetupError("every output value is NaN or Inf, so nothing can be compared")
    if count := int((~base.isfinite()).sum()):
        report.not_checked.append(f"{count} output values are NaN or Inf (fully masked "
                                  "positions?) and only had to stay that way")

    if difference := mismatch(base, forward(inputs, "repeat call")):
        report.findings.append(
            f"two eval-mode forwards on the same inputs differ ({difference}). Likely dropout or "
            "sampling that ignores self.training; if sampling is meant, seed it in a wrapper")
        report.not_checked.append("batch, padding and causality: outputs that differ between "
                                  "identical calls cannot be compared")
        return _finish(report, expected, seen)

    if message := check_batch(forward, inputs, base):
        found("batch", message)

    if "causal" in spec:
        name, vocab = spec["causal"]
        if message := check_causal(forward, inputs, base, name, vocab):
            report.findings.append(message)
    else:
        report.not_checked.append("causality: no 'causal' key, so future positions were not "
                                  "changed")

    if "padded" not in spec:
        report.not_checked.append("padding: no 'padded' key, so no extra padding was tried")
    elif not longer(spec["padded"], inputs):
        report.not_checked.append("padding: 'padded' is no longer than 'inputs'")
    elif difference := mismatch(base, forward(spec["padded"], "padding check")):
        report.findings.append(
            f"extra padding on {shorten(spec['padded'])} changes the outputs ({difference}). "
            "Likely padding is attended to or pooled over, or positions shift")
    return _finish(report, expected, seen)


def _finish(report, expected, seen) -> Report:
    for key, reason in expected.items():
        report.declared.append(f"{key}: {reason} ({seen[key] or 'nothing to excuse this run'})")
    if "batch" in expected:
        report.not_checked.append("batch independence: declared, so an unintended mix of samples "
                                  "would be excused too")
    report.not_checked.append("training mode: a leak that happens only while model.training is "
                              "True")
    report.not_checked.append("other inputs, lengths, devices and precisions, and cached "
                              "generation")
    return report


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, epilog=KNOWN_MISSES,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("target", metavar="FILE.py[:setup]")
    args = parser.parse_args(argv)
    try:
        spec = load_setup(args.target)
        if not isinstance(spec, dict):
            raise SetupError(f"setup() must return a dict, not a {type(spec).__name__}")
        report = check(spec)
    except SetupError as error:
        print(f"cannot check: {error}", file=sys.stderr)
        return 2
    return emit(report, "eval-mode outputs repeat and did not depend on what was changed")


if __name__ == "__main__":
    sys.exit(main())
