"""Tests for verify_api.py and check_env.py.

The unit tests import the scripts directly and need nothing beyond pytest. The
release tests build throwaway environments with `uv run --with`, so they need
`uv` and network access to PyPI (or a warm uv cache); a test skips when uv is
missing or cannot build its environment. Point VERIFY_API at another copy of
verify_api.py to test it instead of the one next to this file.

    python -m pytest scripts/tests -q
"""
from __future__ import annotations

import functools
import importlib.util
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

SKILL = Path(__file__).resolve().parents[2]
SCRIPT = Path(os.environ.get("VERIFY_API", SKILL / "scripts" / "verify_api.py"))
PINNED = ("2.5.5", "1.18.1")


def _load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


verify_api = _load(SCRIPT, "verify_api")
check_env = _load(SKILL / "scripts" / "check_env.py", "check_env")

needs_uv = pytest.mark.skipif(shutil.which("uv") is None, reason="needs uv")


# --- unit tests: no network, no numpy -------------------------------------

def test_call_returns_value_or_failed_sentinel():
    assert verify_api._call(lambda: 3) == 3
    assert verify_api._call(lambda: 1 / 0) is verify_api._FAILED


def test_raises_only_for_the_named_exception():
    def boom():
        raise ValueError

    assert verify_api._raises(boom, ValueError) is True
    assert verify_api._raises(boom, TypeError) is False
    assert verify_api._raises(lambda: None, ValueError) is False


def _module_map_signatures() -> dict[str, str]:
    """Rows of the new-functions table in 00-module-map.md, as {path: sig}."""
    text = (SKILL / "references" / "00-module-map.md").read_text()
    table = text.split("**New modules and functions**", 1)[1].split("\n\n", 2)[1]
    rows = {}
    for m in re.finditer(r"^\| `(\w+(?:\.\w+)*)(\(.*?\))` \|", table, re.MULTILINE):
        name, sig = m.groups()
        rows[f"scipy.{name}"] = sig
    return rows


def test_every_module_map_signature_is_compared_by_verify_api():
    rows = _module_map_signatures()
    assert len(rows) >= 13, rows
    expected = dict(verify_api.SIGNATURES)
    for path, sig in rows.items():
        assert expected.get(path) == sig, path


def test_metadata_pins_match_the_tests():
    head = (SKILL / "SKILL.md").read_text().split("---", 2)[1]
    assert f'numpy-version: "{PINNED[0]}"' in head
    assert f'scipy-version: "{PINNED[1]}"' in head


@pytest.mark.parametrize("np_v, sp_v, wanted, unwanted", [
    ("2.5.5", "1.18.1", ["match the references"], ["note:", "WARNING"]),
    ("2.4.4", "1.17.1", ["references target numpy 2.5.x", "scipy < 1.18"],
     ["match the references"]),
    ("1.26.4", "1.15.3", ["WARNING", "np.row_stack", "scipy < 1.16"], []),
])
def test_check_env_drift_notes(np_v, sp_v, wanted, unwanted):
    text = "\n".join(check_env.drift_notes(np_v, sp_v))
    for w in wanted:
        assert w in text, text
    for u in unwanted:
        assert u not in text, text


def test_check_env_stacked_input_note_names_det_and_lu_as_exceptions():
    text = "\n".join(check_env.drift_notes("2.4.4", "1.15.3"))
    note = next(line for line in text.splitlines() if "scipy < 1.16" in line)
    assert "det" in note and "lu" in note, note


# --- release tests: real numpy/scipy wheels via uv ------------------------

@functools.cache
def run(numpy: str | None, scipy: str | None,
        python: str = "3.13") -> tuple[int, str]:
    cmd = ["uv", "run", "-q", "--isolated", "--no-project", "--python", python]
    if numpy:
        cmd += ["--with", f"numpy=={numpy}"]
    if scipy:
        cmd += ["--with", f"scipy=={scipy}"]
    cmd += ["python", "-I", str(SCRIPT)]
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=900,
                       check=False)
    # verify_api.py prints its first header before importing anything, so
    # empty stdout with a failure means uv could not build the environment.
    if p.returncode != 0 and not p.stdout:
        pytest.skip(f"uv could not build the environment: {p.stderr[-300:]}")
    return p.returncode, p.stdout


def _counts(out: str) -> tuple[int, int]:
    """(checks passed, problems) from the summary line."""
    m = re.search(r"^(-?\d+) checks passed, (-?\d+) problems\.$", out, re.MULTILINE)
    assert m, out
    return int(m.group(1)), int(m.group(2))


@needs_uv
def test_pinned_versions_report_no_drift():
    code, out = run(*PINNED)
    assert code == 0, out
    # One count per SIGNATURES entry, per removal and required-API group, and
    # per behavior check: add an entry or check, raise the number.
    assert _counts(out) == (63, 0)


@needs_uv
def test_previous_release_drift_is_reported():
    code, out = run("2.4.4", "1.17.1")
    assert code == 1, out
    # 9 DRIFT, 1 STILL PRESENT (row_stack) and 6 CHANGED lines.
    assert _counts(out) == (47, 16)
    assert "DRIFT    numpy.sort" in out
    assert "DRIFT    scipy.optimize.elementwise.find_minimum" in out
    assert "DRIFT    scipy.integrate.nsum" in out
    assert "CHANGED  batched scipy.linalg.svd returns a tuple" in out
    assert "CHANGED  cho_factor zeroes the unused triangle" in out
    assert "CHANGED  np.linalg.eig returns complex" in out
    assert "CHANGED  assigning arr.shape warns" in out


@needs_uv
def test_sentinel_defaults_print_without_memory_addresses():
    _, out = run("2.4.4", "1.17.1")
    assert "atol=<sentinel>" in out
    assert "object object at 0x" not in out


@needs_uv
def test_numpy_20_to_23_not_called_numpy_1x():
    code, out = run("2.3.5", "1.17.1")
    assert code == 1, out
    assert "STILL PRESENT: np.in1d, np.trapz, np.row_stack" in out
    assert "numpy 1.x" not in out


@needs_uv
def test_missing_numpy_exits_1():
    code, out = run(None, None)
    assert code == 1, out
    assert "numpy not importable" in out
