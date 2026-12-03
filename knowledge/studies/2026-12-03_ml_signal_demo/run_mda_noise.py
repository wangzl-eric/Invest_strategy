# 2026-12-03: created by researcher ml-signal-demo, plan G38 block 2 (synthetic only, run before the real look).
"""The noise band for MDA feature importance: the same MDA on pure-noise synthetic panels (block-1 seeds 0-9).

Run from the repo root:
    PYTHONPATH=.:knowledge/studies/2026-12-03_ml_signal_demo python \
        knowledge/studies/2026-12-03_ml_signal_demo/run_mda_noise.py --seeds 10 --jobs 6
"""
from __future__ import annotations

import argparse
import json
import os
import warnings

import mlsig
import numpy as np
import pandas as pd
import run_real as rr
import run_synthetic as rs
from joblib import Parallel, delayed

HERE = os.path.dirname(os.path.abspath(__file__))


def one_seed(cal, idx, cols, rf_d, macro, seed):
    warnings.filterwarnings("ignore")
    tr, _ = rs.generate(
        cal, idx, cols, rf_d, "noise", 0.0, 1000 * seed
    )  # the block-1 noise world's seed
    pan = mlsig.build_panel(tr, pd.Series(rf_d, index=idx), macro)
    out = {}
    for tg in ("xs", "meta"):
        for m in mlsig.MODELS:
            res = mlsig.walk_forward(pan, tg, m, keep_models=True)
            out[f"{tg}/{m}"] = {
                f: v["mean"] for f, v in rr.mda(res["fits"], tg).items()
            }
    return seed, out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=int, default=10)
    ap.add_argument("--jobs", type=int, default=6)
    a = ap.parse_args()
    real = mlsig.load_real()
    tr, rf_d = real["tr"], real["rf_d"].to_numpy()
    cal = rs.calibrate(tr)
    res = Parallel(n_jobs=a.jobs, verbose=5)(
        delayed(one_seed)(cal, tr.index, tr.columns, rf_d, real["macro"], s)
        for s in range(a.seeds)
    )
    summ = {"seeds": a.seeds, "runs": {}}
    for key in res[0][1]:
        summ["runs"][key] = {
            f: {
                "p50": float(np.median([r[key][f] for _, r in res])),
                "p95": float(np.quantile([r[key][f] for _, r in res], 0.95)),
                "max": float(np.max([r[key][f] for _, r in res])),
            }
            for f in mlsig.FEATURES
        }
    json.dump(summ, open(f"{HERE}/data/mda_noise.json", "w"), indent=1)
    for key, v in summ["runs"].items():
        print(key, "largest noise p95:", round(max(x["p95"] for x in v.values()), 4))


if __name__ == "__main__":
    main()
