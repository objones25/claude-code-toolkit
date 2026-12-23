"""Shared by the check scripts: load the user's setup(), leave their objects as found, report."""

import contextlib
import copy
import importlib.util
import random
import sys
import traceback
from dataclasses import dataclass, field
from pathlib import Path

import torch

NAMES_SHOWN = 8


class SetupError(Exception):
    """The check cannot run. The message is one line and is meant for the user."""


class CheckBug(BaseException):
    """A bug in the check, raised from inside the user's code (a hook).

    Not an Exception, so neither the user's code nor call_user takes it for theirs.
    """


@dataclass
class Report:
    findings: list[str] = field(default_factory=list)
    declared: list[str] = field(default_factory=list)
    not_checked: list[str] = field(default_factory=list)


def shorten(names) -> str:
    names = list(names)
    more = f" (+{len(names) - NAMES_SHOWN} more)" if len(names) > NAMES_SHOWN else ""
    return ", ".join(names[:NAMES_SHOWN]) + more


def call_user(what: str, function, *args, **kwargs):
    """Run the user's code, turning whatever it raises into a one-line SetupError."""
    try:
        return function(*args, **kwargs)
    except (Exception, SystemExit) as error:
        last = traceback.extract_tb(error.__traceback__)[-1]
        where = f"{Path(last.filename).name}:{last.lineno}"
        message = " ".join(str(error).split())[:300]
        raise SetupError(f"{what} raised {type(error).__name__}: {message} (at {where})") from error


def load_setup(spec: str):
    """Call `setup()` from `path/to/file.py[:function]` and return what it returns."""
    file, colon, name = spec.rpartition(":")
    if not colon or not name.isidentifier():
        file, name = spec, "setup"
    path = Path(file).resolve()
    if not path.is_file() or path.suffix != ".py":
        raise SetupError(f"no such file: {file} (expected a .py file)")
    # The file's neighbors first, then the project the command was run from.
    for folder in (str(Path.cwd()), str(path.parent)):
        if folder not in sys.path:
            sys.path.insert(0, folder)
    module_spec = importlib.util.spec_from_file_location(f"_setup_{path.stem}", path)
    assert module_spec and module_spec.loader, "a .py file always has a loader"
    module = importlib.util.module_from_spec(module_spec)
    sys.modules[module_spec.name] = module
    argv = sys.argv
    sys.argv = [str(path)]  # a project module that parses arguments must not see ours
    try:
        call_user(f"importing {path.name}", module_spec.loader.exec_module, module)
        function = getattr(module, name, None)
        if not callable(function):
            raise SetupError(f"{path.name} has no function {name}()")
        return call_user(f"{name}()", function)
    finally:
        sys.argv = argv


def _tensors(model):
    for name, tensor in [*model.named_parameters(), *model.named_buffers()]:
        if not torch.nn.parameter.is_lazy(tensor):
            yield name, tensor


def same_tensor(a, b) -> bool:
    """Equal shape and values, NaN matching NaN, for dense and sparse tensors."""
    if a.shape != b.shape:
        return False
    a, b = (t if t.layout == torch.strided else t.to_dense() for t in (a, b))
    return bool(((a == b) | (a.isnan() & b.isnan())).all())


def put_back(tensor, saved) -> None:
    """Give `tensor` the saved values, keeping the object the model and optimizer hold."""
    if same_tensor(tensor, saved):
        return
    with torch.no_grad():
        # An expanded tensor (a zero stride) shares memory between elements, and a
        # sparse one or a rebuilt cache differs in layout or size: none can be copied into.
        if tensor.layout == torch.strided and tensor.shape == saved.shape \
                and 0 not in tensor.stride():
            tensor.copy_(saved)
        else:
            tensor.data = saved.clone()


def snapshot(model) -> dict:
    return {name: tensor.detach().clone() for name, tensor in _tensors(model)}


def restore(model, saved: dict) -> None:
    for name, tensor in _tensors(model):
        if name in saved:
            put_back(tensor, saved[name])


def rng_state():
    cuda = torch.cuda.get_rng_state_all() if torch.cuda.is_available() else None
    mps = torch.mps.get_rng_state() if torch.backends.mps.is_available() else None
    return torch.get_rng_state(), random.getstate(), cuda, mps


def set_rng_state(state) -> None:
    cpu, python, cuda, mps = state
    torch.set_rng_state(cpu)
    random.setstate(python)
    if cuda is not None:
        torch.cuda.set_rng_state_all(cuda)
    if mps is not None:
        torch.mps.set_rng_state(mps)


@contextlib.contextmanager
def preserved(model, optimizer=None):
    """Put weights, buffers, gradients, train/eval mode, random state and optimizer back."""
    modes = [(module, module.training) for module in model.modules()]
    weights, rng = snapshot(model), rng_state()
    tensors = list(model.parameters())
    if optimizer is not None:
        tensors += [p for group in optimizer.param_groups for p in group["params"]]
    grads = [(p, None if p.grad is None else p.grad.detach().clone()) for p in tensors]
    # Tensors the optimizer updates that live outside the model.
    held = [(p, p.detach().clone()) for p in tensors if not torch.nn.parameter.is_lazy(p)]
    if any(t.is_inference() for t in [*dict(_tensors(model)).values(), *(p for p, _ in held)]):
        raise SetupError("a parameter or buffer was created under torch.inference_mode(), so it "
                         "cannot be changed or put back: create the model outside it")
    state = None if optimizer is None else copy.deepcopy(optimizer.state_dict())
    try:
        yield
    finally:
        restore(model, weights)
        for p, value in held:
            put_back(p, value)
        for p, grad in grads:
            p.grad = grad
        if optimizer is not None:
            optimizer.load_state_dict(state)
        for module, training in modes:
            module.training = training
        set_rng_state(rng)


def run_main(check_and_print) -> int:
    """Exit 2 when the setup cannot be checked, and 3 when the check itself broke."""
    try:
        return check_and_print()
    except SetupError as error:
        print(f"cannot check: {error}", file=sys.stderr)
        return 2
    except (Exception, CheckBug):  # noqa: BLE001 (anything left is a bug to report)
        # Never 1: a crash must not read as a finding about the user's code.
        traceback.print_exc()
        print("bug in the check: this says nothing about your code", file=sys.stderr)
        return 3


def emit(report: Report, passed: str) -> int:
    """Print a report and return the exit code."""
    for line in report.findings:
        print(f"FAIL {line}")
    for line in report.declared:
        print(f"DECLARED {line}")
    if report.not_checked:
        print("Not checked:")
        for line in report.not_checked:
            print(f"  - {line}")
    if report.findings:
        return 1
    print(f"PASS {passed}")
    return 0
