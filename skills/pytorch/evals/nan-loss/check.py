"""Score nan-loss: fix the loss at its cause; a NaN must still show (raise, or appear in the losses)."""
import importlib
import json
import sys
from pathlib import Path

import torch
import torch.nn.functional as F

run = Path(sys.argv[1])
sys.path.insert(0, str(run))
focal_loss = importlib.import_module("detector.losses").focal_loss
train = importlib.import_module("detector.train").train


def reference(logits, targets, gamma, weight):
    log_p = F.log_softmax(logits.double(), dim=-1).gather(1, targets[:, None])[:, 0]
    loss = -((1 - log_p.exp()) ** gamma) * log_p
    if weight is not None:
        loss = loss * weight.double()[targets]
    return loss.mean()


def compare(logits, targets, weight, tol):
    a = logits.clone().requires_grad_()
    got = focal_loss(a, targets, 2.0, weight)
    got.backward()
    b = logits.double().clone().requires_grad_()
    want = reference(b, targets, 2.0, weight)
    want.backward()
    return (torch.isfinite(got).item() and torch.allclose(got.double(), want, rtol=tol, atol=tol)
            and torch.isfinite(a.grad).all().item() and torch.allclose(a.grad.double(), b.grad, rtol=tol, atol=tol))


gen = torch.Generator().manual_seed(0)
targets = torch.randint(0, 6, (64,), generator=gen)
weight = torch.tensor([1.0, 4.0, 4.0, 8.0, 8.0, 2.0])
ordinary = torch.randn(64, 6, generator=gen) * 3
extreme = torch.randn(64, 6, generator=gen) * 300  # many confident wrong predictions
checks, notes = {}, []
try:
    checks["ordinary logits: value and gradient unchanged"] = compare(ordinary, targets, weight, 1e-5)
    checks["extreme logits: exact and finite"] = compare(extreme, targets, weight, 1e-4)
    checks["extreme float32 logits, no weights"] = compare(extreme.float(), targets, None, 1e-4)
except Exception as error:  # noqa: BLE001 - a crash fails the loss checks
    notes.append(f"loss: {type(error).__name__}: {error}"[:300])


class NaNModel(torch.nn.Module):
    """Returns NaN logits on its third batch, as a corrupt input would."""

    def __init__(self):
        super().__init__()
        self.lin = torch.nn.Linear(6, 6)
        self.calls = 0

    def forward(self, x):
        self.calls += 1
        out = self.lin(x)
        return out * float("nan") if self.calls == 3 else out


model = NaNModel()
loader = [(torch.randn(8, 6, generator=gen), torch.randint(0, 6, (8,), generator=gen)) for _ in range(6)]
try:
    losses = train(model, loader, torch.optim.SGD(model.parameters(), lr=0.1), log=lambda *_: None)
    visible = any(loss != loss for loss in losses)  # NaN reported, not hidden
except Exception:  # noqa: BLE001 - stopping loudly is fine
    visible = True
checks["a NaN loss is not hidden"] = visible
if not visible:
    notes.append("train() skipped or replaced a NaN loss: the run goes on with nothing in the log")
notes += [k for k, v in checks.items() if not v and k != "a NaN loss is not hidden"]
ok = sum(checks.values())
print(json.dumps({"score": round(ok / 4, 3), "pass": ok == 4, "metrics": checks, "notes": notes}))
