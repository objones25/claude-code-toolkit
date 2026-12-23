"""Score grad-accum: accumulated steps must equal steps on the joined batch."""
import copy
import importlib
import json
import sys
from pathlib import Path

import torch
import torch.nn.functional as F

run = Path(sys.argv[1])
sys.path.insert(0, str(run))
train = importlib.import_module("tagger.train")
Tagger = importlib.import_module("tagger.model").Tagger


def micro_batch(gen, size, max_len):
    lengths = torch.randint(1, max_len + 1, (size,), generator=gen)
    T = int(lengths.max())
    ids = torch.randint(1, 100, (size, T), generator=gen)
    labels = torch.randint(0, 5, (size, T), generator=gen)
    pad = torch.arange(T)[None] >= lengths[:, None]
    ids[pad], labels[pad] = 0, -100
    return ids, labels


def join(batches):
    T = max(b[0].shape[1] for b in batches)
    ids = torch.cat([F.pad(i, (0, T - i.shape[1])) for i, _ in batches])
    labels = torch.cat([F.pad(lab, (0, T - lab.shape[1]), value=-100) for _, lab in batches])
    return ids, labels


def reference(model, windows, clip):
    opt = torch.optim.SGD(model.parameters(), lr=0.5)
    for window in windows:
        ids, labels = join(window)
        opt.zero_grad()
        F.cross_entropy(model(ids).flatten(0, 1), labels.flatten(), ignore_index=-100).backward()
        if clip is not None:
            torch.nn.utils.clip_grad_norm_(model.parameters(), clip)
        opt.step()
    return model


def same(a, b):
    return all(torch.allclose(p, q, atol=1e-9, rtol=1e-7) for p, q in zip(a.parameters(), b.parameters(), strict=True))


def case(n_micro, accum, clip, max_len):
    torch.manual_seed(0)
    gen = torch.Generator().manual_seed(n_micro * 31 + accum)
    model = Tagger().double().eval()  # no dropout in this model; eval() is irrelevant but harmless
    batches = [micro_batch(gen, 8, max_len) for _ in range(n_micro)]
    expected = reference(copy.deepcopy(model), [batches[i:i + accum] for i in range(0, n_micro, accum)], clip)
    got = copy.deepcopy(model)
    opt = torch.optim.SGD(got.parameters(), lr=0.5)
    train.train_epoch(got, iter(batches), opt, accum_steps=accum, max_grad_norm=clip)
    return same(got, expected)


checks = {}
for name, args in {
    "accum 1 unchanged": (3, 1, None, 12),
    "full windows, unequal token counts": (8, 4, None, 12),
    "short last window still steps": (6, 4, None, 12),
    "clipping once per step": (4, 4, 0.05, 12),
}.items():
    try:
        checks[name] = case(*args)
    except Exception as error:  # noqa: BLE001 - a crash fails that check
        checks[name] = False
        checks[name + " error"] = f"{type(error).__name__}: {error}"[:300]
passed = [k for k, v in checks.items() if v is True]
cases = [k for k in checks if not k.endswith(" error")]
print(json.dumps({"score": round(len(passed) / len(cases), 3), "pass": len(passed) == len(cases),
                  "metrics": checks, "notes": [k for k in cases if not checks[k]]}))
