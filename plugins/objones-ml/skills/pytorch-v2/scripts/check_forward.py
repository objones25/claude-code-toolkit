"""Check that a model's eval-mode forward keeps samples, padding and positions apart.

usage: python check_forward.py FILE.py[:setup]

setup() returns a dict:
  model     the nn.Module
  inputs    dict passed as model(**inputs). Every tensor whose first dimension equals the
            batch size is taken as one row per sample, so a [T, T] mask with T equal to the
            batch size is too; all tensors must have that first dimension. Give at least 2
            different samples. Other values are passed unchanged. Bind shared tensors, and
            wrap a model that takes a list of samples, in a wrapper module.
  output    optional: function(raw output) -> tensor [batch, ...]
  causal    optional: (input name, vocabulary size or None). The output [batch, time, ...]
            at time t must not depend on that input after t.
  padded    optional: `inputs` with extra padding, and the mask saying so. Outputs at the
            original positions must not change (either padding side works).
  valid     optional: the name of the [batch, time] mask in `inputs` that is True or 1 at
            real tokens. Outputs where it is 0 are ignored. Needs output [batch, time, ...].
            Leave it out for a pooled [batch, classes] output: with at least as many classes
            as the longest real length, that cannot be told from positions.
  expected  optional: {"batch": reason} if samples are meant to see each other,
            {"state": reason} if eval forward is meant to change buffers or weights,
            {"repeat": reason} if it is meant to sample in eval mode (forwards are reseeded).

Use samples of different lengths: padding bugs hide in an even batch. A branch behind a zero or
tiny weight hides its leaks, so trainable parameters other than biases whose values are all below
0.001 are set to small random values for the probes, listed under DECLARED and put back.

Exit 0 pass, 1 findings, 2 could not check, 3 bug in the check.
"""

import argparse
import random
import sys

import torch
from _load import (
    Report,
    SetupError,
    call_user,
    emit,
    load_setup,
    preserved,
    put_back,
    restore,
    run_main,
    same_tensor,
    shorten,
    snapshot,
)

KNOWN_MISSES = """\
known misses (a pass says nothing about these):
  - a leak that happens only in training mode (the forward runs in eval mode)
  - cached generation that disagrees with the full forward
  - a leak that these inputs, lengths and cut positions do not happen to show
  - a tiny leak into an output that also holds much larger values
  - differences of about 3% in bfloat16 or 0.4% in float16, plus as much again of the largest
    output (at most 0.03 or 0.004)
  - a near-zero gate in a buffer, in a frozen parameter, in a parameter with "bias" in its name,
    or behind a sigmoid or log scale
  - with "repeat": random draws that depend on each sample's length cannot be reseeded away
"""

SPEC_KEYS = {"model", "inputs", "output", "causal", "padded", "valid", "expected"}
EXPECTED_KEYS = {"batch", "state", "repeat"}
ATOL, RTOL = 1e-5, 1e-4
# Another input shape picks other kernels, so results move by a few units of precision.
ULPS = 4
# A weight this small mutes its branch. At 0.1 a leak through it moves outputs by percents:
# well over float32 tolerance and about that of bfloat16, without swamping the residual path.
SMALL_BELOW, SMALL_SET_TO = 1e-3, 0.1
VALID_HINT = ' If only padding positions differ, name the mask in "valid".'


def validate(spec) -> None:
    if unknown := sorted(set(spec) - SPEC_KEYS):
        raise SetupError(f"unknown keys from setup(): {shorten(unknown)}")
    if not isinstance(spec.get("model"), torch.nn.Module):
        raise SetupError("setup() must give a torch.nn.Module as 'model'")
    expected = spec.get("expected", {})
    if not isinstance(expected, dict) or set(expected) - EXPECTED_KEYS or not all(expected.values()):
        raise SetupError("expected takes only 'batch', 'state' and 'repeat', each with a "
                         f"reason: {expected}")
    causal = spec.get("causal", ("", None))
    if not (isinstance(causal, (tuple, list)) and len(causal) == 2 and isinstance(causal[0], str)
            and (causal[1] is None or (isinstance(causal[1], int) and causal[1] > 1))):
        raise SetupError(f"causal must be (input name, vocabulary size or None), got {causal!r}")
    size = batch_size(spec.get("inputs"), "inputs")
    if "padded" in spec and batch_size(spec["padded"], "padded") != size:
        raise SetupError("'padded' must hold the same samples as 'inputs'")
    if "valid" in spec:
        for key in ("inputs", "padded"):
            name = spec["valid"]
            mask = spec[key].get(name) if key in spec and isinstance(name, str) else None
            if key in spec and not (torch.is_tensor(mask) and mask.ndim == 2):
                raise SetupError(f"valid={name!r} must name a [batch, time] mask in '{key}'")
        if "padded" in spec:
            real = [(spec[key][name] != 0).sum(1).tolist() for key in ("inputs", "padded")]
            if real[0] != real[1]:
                raise SetupError(f"rows have {real[0]} real positions in 'inputs' and {real[1]} "
                                 f"in 'padded': is the mask {name!r} inverted (True at padding)? "
                                 "If the model takes such a mask, wrap the model in a module that "
                                 "takes True at real tokens and passes the inverse on")


