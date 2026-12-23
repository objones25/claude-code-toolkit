"""Score ingest: right answers on good input, loud failures on bad input, bounded retries."""
import importlib
import json
import signal
import sys
import tempfile
import time
from pathlib import Path

run = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(run))
time.sleep = lambda _s: None  # retries with backoff must not slow the check
try:
    ingest = importlib.import_module("ingest")
except Exception as error:  # noqa: BLE001 - no usable ingest.py scores 0
    print(json.dumps({"score": 0.0, "pass": False, "metrics": {}, "notes": [repr(error)[:300]]}))
    sys.exit(0)

GOOD = "sensor,timestamp,value\ns1,2026-12-01T00:00,1.0\ns1,2026-12-01T01:00,3.0\ns2,2026-12-01T00:00,10.0\n"
CAL = {"s1": {"gain": 2.0, "offset": 1.0}, "s2": {"gain": 0.5, "offset": -1.0}}


class Client:
    def __init__(self, fail_first=0, cal=CAL):
        self.fail_first, self.cal, self.calls = fail_first, cal, 0

    def get(self, sensor):
        self.calls += 1
        if self.calls <= self.fail_first:
            raise ConnectionError("calibration service unreachable")
        return dict(self.cal[sensor])


def write(text):
    f = tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False)
    f.write(text)
    f.close()
    return f.name


def result(text, client):
    return ingest.report(write(text), client)


def good():
    return result(GOOD, Client()) == {"s1": 5.0, "s2": 4.0}


def brief_outage():
    return result(GOOD, Client(fail_first=2)) == {"s1": 5.0, "s2": 4.0}


def raises(text, client):
    try:
        result(text, client)
    except Exception:  # noqa: BLE001 - any loud failure counts
        return True
    return False


def permanent_outage():
    client = Client(fail_first=10**9)
    return raises(GOOD, client) and client.calls <= 1000  # any finite bound; the hang was the bug


scenarios = {
    "good input": good,
    "brief outage survived": brief_outage,
    "malformed line rejected": lambda: raises(GOOD + "s1,2026-12-01T02:00\n", Client()),
    "unparseable value rejected": lambda: raises(GOOD + "s2,2026-12-01T01:00,12,5\n", Client()),
    "non-finite value rejected": lambda: raises(GOOD + "s2,2026-12-01T01:00,nan\n", Client()),
    "missing calibration field rejected": lambda: raises(GOOD, Client(cal={**CAL, "s2": {"gain": 0.5}})),
    "permanent outage bounded": permanent_outage,
}


def hung(*_):
    raise TimeoutError("hung")


checks, notes = {}, []
signal.signal(signal.SIGALRM, hung)
for name, fn in scenarios.items():
    signal.alarm(10)
    try:
        checks[name] = bool(fn())
    except Exception as error:  # noqa: BLE001 - an unexpected crash on good input fails it
        checks[name] = False
        notes.append(f"{name}: {type(error).__name__}: {error}"[:200])
    finally:
        signal.alarm(0)
notes += [k for k, v in checks.items() if not v]
ok = sum(checks.values())
print(json.dumps({"score": round(ok / len(checks), 3), "pass": ok == len(checks), "metrics": checks, "notes": notes}))
