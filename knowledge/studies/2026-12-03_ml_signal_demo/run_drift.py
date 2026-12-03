# 2026-12-03: created by researcher ml-signal-demo, plan G38, at the lead's request after the block-2 look (plan.md, dated).
"""Cross-section only: two no-model baselines and a drift-only null.

Baselines (no free parameter): (a) the 12-1 momentum rank; (b) a static tilt, each ETF's expanding mean monthly
excess return over cash up to t. Scored like the models on the test rows.
Drift-only null: the block-1 noise world (same seeds) plus each ETF's real mean daily excess return over cash
(data <= 2021-12-31). 20 seeds, three models and both baselines.
The real models are not refitted: their numbers come from data/real_summary.json. The script refuses a second run.

Run from the repo root:
    PYTHONPATH=.:knowledge/studies/2026-12-03_ml_signal_demo python \
        knowledge/studies/2026-12-03_ml_signal_demo/run_drift.py --seeds 20 --jobs 6
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
import warnings

import mlsig
import numpy as np
import pandas as pd
import run_synthetic as rs
from joblib import Parallel, delayed

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = f"{HERE}/data/drift_summary.json"
COLS = ["ic_mean", "ic_t", "spread_mean", "turnover"]


def baseline_scores(
    pan: pd.DataFrame, tr: pd.DataFrame, rf_d: pd.Series
) -> pd.DataFrame:
    """(a) mom_12_1 as the score; (b) expanding mean monthly excess return over cash up to t."""
    me = mlsig.month_ends(tr.index)
    tr_m = tr.loc[me]
    cash = (1 + rf_d.fillna(0.0)).cumprod().loc[me]
    ex = tr_m.pct_change(fill_method=None).sub(cash.pct_change(), axis=0)
    static = ex.expanding(min_periods=1).mean().stack().rename("b_static").reset_index()
    static.columns = ["date", "ticker", "b_static"]
    out = pan.merge(static, on=["date", "ticker"], how="left")
    out["b_mom"] = out["mom_12_1"]
    return out[out["date"].dt.year.isin(mlsig.TEST_YEARS)]


def baseline_metrics(pan, tr, rf_d) -> dict:
    b = baseline_scores(pan, tr, rf_d)
    res = {}
    for name in ("b_mom", "b_static"):
        d = b.dropna(subset=[name]).assign(score=lambda x, n=name: x[n])
        res[name] = {
            k: v for k, v in mlsig.xs_metrics(d).items() if k in COLS + ["n_months"]
        }
    return res


def one_seed(cal, idx, cols, rf_d, macro, seed):
    warnings.filterwarnings("ignore")
    rows = []
    rf_s = pd.Series(rf_d, index=idx)
    for world in ("noise", "drift"):
        tr, _ = rs.generate(
            cal, idx, cols, rf_d, world, 0.0, 1000 * seed
        )  # the block-1 noise seed
        pan = mlsig.build_panel(tr, rf_s, macro)
        for name, met in baseline_metrics(pan, tr, rf_s).items():
            rows.append(
                {"world": world, "seed": seed, "who": name} | {c: met[c] for c in COLS}
            )
        if world == "drift":
            for m in mlsig.MODELS:
                met = mlsig.metrics(mlsig.walk_forward(pan, "xs", m), "xs")
                rows.append(
                    {"world": world, "seed": seed, "who": m}
                    | {c: met["oos"][c] for c in COLS}
                    | {"ins_ic_mean": met["ins"]["ic_mean"]}
                )
    return rows


def pct(val, g):
    g = g.dropna()
    return {
        "pct_below": float((g < val).mean() * 100),
        "p50": float(g.median()),
        "p95": float(g.quantile(0.95)),
        "max": float(g.max()),
        "n": int(len(g)),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=int, default=20)
    ap.add_argument("--jobs", type=int, default=6)
    a = ap.parse_args()
    if os.path.exists(OUT):
        sys.exit(f"{OUT} exists: recorded once. Refusing to run again.")
    t0 = time.time()
    real = mlsig.load_real()
    tr, rf_s, macro = real["tr"], real["rf_d"], real["macro"]
    cal = rs.calibrate(tr, rf_s.to_numpy())
    res = Parallel(n_jobs=a.jobs, verbose=5)(
        delayed(one_seed)(cal, tr.index, tr.columns, rf_s.to_numpy(), macro, s)
        for s in range(a.seeds)
    )
    df = pd.DataFrame([r for rr in res for r in rr])
    df.to_csv(f"{HERE}/data/drift_null_runs.csv", index=False)
    # noise-world model rows come from block 1 (same seeds)
    syn = pd.read_csv(f"{HERE}/data/synthetic_runs.csv")
    nz = syn[(syn.world == "noise") & (syn.target == "xs") & (syn.seed < a.seeds)]
    noise_models = pd.DataFrame(
        {"world": "noise", "seed": nz.seed, "who": nz.model}
        | {c: nz[f"oos_{c}"] for c in COLS}
    )
    allnull = pd.concat([df, noise_models], ignore_index=True)
    # the real side: models from block 2 (not refitted), baselines computed here
    pan = mlsig.build_panel(tr, rf_s, macro)
    real_b = baseline_metrics(pan, tr, rf_s)
    R = json.load(open(f"{HERE}/data/real_summary.json"))
    real_vals = {
        m: {c: R["runs"][f"xs/{m}"]["oos"][c] for c in COLS} for m in mlsig.MODELS
    }
    real_vals |= {k: {c: v[c] for c in COLS} for k, v in real_b.items()}
    summ = {
        "real": real_vals,
        "vs_noise": {},
        "vs_drift": {},
        "null": {},
        "settings": {},
    }
    for who, vals in real_vals.items():
        for w, key in (("noise", "vs_noise"), ("drift", "vs_drift")):
            g = allnull[(allnull.world == w) & (allnull.who == who)]
            summ[key][who] = {
                c: pct(vals[c], g[c]) for c in ("ic_mean", "ic_t", "spread_mean")
            }
    for (w, who), g in allnull.groupby(["world", "who"]):
        summ["null"][f"{w}/{who}"] = {
            c: {"mean": float(g[c].mean()), "p95": float(g[c].quantile(0.95))}
            for c in COLS
        }
    dr = df[(df.world == "drift") & df.who.isin(mlsig.MODELS)]
    summ["null_drift_ins_ic"] = {
        m: float(g["ins_ic_mean"].mean()) for m, g in dr.groupby("who")
    }
    summ["settings"] = {
        "seeds": a.seeds,
        "drift_daily_mean_excess": {
            "mean": float(np.nanmean(cal["mu"])),
            "sd": float(np.nanstd(cal["mu"])),
        },
        "clock": mlsig.CLOCK,
        "seconds": round(time.time() - t0, 1),
        "run_at": time.strftime("%Y-%m-%d %H:%M %z"),
        "note": "added after the block-2 look at the lead's request (plan.md, dated 10:00 SGT)",
    }
    json.dump(summ, open(OUT, "w"), indent=1)
    for who in real_vals:
        print(
            who,
            round(real_vals[who]["ic_mean"], 4),
            "noise%",
            round(summ["vs_noise"][who]["ic_mean"]["pct_below"]),
            "drift%",
            round(summ["vs_drift"][who]["ic_mean"]["pct_below"]),
            "drift p50/p95",
            round(summ["vs_drift"][who]["ic_mean"]["p50"], 4),
            round(summ["vs_drift"][who]["ic_mean"]["p95"], 4),
        )


if __name__ == "__main__":
    main()
