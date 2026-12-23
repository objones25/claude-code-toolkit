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
Weights, buffers, gradients, the optimizer and random state are put back, including tensors
the optimizer holds outside `model`, but schedulers, GradScaler and objects outside `model` are
left advanced: another optimizer's state and other parameters outside `model` are not restored.

Exit 0 pass, 1 findings, 2 could not check, 3 bug in the check.
"""

import argparse
import contextlib
import copy
import fnmatch
import sys

import torch
from _load import (
    CheckBug,
    Report,
    SetupError,
    call_user,
    emit,
    load_setup,
    preserved,
    put_back,
    restore,
    rng_state,
    run_main,
    set_rng_state,
    shorten,
    snapshot,
)
from torch.optim.optimizer import register_optimizer_step_pre_hook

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
        kind = type(optimizer).__name__
        raise SetupError(f"the optimizer is a {kind}, not a torch.optim.Optimizer")
    if isinstance(optimizer, torch.optim.LBFGS):
        raise SetupError("LBFGS takes a closure inside optimizer.step, which is not supported")
    if any(group.get("lr") is None for group in optimizer.param_groups):
        raise SetupError("the optimizer has a parameter group without 'lr', which the check needs")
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


def grads_of(optimizer) -> dict:
    return {p: None if p.grad is None else p.grad.detach().to_dense().clone()
            for group in optimizer.param_groups
            for p in group["params"]}


def set_lr(optimizer, lr) -> None:
    for group in optimizer.param_groups:
        if torch.is_tensor(group["lr"]):
            group["lr"].fill_(lr)
        else:
            group["lr"] = lr


@contextlib.contextmanager
def watching(optimizer, lr=None):
    """Record the gradients each optimizer.step call sees, after clipping and unscaling."""
    seen = []

    def before_step(opt, args, kwargs):
        try:
            if lr is not None:  # here, so it wins over a schedule that step() applies itself
                set_lr(opt, lr)
            seen.append(grads_of(opt))
        except Exception as error:
            raise CheckBug("the check's optimizer hook failed") from error

    handle = optimizer.register_step_pre_hook(before_step)
    try:
        yield seen
    finally:
        handle.remove()


@contextlib.contextmanager
def watching_others(optimizer):
    """Collect every other optimizer that steps meanwhile."""
    others = []

    def before_step(opt, args, kwargs):
        if opt is not optimizer and opt not in others:
            others.append(opt)

    handle = register_optimizer_step_pre_hook(before_step)
    try:
        yield others
    finally:
        handle.remove()


def params_of(optimizers) -> list:
    return [p for opt in optimizers for group in opt.param_groups for p in group["params"]]


class Trial:
    """The state just before one step, so that step can be run again from it."""

    def __init__(self, model, optimizer, step, others):
        self.model, self.optimizer, self.step = model, optimizer, step
        self.weights = snapshot(model)
        self.state = copy.deepcopy(optimizer.state_dict())
        self.rng = rng_state()
        held = [*params_of([optimizer]), *params_of(others)]
        # What the optimizers update outside the model has to be rewound too.
        inside = {id(p) for p in model.parameters()}
        self.outside = {p: p.detach().clone() for p in held if id(p) not in inside}
        self.grads = {p: None if p.grad is None else p.grad.detach().clone()
                      for p in [*model.parameters(), *held]}

    def rewind(self, keep_grads=True):
        restore(self.model, self.weights)
        for p, value in self.outside.items():
            put_back(p, value)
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
            "stale gradients: step() gives other gradients when run again from the same weights "
            "and optimizer state. A new batch each call, unseeded randomness, a counter, or "
            "something outside `model` that step() changes (a target network, a loss module) "
            "would do this; pass one fixed batch and put such modules in `model`")
        return
    changed = [name_of.get(p, "?") for p in clean if not same_grads({p: clean[p]}, {p: left[p]})]
    if changed:
        report.findings.append(
            f"gradients from the previous step change this update: {shorten(changed)}. "
            "Likely zero_grad is missing or in the wrong place")


def check(model, optimizer, step, expected: dict[str, str], warmup_steps: int = 3) -> Report:
    validate(model, optimizer, step, expected, warmup_steps)
    with preserved(model, optimizer), watching_others(optimizer) as others:
        for _ in range(warmup_steps):
            # Zero-initialised layers block gradient on the first step, and a warmup
            # schedule may start at lr=0, so a later step is judged.
            call_user("step()", step)
        if any(torch.nn.parameter.is_lazy(p) for p in model.parameters()):
            raise SetupError("lazy parameters have no shape yet: use --warmup-steps 1 or more")
        report = Report()
        excuses = Excuses(expected, [n for n, _ in model.named_parameters()])
        _inspect(model, optimizer, step, warmup_steps, others, report, excuses)
    report.declared += excuses.lines()
    report.not_checked.append(
        "whether the loss, its scaling, the learning-rate schedule and the clipping value are "
        "right (known misses: --help)")
    report.not_checked.append("other batches, devices, precisions and distributed training")
    return report


class Judged:
    """One step of the model's parameters: what they were given and what became of them."""

    def __init__(self, model, optimizer, others, report, excuses):
        self.named = dict(model.named_parameters())
        self.name_of = {p: n for n, p in self.named.items()}
        self.lr_of = {p: float(g["lr"]) for g in optimizer.param_groups for p in g["params"]}
        self.report, self.excuses = report, excuses
        # Parameters another optimizer updates cannot be judged from this one.
        self.elsewhere = {p for p in params_of(others) if p not in self.lr_of}
        if names := [n for n, p in self.named.items() if p in self.elsewhere]:
            kinds = shorten(sorted({type(o).__name__ for o in others}))
            report.not_checked.append(
                f"parameters stepped by another optimizer inside step() ({kinds}): "
                f"{shorten(names)}. Check that optimizer in its own run")

    def finding(self, names, seen, cause):
        if names := self.excuses.drop(names):
            self.report.findings.append(f"{seen}: {shorten(names)}. {cause}")


