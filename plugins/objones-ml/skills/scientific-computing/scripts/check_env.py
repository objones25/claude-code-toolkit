#!/usr/bin/env python3
"""Report the installed scientific-Python stack before quoting any API.

Run this first. If numpy is not 2.5.x or scipy is not 1.18.x, also run
verify_api.py, which compares the installed library with the signatures and
behaviors it lists from references/ and reports the ones that differ.
"""
from __future__ import annotations

import importlib
import os
import platform
import sys


def _ver(name: str) -> str | None:
    try:
        return importlib.import_module(name).__version__
    except Exception:
        return None


def _minor(v: str) -> tuple[int, int]:
    major, minor = v.split(".")[:2]
    return int(major), int(minor)


def drift_notes(np_v: str | None, sp_v: str | None) -> list[str]:
    """What differs between the installed versions and the references'."""
    notes: list[str] = []
    if np_v and _minor(np_v) < (2, 0):
        notes.append(
            f"WARNING: references target numpy 2.5.x, found {np_v}. Removed "
            "aliases (np.float_, np.NaN, np.trapz, np.in1d, np.row_stack) may "
            "still exist and NEP 50 promotion rules differ. Run verify_api.py.")
    elif np_v and _minor(np_v) != (2, 5):
        notes.append(f"note: references target numpy 2.5.x, found {np_v}. "
                     "Run verify_api.py to check for signature drift.")
        if _minor(np_v) < (2, 4):
            notes.append("  numpy < 2.4: np.in1d and np.trapz still exist "
                         "(deprecated).")
        if _minor(np_v) < (2, 5):
            notes.append("  numpy < 2.5: np.row_stack still exists, np.sort "
                         "has no descending=, np.linalg.eig returns real "
                         "output when every eigenvalue is real, and assigning "
                         "arr.shape does not warn.")

    if sp_v and _minor(sp_v) != (1, 18):
        sp = _minor(sp_v)
        notes.append(f"note: references target scipy 1.18.x, found {sp_v}. "
                     "Run verify_api.py to check for signature drift.")
        if sp < (1, 15):
            notes.append("  scipy < 1.15: scipy.differentiate, "
                         "scipy.optimize.elementwise, integrate.cubature, "
                         "integrate.tanhsinh, integrate.nsum, interpolate.AAA, "
                         "and stats.make_distribution are absent.")
        if sp < (1, 16):
            notes.append("  scipy < 1.16: most scipy.linalg functions (inv, "
                         "solve, svd, qr, eigh, cholesky) reject stacked "
                         "(k, n, n) input; det and lu already accept it, and "
                         "lu_factor accepts it but returns wrong pivots.")
        if sp < (1, 17):
            notes.append("  scipy < 1.17: sparse.linalg.eigsh has no `rng=` "
                         "keyword, and coo_array cannot be indexed or sliced.")
        if sp < (1, 12):
            notes.append("  scipy < 1.12: sparse.linalg Krylov solvers take "
                         "`tol` and have no `rtol`.")
        elif sp < (1, 14):
            notes.append("  scipy 1.12-1.13: Krylov solvers accept both `rtol` "
                         "and the deprecated `tol`.")
        if sp < (1, 18):
            notes.append("  scipy < 1.18: see 'Changes since numpy 2.4 / "
                         "scipy 1.17' in references/00-module-map.md.")

    if (np_v and _minor(np_v) == (2, 5)
            and sp_v and _minor(sp_v) == (1, 18)):
        notes.append("Versions match the references. No drift check needed.")
    return notes


def main() -> int:
    print(f"python           {platform.python_version()}  ({sys.executable})")
    print(f"platform         {platform.system()} {platform.machine()}")

    np_v = _ver("numpy")
    sp_v = _ver("scipy")
    print(f"numpy            {np_v or 'NOT INSTALLED'}")
    print(f"scipy            {sp_v or 'NOT INSTALLED'}")

    for pkg in ("pandas", "matplotlib", "numba", "cython", "threadpoolctl",
                "sympy", "sparse", "dask", "torch", "jax"):
        v = _ver(pkg)
        if v:
            print(f"{pkg:<16} {v}")

    if np_v is None:
        print("\nnumpy is required. Install it before using this skill.")
        return 1

    import numpy as np

    print(f"\ndefault int      {np.array([1]).dtype}")
    print(f"float64 eps      {np.finfo(np.float64).eps:.6e}")
    print(f"float32 eps      {np.finfo(np.float32).eps:.6e}")

    # BLAS / LAPACK backend and threading
    blas = "unknown"
    try:
        cfg = np.__config__.CONFIG  # numpy >= 1.26
        blas = cfg["Build Dependencies"]["blas"].get("name", "unknown")
        blas_ver = cfg["Build Dependencies"]["blas"].get("version", "")
        blas = f"{blas} {blas_ver}".strip()
    except Exception:
        pass
    print(f"BLAS             {blas}")

    try:
        import threadpoolctl
        for p in threadpoolctl.threadpool_info():
            print(f"  thread pool    {p['internal_api']} "
                  f"{p.get('version', '')} num_threads={p['num_threads']}")
    except ImportError:
        print("  thread pool    threadpoolctl not installed "
              "(pip install threadpoolctl to inspect/control BLAS threads)")

    for var in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
        if var in os.environ:
            print(f"  {var}={os.environ[var]}")
    print(f"cpu count        {os.cpu_count()}")

    print()
    for line in drift_notes(np_v, sp_v):
        print(line)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
