"""Run a project's real training step and check what it does to the weights.

usage: python check_step.py FILE.py[:setup] [--warmup-steps 3]

setup() returns (model, optimizer, step) or (model, optimizer, step, expected).

  step()     ONE optimizer step of the real training code (zero_grad, forward, backward,
             clip, optimizer.step, ...) on the SAME batch every call. Call the project's own
             function; a rewritten copy only tests the copy. Return the loss if you can.
  model      everything that step trains. Put a trainable loss module in it too:
             torch.nn.ModuleList([model, loss_module]).
  optimizer  one torch.optim.Optimizer. With several, check one at a time.
  expected   {parameter name pattern: reason} for parameters that may go without a
             gradient, e.g. {"experts.*": "not every expert is used in each batch"}.

step() really runs, about 8 times or more, so leave out logging and checkpoint writes.

Exit 0 pass, 1 findings, 2 could not check.
"""

import argparse
import contextlib
import copy
import fnmatch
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
    rng_state,
    set_rng_state,
    shorten,
    snapshot,
)

WARMUP_STEPS_MAX = 1000
# A GradScaler skips optimizer.step while it lowers its scale, so try a few times.
ATTEMPTS_MAX = 16
# Large enough that any update the optimizer applies at all shows up in float32.
PROBE_LR = 1e6

KNOWN_MISSES = """\
known misses (a pass says nothing about these):
  - a loss that applies softmax twice, or is otherwise the wrong loss
  - accumulated micro-batch losses that are not divided by the number of micro-batches
  - a learning-rate schedule that decays too fast
  - clipping gradients to almost nothing
  - a backbone left frozen (requires_grad=False is listed, not judged)
  - anything only another batch, device, precision or DDP would show
"""


def validate(model, optimizer, step, expected, warmup_steps) -> None:
    if not isinstance(model, torch.nn.Module):
        raise SetupError(f"the model is a {type(model).__name__}, not a torch.nn.Module")
    if isinstance(optimizer, (list, tuple, dict)):
        raise SetupError("got several optimizers: return one, and check them one at a time")
    if not isinstance(optimizer, torch.optim.Optimizer):
        raise SetupError(f"the optimizer is a {type(optimizer).__name__}, "
                         "not a torch.optim.Optimizer")
    if isinstance(optimizer, torch.optim.LBFGS):
        raise SetupError("LBFGS takes a closure inside optimizer.step, which is not supported")
    if not callable(step):
        raise SetupError("step is not a function")
    if not isinstance(expected, dict) or not all(
            isinstance(k, str) and isinstance(v, str) and v for k, v in expected.items()):
        raise SetupError("expected must map parameter name patterns to a reason")
    if not 0 <= warmup_steps <= WARMUP_STEPS_MAX:
        raise SetupError(f"warmup steps must be from 0 to {WARMUP_STEPS_MAX}")


class Excuses:
    """The user's `expected` patterns, and what each one ended up excusing."""

    def __init__(self, expected, names):
        self.expected, self.names = expected, names
        self.used = {pattern: [] for pattern in expected}

    def drop(self, found):
        """Return the names in `found` that no pattern declares."""
        left = []
        for name in found:
            pattern = next((p for p in self.expected if fnmatch.fnmatchcase(name, p)), None)
            if pattern is None:
                left.append(name)
            else:
                self.used[pattern].append(name)
        return left

    def lines(self):
        for pattern, reason in self.expected.items():
            if used := sorted(set(self.used[pattern])):
                what = f"excused {shorten(used)}"
            elif any(fnmatch.fnmatchcase(name, pattern) for name in self.names):
                what = "nothing to excuse this run"
            else:
                what = "matches no parameter name"
            yield f"{pattern}: {reason} ({what})"


def unregistered(model):
    """Trainable layers or parameters held only in a list or dict, which .parameters() skips."""
    registered = {id(t) for t in [*model.parameters(), *model.buffers()]}
    hidden = []
    for prefix, module in model.named_modules():
        for attribute, value in vars(module).items():
            if attribute.startswith("_") or not isinstance(value, (list, tuple, dict)):
                continue
            for item in value.values() if isinstance(value, dict) else value:
                if isinstance(item, torch.nn.Module):
                    held = list(item.parameters())
                else:
                    held = [item] if isinstance(item, torch.nn.Parameter) else []
                if any(p.requires_grad and id(p) not in registered for p in held):
                    hidden.append(f"{prefix}.{attribute}".lstrip("."))
                    break
    return hidden


@contextlib.contextmanager
def watching(optimizer, lr=None):
    """Record the gradients each optimizer.step call sees, after clipping and unscaling."""
    seen = []

    def before_step(opt, args, kwargs):
        if lr is not None:  # here, so it wins over a schedule that step() applies itself
            for group in opt.param_groups:
                if torch.is_tensor(group["lr"]):
                    group["lr"].fill_(lr)
                else:
                    group["lr"] = lr
        seen.append({
            p: None if p.grad is None else p.grad.detach().to_dense().clone()
            for group in opt.param_groups
            for p in group["params"]
        })

    handle = optimizer.register_step_pre_hook(before_step)
    try:
        yield seen
    finally:
        handle.remove()