def check_structure(model, judged) -> None:
    judged.finding(unregistered(model),
                   "layers held in a plain list or dict are not registered",
                   "Likely nn.ModuleList, nn.ModuleDict or nn.ParameterList is missing")
    judged.finding(
        [n for n, p in judged.named.items()
         if p.requires_grad and p not in judged.lr_of and p not in judged.elsewhere],
        "trainable parameters the optimizer does not hold",
        "Likely left out of the parameter groups, or replaced after the optimizer was built. "
        "If they should not train, set requires_grad=False")


def check_outside(grads, judged) -> None:
    """Tensors the optimizer holds that are not in the model."""
    trained, idle, bad = [], [], []
    for p, grad in grads.items():
        if p in judged.name_of or not p.requires_grad:
            continue
        shape = str(tuple(p.shape))
        if grad is None or not grad.any():
            idle.append(shape)
        elif grad.isfinite().all():
            trained.append(shape)
        else:
            bad.append(shape)
    if bad:
        judged.report.findings.append(
            f"non-finite gradient reaches a tensor outside `model`, shapes {shorten(bad)}. "
            "Likely an overflow, or a non-finite value earlier in the forward")
    if idle:
        judged.report.findings.append(
            f"optimizer holds tensors that are not parameters of the model and get no gradient, "
            f"shapes {shorten(idle)}. Likely a layer was replaced or converted after the "
            "optimizer was built")
    if trained:
        judged.report.not_checked.append(
            f"tensors outside `model` that get a gradient, shapes {shorten(trained)}: put their "
            "module in the returned model to have them checked")


def check_gradients(grads, loss, judged) -> list:
    """Report what reached the optimizer. Return the names that got a usable gradient."""
    none, zero, bad, usable = [], [], [], []
    trained = [n for n, p in judged.named.items() if p.requires_grad and p in grads]
    for name in trained:
        grad = grads[judged.named[name]]
        if grad is None:
            none.append(name)
        elif not torch.isfinite(grad).all():
            bad.append(name)
        elif not grad.any():
            zero.append(name)
        else:
            usable.append(name)
    if loss is not None and trained and len(zero) == len(trained) and float(loss.abs().max()) == 0:
        raise SetupError("the loss is 0 and every gradient is zero, so there is nothing to check: "
                         "use a harder batch or fewer --warmup-steps")
    if bad:  # not something a declaration can excuse
        judged.report.findings.append(
            f"non-finite gradient reaches the optimizer: {shorten(bad)}. "
            "Likely an overflow, or a non-finite value earlier in the forward")
    judged.finding(none, "no gradient",
                   "Likely unused in the loss, cut off by detach() or item(), or recreated in "
                   "forward")
    judged.finding(zero, "gradient is exactly zero",
                   "Likely a dead activation, a zero multiplier or a mask that removes the "
                   "whole path")
    return usable


