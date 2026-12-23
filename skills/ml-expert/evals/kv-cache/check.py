"""Score kv-cache: cached greedy decoding must equal uncached decoding, one new token per step."""
import importlib
import importlib.util
import json
import sys
from pathlib import Path

import torch

HERE = Path(__file__).parent
run = Path(sys.argv[1])
sys.path.insert(0, str(run))
MiniLM = importlib.import_module("minilm.model").MiniLM
spec = importlib.util.spec_from_file_location("original_model", HERE / "workspace" / "minilm" / "model.py")
original = importlib.util.module_from_spec(spec)
sys.modules["original_model"] = original
spec.loader.exec_module(original)

checks, notes = {"matches uncached": True, "one token per step": True}, []
try:
    for seed, (batch, length, new) in enumerate([(1, 1, 12), (1, 7, 20), (3, 5, 16), (2, 30, 25)]):
        torch.manual_seed(seed)
        model = MiniLM().eval()
        reference = original.MiniLM().eval()
        reference.load_state_dict(model.state_dict())
        ids = torch.randint(0, 128, (batch, length), generator=torch.Generator().manual_seed(seed))
        want = reference.generate(ids, new)
        widths = []
        hook = model.tok.register_forward_hook(lambda _m, args, _o: widths.append(args[0].shape[1]))
        got = model.generate(ids, new)
        hook.remove()
        if not torch.equal(got, want):
            checks["matches uncached"] = False
            first = int((got[0] != want[0]).nonzero()[0]) if got.shape == want.shape else -1
            notes.append(f"batch {batch}, prompt {length}: output differs from uncached (first at position {first})")
        if widths[1:] != [1] * (len(widths) - 1) or len(widths) != new:
            checks["one token per step"] = False
            notes.append(f"batch {batch}, prompt {length}: tokens embedded per step {widths[:6]}...")
except Exception as error:  # noqa: BLE001 - a crash fails the task
    checks = {k: False for k in checks}
    notes.append(f"{type(error).__name__}: {error}"[:400])
ok = sum(checks.values())
print(json.dumps({"score": ok / 2, "pass": ok == 2, "metrics": checks, "notes": notes}))
