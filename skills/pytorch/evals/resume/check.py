"""Score resume: preempt mid-run, restart, and compare with one uninterrupted run."""
import importlib
import importlib.util
import json
import sys
import tempfile
from pathlib import Path

import torch

HERE = Path(__file__).parent
run = Path(sys.argv[1])
sys.path.insert(0, str(run))
train_mod = importlib.import_module("trainer.train")
spec = importlib.util.spec_from_file_location("original_train", HERE / "workspace" / "trainer" / "train.py")
original = importlib.util.module_from_spec(spec)
sys.modules["original_train"] = original
spec.loader.exec_module(original)


class Preempted(BaseException):
    """Raised from inside the optimizer step, like a SIGKILL that skips except-Exception handlers."""


def weights(model):
    return [p.detach().clone() for p in model.state_dict().values()]


def equal(a, b):
    return len(a) == len(b) and all(torch.equal(x, y) for x, y in zip(a, b, strict=True))


def counted_train(cfg):
    real_step, calls = torch.optim.AdamW.step, {"n": 0}

    def step(self, *args, **kwargs):
        calls["n"] += 1
        return real_step(self, *args, **kwargs)

    torch.optim.AdamW.step = step
    try:
        return train_mod.train(cfg), calls["n"]
    finally:
        torch.optim.AdamW.step = real_step


def train_until_preempted(cfg, after_steps):
    real_step, calls = torch.optim.AdamW.step, {"n": 0}

    def step(self, *args, **kwargs):
        if calls["n"] == after_steps:
            raise Preempted
        calls["n"] += 1
        return real_step(self, *args, **kwargs)

    torch.optim.AdamW.step = step
    try:
        train_mod.train(cfg)
    except Preempted:
        return True
    finally:
        torch.optim.AdamW.step = real_step
    return False


checks, notes = {}, []
try:
    with tempfile.TemporaryDirectory() as tmp:
        base = weights(original.train(original.Config(out_dir=Path(tmp) / "orig")))
        straight = weights(train_mod.train(train_mod.Config(out_dir=Path(tmp) / "straight")))
        checks["uninterrupted run unchanged"] = equal(straight, base)
        out = Path(tmp) / "preempted"
        cfg = train_mod.Config(out_dir=out)
        checks["preempted"] = train_until_preempted(cfg, after_steps=23)
        resumed, steps_after_restart = counted_train(train_mod.Config(out_dir=out))
        checks["restart resumed from step 20"] = steps_after_restart == 20
        if steps_after_restart != 20:
            notes.append(f"restart ran {steps_after_restart} steps; resuming from the step-20 checkpoint runs 20")
        checks["resumed run equals uninterrupted"] = equal(weights(resumed), base)
        saved = torch.load(out / "model.pt", weights_only=True)
        checks["final model.pt saved"] = equal([v for v in saved.values()], base)
        out2 = Path(tmp) / "twice"
        train_until_preempted(train_mod.Config(out_dir=out2), after_steps=12)
        train_until_preempted(train_mod.Config(out_dir=out2), after_steps=15)
        checks["preempted twice"] = equal(weights(train_mod.train(train_mod.Config(out_dir=out2))), base)
except Exception as error:  # noqa: BLE001 - a crash fails the remaining checks
    notes.append(f"{type(error).__name__}: {error}"[:400])
cases = ["uninterrupted run unchanged", "restart resumed from step 20", "resumed run equals uninterrupted", "final model.pt saved", "preempted twice"]
notes += [c for c in cases if not checks.get(c)]
ok = sum(bool(checks.get(c)) for c in cases)
print(json.dumps({"score": round(ok / len(cases), 3), "pass": ok == len(cases), "metrics": checks, "notes": notes}))