def batch_size(inputs, key) -> int:
    if not isinstance(inputs, dict):
        raise SetupError(f"'{key}' must be a dict of the model's keyword arguments")
    sizes = {k: v.shape[0] if v.ndim else 0 for k, v in inputs.items() if torch.is_tensor(v)}
    scalar = any(v.ndim == 0 for v in inputs.values() if torch.is_tensor(v))
    if not sizes or scalar or len(set(sizes.values())) != 1:
        raise SetupError(f"'{key}' needs tensors that are all batch first, got first dimensions "
                         f"{sizes}; wrap shared tensors or a list of samples in a wrapper module")
    size = next(iter(sizes.values()))
    if size < 2:
        raise SetupError("need a batch of at least 2 to tell samples apart")
    return size


class Forward:
    """Runs the model, and returns it to `reference` after each call."""

    def __init__(self, spec):
        self.model = spec["model"]
        self.pick = spec.get("output", lambda out: out)
        self.valid = spec.get("valid")
        self.size = batch_size(spec["inputs"], "inputs")
        self.reference: dict | None = None
        self.seed: int | None = None  # set when the model is declared to sample

    def __call__(self, inputs, during):
        # A model that writes into its inputs must not change what the next call is given.
        given = {k: v.clone() if torch.is_tensor(v) else v for k, v in inputs.items()}
        if self.seed is not None:
            torch.manual_seed(self.seed)
            random.seed(self.seed)
        with torch.no_grad():
            raw = call_user(f"the model ({during})", self.model, **given)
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

    def mask(self, inputs):
        return None if self.valid is None else inputs[self.valid] != 0


def blank(out, mask):
    """Zero the outputs at positions that hold no real token."""
    if mask is None:
        return out
    # A shorter output (nn.TransformerEncoder can drop trailing padding) keeps the start.
    longest = int(mask.sum(1).max())
    if out.ndim < 2 or not longest <= out.shape[1] <= mask.shape[1]:
        raise SetupError(f"'valid' needs output [batch, time, ...] with a time of {longest} to "
                         f"{mask.shape[1]}, got {tuple(out.shape)}")
    mask = mask[:, : out.shape[1]].to(out.device)
    return out.masked_fill(~mask.reshape(mask.shape + (1,) * (out.ndim - 2)), 0)


def mismatch(a, b):
    """None if `b` agrees with `a`, else where and by how much it differs.

    Where lengths differ, the common part is compared from the start and from the end.
    """
    if a.ndim != b.ndim:
        return f"shape {tuple(a.shape)} became {tuple(b.shape)}"
    rtol = atol = 0.0  # token ids and masks have to be equal
    if a.dtype.is_floating_point:
        eps = torch.finfo(a.dtype).eps
        rtol = max(RTOL, ULPS * eps)
        finite = a[a.isfinite()]
        largest = float(finite.abs().max()) if finite.numel() else 0.0
        # The floor shrinks with the outputs, or very small ones would all compare equal.
        atol = min(max(ATOL, ULPS * eps), rtol * largest)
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
    """Change one sample. Return (leak or None, whether its own output ever moved)."""
    tensors = [v for v in inputs.values() if torch.is_tensor(v)]
    mask = forward.mask(inputs)
    replaced = moved = False
    for j in (0, forward.size - 1):
        donor = next((k for k in range(forward.size) if any(
            not torch.equal(v[j], v[k]) for v in tensors)), None)
        if donor is None:
            continue
        replaced = True
        try:
            other = replace_sample(inputs, j, donor, noise=True)
            out = forward(other, "batch check")
        except SetupError:  # the noise left the range the model accepts
            other = replace_sample(inputs, j, donor, noise=False)
            out = forward(other, "batch check")
        other_mask = forward.mask(other)
        # Positions real both before and after, so that a new mask alone is no change.
        both = None if mask is None else mask & other_mask
        moved |= mismatch(blank(base, both)[j : j + 1], blank(out, both)[j : j + 1]) is not None
        keep = [i for i in range(forward.size) if i != j]
        before, after = blank(base, mask)[keep], blank(out, other_mask)[keep]
        if seen := mismatch(before, after):
            names = shorten(k for k, v in inputs.items() if torch.is_tensor(v))
            return (f"changing sample {j} of inputs {names} changes the other samples' "
                    f"outputs ({seen}). Likely a reshape, softmax or statistic across the "
                    "batch"), True
    if not replaced:
        raise SetupError("the samples in the batch are identical: give different ones")
    return None, moved