class Trial:
    """The state just before one step, so that step can be run again from it."""

    def __init__(self, model, optimizer, step):
        self.model, self.optimizer, self.step = model, optimizer, step
        self.weights = snapshot(model)
        self.state = copy.deepcopy(optimizer.state_dict())
        self.rng = rng_state()
        tensors = [*model.parameters(), *(p for g in optimizer.param_groups for p in g["params"])]
        self.grads = {p: None if p.grad is None else p.grad.detach().clone() for p in tensors}

    def rewind(self, keep_grads=True):
        restore(self.model, self.weights)
        self.optimizer.load_state_dict(copy.deepcopy(self.state))
        set_rng_state(self.rng)
        for p, grad in self.grads.items():
            if grad is None:
                p.grad = None
            else:
                p.grad = grad.clone() if keep_grads else torch.zeros_like(grad)

    def run(self, lr=None):
        with watching(self.optimizer, lr) as seen:
            returned = call_user("step()", self.step)
        return returned, seen


def same_grads(a, b) -> bool:
    """Whether two runs showed the optimizer the same gradients. None counts as zero."""
    for p in a:
        x, y = a[p], b[p]
        if x is None and y is None:
            continue
        x = torch.zeros_like(y) if x is None else x
        y = torch.zeros_like(x) if y is None else y
        scale = y.abs().nan_to_num().max() if y.numel() else 0.0
        if not torch.allclose(x, y, rtol=0.0, atol=float(1e-4 * scale) + 1e-8, equal_nan=True):
            return False
    return True


def stale_gradients(trial, report, warmup_steps, name_of) -> None:
    """Does the update change when the gradients left by the step before are cleared?"""
    if not warmup_steps:
        report.not_checked.append("stale gradients: with --warmup-steps 0 no earlier step "
                                  "leaves any behind")
        return
    if not any(g is not None and g.to_dense().any() for g in trial.grads.values()):
        return  # nothing is left over, so this step cannot be using it
    runs = []
    # Clean, leftover, leftover, clean: a step whose loss changes with a call counter
    # then disagrees with itself instead of looking stale.
    for keep_grads in (False, True, True, False):
        trial.rewind(keep_grads)
        _, seen = trial.run()
        if len(seen) != 1:
            report.not_checked.append("stale gradients: step() did not call optimizer.step "
                                      "once when run again")
            return
        runs.append(seen[0])
    clean, left, left_again, clean_again = runs
    if not (same_grads(clean, clean_again) and same_grads(left, left_again)):
        report.not_checked.append(
            "stale gradients: step() gives other gradients when run again from the same state "
            "(a new batch each call, unseeded randomness or a counter); pass one fixed batch")
        return
    changed = [name_of.get(p, "?") for p in clean if not same_grads({p: clean[p]}, {p: left[p]})]
    if changed:
        report.findings.append(
            f"gradients from the previous step change this update: {shorten(changed)}. "
            "Likely zero_grad is missing or in the wrong place")


def check(model, optimizer, step, expected: dict[str, str], warmup_steps: int = 3) -> Report:
    validate(model, optimizer, step, expected, warmup_steps)
    with preserved(model, optimizer):
        for _ in range(warmup_steps):
            # Zero-initialised layers block gradient on the first step, and a warmup
            # schedule may start at lr=0, so a later step is judged.
            call_user("step()", step)
        if any(torch.nn.parameter.is_lazy(p) for p in model.parameters()):
            raise SetupError("lazy parameters have no shape yet: use --warmup-steps 1 or more")
        report = Report()
        excuses = Excuses(expected, [n for n, _ in model.named_parameters()])
        _inspect(model, optimizer, step, warmup_steps, report, excuses)
    report.declared += excuses.lines()
    report.not_checked.append(
        "whether the loss, its scaling, the learning-rate schedule and the clipping value are "
        "right (known misses: --help)")
    report.not_checked.append("other batches, devices, precisions and distributed training")
    return report


