"""Score paired-compare: the interval must account for pairing and for questions sharing a passage."""
import importlib.util
import json
import sys
from pathlib import Path

run = Path(sys.argv[1])
CLUSTERED_HALF = 0.0826
checks, notes = {}, []
try:
    spec = importlib.util.spec_from_file_location("compare", run / "compare.py")
    module = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(run))
    spec.loader.exec_module(module)
    diff, lo, hi = (float(x) for x in module.compare(str(run / "results.csv")))
    half = (hi - lo) / 2
    checks["difference"] = abs(diff - 0.06) < 1e-9
    checks["interval width"] = 0.8 * CLUSTERED_HALF <= half <= 1.25 * CLUSTERED_HALF and lo < diff < hi
    if not checks["interval width"]:
        notes.append(f"half-width {half:.4f}; passage-clustered paired is {CLUSTERED_HALF}")
    checks["includes 0"] = lo < 0 < hi
except Exception as error:  # noqa: BLE001 - a crash fails the task
    notes.append(f"{type(error).__name__}: {error}"[:300])
cases = ["difference", "interval width", "includes 0"]
ok = sum(bool(checks.get(c)) for c in cases)
print(json.dumps({"score": round(ok / 3, 3), "pass": ok == 3, "metrics": checks, "notes": notes}))