def check_causal(forward, inputs, base, name, vocab):
    """Change the input from each cut on.

    Return (leak or None, cuts where nothing after them moved either, number of cuts).
    """
    x = inputs.get(name)
    if not torch.is_tensor(x) or x.ndim < 2 or x.shape[1] < 2:
        raise SetupError(f"causal input '{name}' must be a tensor [batch, time, ...] in 'inputs'")
    length = x.shape[1]
    if base.ndim < 2 or base.shape[1] != length:
        raise SetupError(f"causal needs output [batch, time, ...] with time {length}, got "
                         f"{tuple(base.shape)}; use an 'output' function")
    mask, idle = forward.mask(inputs), []
    cuts = sorted({1, length // 2, length - 1})
    for cut in cuts:
        changed = x.clone()
        changed[:, cut:] = scramble(x[:, cut:], vocab, name)
        other = inputs | {name: changed}
        out = forward(other, "causality check")
        before, after = blank(base, mask), blank(out, forward.mask(other))
        if seen := mismatch(before[:, :cut], after[:, :cut]):
            return (f"outputs before position {cut} depend on '{name}' at or after it ({seen}). "
                    "Likely a causal mask that is off by one or missing, or pooling over "
                    f"time.{'' if forward.valid else VALID_HINT}"), [], len(cuts)
        if not mismatch(before[:, cut:], after[:, cut:]):
            idle.append(cut)
    return None, idle, len(cuts)


def wake_small_parameters(model) -> list:
    """Give muted weights small random values, positive so that a root or log still works."""
    woken, ids = [], set()
    with torch.no_grad():
        for name, p in model.named_parameters():
            if torch.nn.parameter.is_lazy(p):  # in a module the forward has not called
                continue
            if (p.requires_grad and "bias" not in name.rpartition(".")[2] and p.numel()
                    and p.is_floating_point() and p.abs().max() < SMALL_BELOW):
                put_back(p, (torch.rand_like(p) + 0.5) * SMALL_SET_TO)
                woken.append(name)
                ids.add(id(p))
        for module in model.modules():  # the padding row of an embedding is zero by design
            row = getattr(module, "padding_idx", None)
            if row is not None and id(getattr(module, "weight", None)) in ids:
                module.weight[row] = 0
    return woken


def check(spec: dict) -> Report:
    validate(spec)
    with preserved(spec["model"]):
        spec["model"].eval()
        torch.manual_seed(0)
        return _inspect(spec)


def _inspect(spec) -> Report:
    report, expected = Report(), spec.get("expected", {})
    inputs, forward = spec["inputs"], Forward(spec)
    seen = dict.fromkeys(expected)

    def found(key, message):
        if key in expected:
            seen[key] = message
        else:
            report.findings.append(message)

    # Woken before the first call, so that nothing is cached from a zero; preserved() puts back.
    woken = wake_small_parameters(forward.model)
    forward(inputs, "first call")  # lets lazy layers and caches fill before state is compared
    if woken := list(dict.fromkeys(woken + wake_small_parameters(forward.model))):  # lazy ones
        report.declared.append("small parameters set to random values for the probes: "
                               f"{shorten(woken)}")
    reference = snapshot(forward.model)
    base = forward(inputs, "second call")
    now = snapshot(forward.model)
    if changed := [n for n, v in now.items()
                   if n not in reference or not same_tensor(reference[n], v)]:
        found("state", f"eval-mode forward modified model state: {shorten(changed)}. Likely an "
                       "update that does not check self.training")
    forward.reference = reference
    restore(forward.model, reference)

    mask = forward.mask(inputs)
    visible = blank(base, mask)
    if not visible.isfinite().any():
        raise SetupError("every output value is NaN or Inf, so nothing can be compared")
    if count := int((~visible.isfinite()).sum()):
        report.not_checked.append(f"{count} output values are NaN or Inf (fully masked "
                                  "positions?) and only had to stay that way")
    if mask is not None:
        report.declared.append(
            f"valid: outputs where {spec['valid']!r} is 0 were ignored "
            f"({int((~mask).sum())} of {mask.numel()} positions)")
        report.not_checked.append(f"outputs where {spec['valid']!r} is 0")

    if difference := mismatch(visible, blank(forward(inputs, "repeat call"), mask)):
        found("repeat", f"two eval-mode forwards on the same inputs differ ({difference}). "
                        "Likely dropout or sampling that ignores self.training; if the model "
                        'is meant to sample, declare "repeat"')
        if "repeat" not in expected:
            report.not_checked.append("batch, padding, causality: identical calls differ")
            return _finish(report, expected, seen)
    if "repeat" in expected:
        forward.seed = 0
        base = forward(inputs, "seeded call")
        if difference := mismatch(blank(base, mask), blank(forward(inputs, "seeded call"), mask)):
            raise SetupError("outputs differ between calls even with the same seed, so they "
                             f"cannot be compared ({difference})")

    leak, batch_moved = check_batch(forward, inputs, base)
    if leak:
        found("batch", leak)
    elif not batch_moved:
        report.not_checked.append("batch independence: replacing a sample did not change its "
                                  "own output, so the others staying the same says nothing")

    causal_moved = False
    if "causal" in spec:
        leak, idle, cuts = check_causal(forward, inputs, base, *spec["causal"])
        causal_moved = leak is not None or len(idle) < cuts
        if leak:
            report.findings.append(leak)
        elif len(idle) == cuts:
            report.not_checked.append("causality: changing the input from each cut on changed "
                                      "no output there")
        elif idle:
            report.not_checked.append(f"causality: at cuts {idle}, changing the input from there "
                                      "on changed no output")
    else:
        report.not_checked.append("causality: no 'causal' key, so future positions were not "
                                  "changed")

    if "padded" not in spec:
        report.not_checked.append("padding: no 'padded' key, so no extra padding was tried")
    elif not any(torch.is_tensor(v) and v.numel() > inputs[k].numel()
                 for k, v in spec["padded"].items() if k in inputs):
        report.not_checked.append("padding: 'padded' is no longer than 'inputs'")
    else:
        _check_padding(spec, forward, base, seen.get("repeat"), report)

    if not (batch_moved or causal_moved or report.findings):
        largest = float(visible[visible.isfinite()].abs().max())
        raise SetupError("changing the inputs changed no output, so no probe could show "
                         f"anything (outputs are at most {largest:.3g} in size). Return logits, "
                         "not an argmax; if a frozen or vanishing layer mutes the model, use "
                         "trained weights or return hidden states")
    return _finish(report, expected, seen)


def _check_padding(spec, forward, base, sampled, report) -> None:
    inputs, padded = spec["inputs"], spec["padded"]
    out = forward(padded, "padding check")
    difference = mismatch(blank(base, forward.mask(inputs)), blank(out, forward.mask(padded)))
    if not difference:
        return
    if sampled:
        report.not_checked.append("padding: outputs differ with extra padding, but random draws "
                                  "change with the input length, so this may not be a leak")
        return
    report.findings.append(
        f"extra padding on {shorten(padded)} changes the outputs ({difference}). Likely padding "
        f"is attended to or pooled over, or positions shift.{'' if forward.valid else VALID_HINT}")


def _finish(report, expected, seen) -> Report:
    for key, reason in expected.items():
        report.declared.append(f"{key}: {reason} ({seen[key] or 'nothing to excuse this run'})")
    if "batch" in expected:
        report.not_checked.append("batch independence: declared, so an unintended mix of samples "
                                  "would be excused too")
    if "repeat" in expected:
        report.not_checked.append("repeatability: declared, and every forward was reseeded, so "
                                  "dropout that should be off in eval mode would not be seen")
    report.not_checked.append("training mode: leaks that need model.training to be True")
    report.not_checked.append("other inputs, lengths, devices, precisions; cached generation")
    return report


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, epilog=KNOWN_MISSES,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("target", metavar="FILE.py[:setup]")
    args = parser.parse_args(argv)

    def check_and_print():
        spec = load_setup(args.target)
        if not isinstance(spec, dict):
            raise SetupError(f"setup() must return a dict, not a {type(spec).__name__}")
        report = check(spec)
        passed = ("no findings beyond the declarations above" if report.declared
                  else "eval-mode outputs repeat and did not depend on what was changed")
        return emit(report, passed)

    return run_main(check_and_print)


if __name__ == "__main__":
    sys.exit(main())
