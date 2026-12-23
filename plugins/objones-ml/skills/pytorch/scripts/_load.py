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


def snapshot(model) -> dict:
    return {name: tensor.detach().clone() for name, tensor in _tensors(model)}


def restore(model, saved: dict) -> None:
    with torch.no_grad():
        for name, tensor in _tensors(model):
            if name not in saved:
                continue
            if tensor.shape == saved[name].shape:
                tensor.copy_(saved[name])
            else:  # a cache that was rebuilt at another size
                tensor.data = saved[name].clone()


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
    """Put weights, buffers, train/eval mode, random state and optimizer back afterwards."""
    modes = [(module, module.training) for module in model.modules()]
    weights, rng = snapshot(model), rng_state()
    state = None if optimizer is None else copy.deepcopy(optimizer.state_dict())
    try:
        yield
    finally:
        restore(model, weights)
        if optimizer is not None:
            optimizer.load_state_dict(state)
        for module, training in modes:
            module.training = training
        set_rng_state(rng)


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