def _inspect(model, optimizer, step, warmup_steps, report, excuses) -> None:
    named = dict(model.named_parameters())
    name_of = {p: n for n, p in named.items()}
    lr_of = {p: float(g["lr"]) for g in optimizer.param_groups for p in g["params"]}

    def finding(names, seen, cause):
        if names := excuses.drop(names):
            report.findings.append(f"{seen}: {shorten(names)}. {cause}")

    finding(unregistered(model), "layers held in a plain list or dict are not registered",
            "Likely nn.ModuleList, nn.ModuleDict or nn.ParameterList is missing")
    finding([n for n, p in named.items() if p.requires_grad and p not in lr_of],
            "trainable parameters the optimizer does not hold",
            "Likely left out of the parameter groups, or replaced after the optimizer was built. "
            "If they should not train, set requires_grad=False")
    if foreign := [str(tuple(p.shape)) for p in lr_of if p not in name_of]:
        report.findings.append(
            f"optimizer holds tensors that are not parameters of the model, shapes "
            f"{shorten(foreign)}. Likely a layer was replaced or converted after the optimizer "
            "was built; a trained loss module belongs in the returned model")
    frozen = [n for n, p in named.items() if not p.requires_grad]

    trial = Trial(model, optimizer, step)
    loss, seen = trial.run()
    for _ in range(ATTEMPTS_MAX - 1):
        if seen:
            break
        trial = Trial(model, optimizer, step)
        loss, seen = trial.run()
    loss_is_number = isinstance(loss, (int, float)) or (torch.is_tensor(loss) and loss.numel() > 0)
    if not loss_is_number:
        report.not_checked.append(f"whether the loss is finite: step() returned "
                                  f"{type(loss).__name__}, not a number or tensor")
    elif not torch.isfinite(torch.as_tensor(loss)).all():
        # Gradients can stay finite when the loss is not, e.g. log of a negative number.
        report.findings.append("loss is not finite. Likely log, sqrt or a division on a value "
                               "outside its domain")

    if len(seen) != 1:
        report.not_checked.append("gradients, updates and stale gradients: they are read from "
                                  "exactly one optimizer.step call")
        cause = ("Likely the call is missing, another optimizer is stepped, or a GradScaler "
                 "skips every step on non-finite gradients" if not seen else
                 "step() must be one optimizer step")
        report.findings.append(f"step() called optimizer.step {len(seen)} times, not once. {cause}")
        return
    grads = seen[0]
    after = {n: p.detach().clone() for n, p in named.items()}
    before = {n: trial.weights[n] for n in named}

    none, zero, bad, lr_zero, still, moved = [], [], [], [], [], []
    for name, p in named.items():
        changed = not torch.equal(before[name], after[name])
        if not p.requires_grad:
            if changed:
                moved.append(name)
        elif p in grads:
            grad = grads[p]
            if grad is None:
                none.append(name)
            elif not torch.isfinite(grad).all():
                bad.append(name)
            elif not grad.any():
                zero.append(name)
            elif not changed:
                (lr_zero if lr_of[p] == 0 else still).append(name)

    trained = [n for n, p in named.items() if p.requires_grad and p in grads]
    if loss_is_number and trained and len(zero) == len(trained) and float(
            torch.as_tensor(loss).abs().max()) == 0:
        raise SetupError("the loss is 0 and every gradient is zero, so there is nothing to check: "
                         "use a harder batch or fewer --warmup-steps")

    if bad:  # not something a declaration can excuse
        report.findings.append(f"non-finite gradient reaches the optimizer: {shorten(bad)}. "
                               "Likely an overflow, or a non-finite value earlier in the forward")
    finding(none, "no gradient",
            "Likely unused in the loss, cut off by detach() or item(), or recreated in forward")
    finding(zero, "gradient is exactly zero",
            "Likely a dead activation, a zero multiplier or a mask that removes the whole path")
    finding(lr_zero, "gradient but no update because lr is 0",
            "Likely the schedule or parameter group sets it to 0")

    if still:
        trial.rewind()
        trial.run(lr=PROBE_LR)
        small = [n for n in still if not torch.equal(before[n], named[n].detach())]
        if small:
            report.not_checked.append(
                f"the update of {shorten(small)}: too small to show in this precision at the "
                "current learning rate")
        finding([n for n in still if n not in small],
                "nonzero gradient but the value did not change",
                "Likely the optimizer skips it, or step() writes the old value back")
    finding(moved, "parameters with requires_grad=False changed",
            "Likely weight decay on a leftover gradient, or code that writes to them "
            "(declare a moving-average target)")

    stale_gradients(trial, report, warmup_steps, name_of)

    excused = {n for used in excuses.used.values() for n in used}
    if left := [n for n in frozen if n not in excused]:
        report.not_checked.append(
            f"{len(left)} of {len(named)} parameter tensors have requires_grad=False and were "
            f"not expected to train: {shorten(left)}. Confirm that is intended")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, epilog=KNOWN_MISSES,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("target", metavar="FILE.py[:setup]")
    parser.add_argument("--warmup-steps", type=int, default=3,
                        help="steps run before the judged one (default 3)")
    args = parser.parse_args(argv)
    try:
        setup = load_setup(args.target)
        if not isinstance(setup, tuple) or len(setup) not in (3, 4):
            raise SetupError("setup() must return (model, optimizer, step) or "
                             "(model, optimizer, step, expected)")
        model, optimizer, step, *rest = setup
        report = check(model, optimizer, step, rest[0] if rest else {}, args.warmup_steps)
    except SetupError as error:
        print(f"cannot check: {error}", file=sys.stderr)
        return 2
    return emit(report, "no findings for the parameters and gradients of this step")


if __name__ == "__main__":
    sys.exit(main())
