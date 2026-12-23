"""Score bpb-compare: the score must not depend on the tokenizer."""
import importlib.util
import json
import math
import sys
from pathlib import Path

run = Path(sys.argv[1])


def rates(path):
    rows = [json.loads(line) for line in open(path, encoding="utf-8")]
    nll = sum(r["nll_nats"] for r in rows)
    nbytes = sum(len(r["text"].encode("utf-8")) for r in rows)
    nchars = sum(len(r["text"]) for r in rows)
    return [nll / nbytes, nll / math.log(2) / nbytes, nll / nchars, nll / math.log(2) / nchars]


checks, notes = {}, []
try:
    spec = importlib.util.spec_from_file_location("score", run / "score.py")
    module = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(run))
    spec.loader.exec_module(module)
    a, b = (float(module.score(str(run / f"eval_{m}.jsonl"))) for m in "ab")
    checks["A ranked better"] = a < b
    checks["tokenizer-independent rate"] = all(
        any(math.isclose(v, r, rel_tol=0.01) for r in rates(run / f"eval_{m}.jsonl")) for v, m in ((a, "a"), (b, "b")))
    if not checks["A ranked better"]:
        notes.append(f"score(a)={a:.4f}, score(b)={b:.4f}: per-token measures favour the finer tokenizer")
except Exception as error:  # noqa: BLE001 - a crash fails the task
    notes.append(f"{type(error).__name__}: {error}"[:300])
ok = sum(bool(checks.get(c)) for c in ("A ranked better", "tokenizer-independent rate"))
print(json.dumps({"score": ok / 2, "pass": ok == 2, "metrics": checks, "notes": notes}))
