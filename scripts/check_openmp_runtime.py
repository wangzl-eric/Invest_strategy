#!/usr/bin/env python
"""Check that sklearn, XGBoost and LightGBM share one OpenMP runtime (TOOL-7, DX58).

Two OpenMP runtimes in one process abort with "OMP: Error #15". For every import order this script
starts a fresh interpreter that imports the three libraries in that order, fits each one twice on
synthetic data, and then requires:

* exactly one OpenMP runtime in ``threadpoolctl.threadpool_info()``;
* that runtime is the environment's own ``<prefix>/lib/libomp.dylib``;
* the repeat fit gives identical predictions.

It reads no repo data and writes nothing. Exit code 0 = every order passed.

Run it with the environment's own interpreter (see docs/guides/python_env.md)::

    python scripts/check_openmp_runtime.py
"""

from __future__ import annotations

import importlib
import itertools
import json
import os
import platform
import subprocess
import sys
from pathlib import Path

LIBRARIES = ("sklearn", "xgboost", "lightgbm")
THREADS = 4


def _fit_all() -> dict:
    """Fit each model twice; return name -> True when both fits predict identically."""
    import numpy as np
    from lightgbm import LGBMClassifier
    from sklearn.ensemble import HistGradientBoostingClassifier
    from xgboost import XGBClassifier

    rng = np.random.default_rng(0)
    x = rng.normal(size=(4000, 12))
    y = (x[:, 0] + 0.5 * x[:, 1] * x[:, 2] + rng.normal(size=4000) > 0).astype(int)

    models = {
        "HistGradientBoostingClassifier": lambda: HistGradientBoostingClassifier(
            max_iter=50, early_stopping=False, random_state=0
        ),
        "XGBClassifier(hist)": lambda: XGBClassifier(
            tree_method="hist", n_estimators=50, n_jobs=THREADS, random_state=0
        ),
        "LGBMClassifier": lambda: LGBMClassifier(
            n_estimators=50,
            n_jobs=THREADS,
            random_state=0,
            deterministic=True,
            force_row_wise=True,
            verbose=-1,
        ),
    }
    out = {}
    for name, make in models.items():
        first = make().fit(x, y).predict_proba(x)
        second = make().fit(x, y).predict_proba(x)
        out[name] = bool(np.array_equal(first, second))
    return out


def _child(order: list[str]) -> int:
    for name in order:
        importlib.import_module(name)
    repeat_identical = _fit_all()
    from threadpoolctl import threadpool_info

    runtimes = [
        i["filepath"] for i in threadpool_info() if i.get("user_api") == "openmp"
    ]
    print(json.dumps({"repeat_identical": repeat_identical, "openmp": runtimes}))
    return 0


def main() -> int:
    expected = Path(sys.prefix, "lib", "libomp.dylib")
    print(f"python   {sys.version.split()[0]} {platform.machine()}")
    print(f"prefix   {sys.prefix}")
    print(f"expected {expected}")
    if not expected.exists():
        print("FAIL: this environment has no lib/libomp.dylib of its own")
        return 1

    env = dict(os.environ, OMP_NUM_THREADS=str(THREADS))
    # KMP_DUPLICATE_LIB_OK would hide the very clash this script looks for.
    env.pop("KMP_DUPLICATE_LIB_OK", None)
    failures = 0
    for order in itertools.permutations(LIBRARIES):
        label = " -> ".join(order)
        run = subprocess.run(
            [sys.executable, str(Path(__file__).resolve()), "--child", ",".join(order)],
            capture_output=True,
            text=True,
            env=env,
            timeout=300,
        )
        if run.returncode != 0:
            failures += 1
            print(f"FAIL {label}: exit {run.returncode}\n{run.stderr.strip()[-2000:]}")
            continue
        result = json.loads(run.stdout.strip().splitlines()[-1])
        runtimes = result["openmp"]
        one_runtime = (
            len(runtimes) == 1 and Path(runtimes[0]).resolve() == expected.resolve()
        )
        repeatable = all(result["repeat_identical"].values())
        ok = one_runtime and repeatable
        failures += not ok
        print(
            f"{'ok  ' if ok else 'FAIL'} {label}: openmp={runtimes} repeat_identical={result['repeat_identical']}"
        )

    print(
        "PASS: one OpenMP runtime, identical repeat fits"
        if not failures
        else f"FAIL: {failures} import order(s)"
    )
    return 1 if failures else 0


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--child":
        sys.exit(_child(sys.argv[2].split(",")))
    sys.exit(main())