def check_updates(usable, trial, judged) -> None:
    """Did every parameter that got a gradient change?"""
    named = judged.named
    unchanged = [n for n in usable if torch.equal(trial.weights[n], named[n].detach())]
    judged.finding([n for n in unchanged if judged.lr_of[named[n]] == 0],
                   "gradient but no update because lr is 0",
                   "Likely the schedule or parameter group sets it to 0")
    if not (still := [n for n in unchanged if judged.lr_of[named[n]] != 0]):
        return
    trial.rewind()
    trial.run(lr=PROBE_LR)
    small = [n for n in still if not torch.equal(trial.weights[n], named[n].detach())]
    if small:
        judged.report.not_checked.append(
            f"the update of {shorten(small)}: too small to show in this precision at the "
            "current learning rate")
    judged.finding([n for n in still if n not in small],
                   "nonzero gradient but the value did not change",
                   "Likely the optimizer skips it, or step() writes the old value back")


def check_frozen(trial, judged) -> list:
    """Report frozen parameters that changed. Return the names of all frozen ones."""
    frozen = [n for n, p in judged.named.items()
              if not p.requires_grad and p not in judged.elsewhere]
    judged.finding([n for n in frozen
                    if not torch.equal(trial.weights[n], judged.named[n].detach())],
                   "parameters with requires_grad=False changed",
                   "Likely weight decay on a leftover gradient, or code that writes to them "
                   "(declare a moving-average target)")
    return frozen


def _inspect(model, optimizer, step, warmup_steps, others, report, excuses) -> None:
    trial = Trial(model, optimizer, step, others)
    loss, seen = trial.run()
    for _ in range(ATTEMPTS_MAX - 1):
        if seen:
            break
        trial = Trial(model, optimizer, step, others)
        loss, seen = trial.run()
    if len(seen) > 1:
        raise SetupError(f"step() called optimizer.step {len(seen)} times: wrap one inner update "
                         "(one zero_grad, backward, optimizer.step) as step()")

    judged = Judged(model, optimizer, others, report, excuses)
    check_structure(model, judged)
    if isinstance(loss, (int, float)) or (torch.is_tensor(loss) and loss.numel() > 0):
        loss = torch.as_tensor(loss)
        if not torch.isfinite(loss).all():
            # Gradients can stay finite when the loss is not, e.g. log of a negative number.
            report.findings.append("loss is not finite. Likely log, sqrt or a division on a "
                                   "value outside its domain")
    else:
        report.not_checked.append(f"whether the loss is finite: step() returned "
                                  f"{type(loss).__name__}, not a number or tensor")
        loss = None
    if not seen:
        report.not_checked.append("gradients, updates and stale gradients: they are read from "
                                  "an optimizer.step call")
        report.findings.append(
            "step() called optimizer.step 0 times. Likely the call is missing, another "
            "optimizer is stepped, a GradScaler skips every step on non-finite gradients, or "
            "gradient accumulation steps only every k calls (make one call step once)")
        return

    check_outside(seen[0], judged)
    usable = check_gradients(seen[0], loss, judged)
    check_updates(usable, trial, judged)
    frozen = check_frozen(trial, judged)
    stale_gradients(trial, report, warmup_steps, judged.name_of)

    excused = {n for used in excuses.used.values() for n in used}
    if left := [n for n in frozen if n not in excused]:
        report.not_checked.append(
            f"{len(left)} of {len(judged.named)} parameter tensors have requires_grad=False and "
            f"were not expected to train: {shorten(left)}. Confirm that is intended")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, epilog=KNOWN_MISSES,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("target", metavar="FILE.py[:setup]")
    parser.add_argument("--warmup-steps", type=int, default=3,
                        help="steps run before the judged one (default 3)")
    args = parser.parse_args(argv)

    def check_and_print():
        setup = load_setup(args.target)
        if not isinstance(setup, tuple) or len(setup) not in (3, 4):
            raise SetupError("setup() must return (model, optimizer, step) or "
                             "(model, optimizer, step, expected)")
        model, optimizer, step, *rest = setup
        report = check(model, optimizer, step, rest[0] if rest else {}, args.warmup_steps)
        passed = "no findings for the parameters and gradients of this step"
        if any(line.startswith("stale gradients") for line in report.not_checked):
            passed += "; stale gradients were not checked, so a missing zero_grad would pass"
        return emit(report, passed)

    return run_main(check_and_print)


if __name__ == "__main__":
    sys.exit(main())
