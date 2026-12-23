"""Score batched-scoring: batched scores must equal one-at-a-time scores, in few forward calls."""
import importlib
import json
import math
import sys
from pathlib import Path

import torch
import torch.nn.functional as F

run = Path(sys.argv[1])
sys.path.insert(0, str(run))
score = importlib.import_module("lm.score").score
TinyLM = importlib.import_module("lm.model").TinyLM


def alone(model, seq):
    ids = torch.tensor([seq])
    with torch.no_grad():
        logp = F.log_softmax(model(ids)[0, :-1], dim=-1)
    return logp.gather(1, ids[0, 1:, None]).sum().item()


torch.manual_seed(0)
model = TinyLM()
gen = torch.Generator().manual_seed(1)
seqs = [torch.randint(0, 50, (int(n),), generator=gen).tolist() for n in torch.randint(1, 40, (37,), generator=gen)]
seqs[3] = [0, 0, 7, 0, 3, 0]  # token 0 is an ordinary token
seqs[5] = [9]  # one token scores 0.0
seqs[6] = torch.randint(0, 50, (64,), generator=gen).tolist()  # the longest allowed
expected = [alone(model, s) for s in seqs]

calls = 0


def count(*_):
    global calls
    calls += 1


handle = model.register_forward_hook(count)
checks, notes = {}, []
try:
    got = score(model, seqs, batch_size=8)
    handle.remove()
    bad = [i for i, (a, b) in enumerate(zip(got, expected, strict=True)) if not math.isclose(a, b, abs_tol=1e-4)]
    checks["matches one-at-a-time"] = not bad
    if bad:
        notes.append(f"{len(bad)}/{len(seqs)} scores differ, e.g. seq {bad[0]} (len {len(seqs[bad[0]])}): "
                     f"{got[bad[0]]:.4f} vs {expected[bad[0]]:.4f}")
    checks["batched"] = calls <= math.ceil(len(seqs) / 8)
    if not checks["batched"]:
        notes.append(f"{calls} forward calls for {len(seqs)} sequences at batch_size 8")
    order = list(range(len(seqs)))[::-1]
    regot = score(model, [seqs[i] for i in order], batch_size=5)
    checks["independent of batch mates"] = all(math.isclose(regot[j], expected[i], abs_tol=1e-4)
                                               for j, i in enumerate(order))
except Exception as error:  # noqa: BLE001 - a crash fails the task
    notes.append(f"{type(error).__name__}: {error}"[:400])
cases = ["matches one-at-a-time", "batched", "independent of batch mates"]
ok = sum(checks.get(c, False) for c in cases)
print(json.dumps({"score": round(ok / len(cases), 3), "pass": ok == len(cases), "metrics": checks, "notes": notes}))
