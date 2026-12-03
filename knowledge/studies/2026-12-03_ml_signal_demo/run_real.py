# 2026-12-03: created by researcher ml-signal-demo, plan G38 block 2 (owner decision DX60).
"""Block 2: the one real-data look, to 2021-12-31, with the settings fixed in plan.md.

One run per target (xs, meta) and model (logistic, LightGBM, XGBoost). No tuning. The script refuses to
run again once data/real_summary.json exists: the look is recorded once (plan.md, block 2).

Run from the repo root:
    PYTHONPATH=.:knowledge/studies/2026-12-03_ml_signal_demo python \
        knowledge/studies/2026-12-03_ml_signal_demo/run_real.py --jobs 6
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
from joblib import Parallel, delayed

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = f"{HERE}/data/real_summary.json"
MDA_REPEATS = 5
HEADLINE = {
    "xs": ["ic_mean", "ic_t", "spread_mean", "turnover"],
    "meta": ["uplift", "ic_mean", "pnl_diff_t", "precision", "hit_rate"],
}


def block_ic(df: pd.DataFrame, target: str) -> float:
    ret, n = ("fwd", 10) if target == "xs" else ("fwd_ex", 5)
    return float(mlsig.monthly_ic(df, ret, n).mean())


def permute(X: pd.DataFrame, f: str, dates: np.ndarray, rng) -> np.ndarray:
    """ETF features: shuffled across ETFs within each month. Macro features (one value per month):
    the months' values shuffled across the block's months, still constant within a month.
    """
    v = X[f].to_numpy().copy()
    if f in mlsig.MACRO:
        um = np.unique(dates)
        val = pd.Series(v).groupby(dates).first().reindex(um).to_numpy()
        mp = dict(zip(um, rng.permutation(val)))
        return np.array([mp[d] for d in dates])
    for d in np.unique(dates):
        ix = np.where(dates == d)[0]
        v[ix] = v[rng.permutation(ix)]
    return v


def mda(fits: list, target: str, seed: int = 0) -> dict:
    """Mean decrease in the test block's mean monthly IC when one feature is permuted within the block's months."""
    rng = np.random.default_rng(seed)
    drops = {f: [] for f in mlsig.FEATURES}
    for _, mdl, te in fits:
        te = te.copy()
        te["score"] = mdl.predict_proba(te[mlsig.FEATURES])[:, 1]
        base = block_ic(te, target)
        dates = te["date"].to_numpy()
        for f in mlsig.FEATURES:
            d = []
            for _ in range(MDA_REPEATS):
                X = te[mlsig.FEATURES].copy()
                X[f] = permute(X, f, dates, rng)
                tp = te.assign(score=mdl.predict_proba(X)[:, 1])
                d.append(base - block_ic(tp, target))
            drops[f].append(float(np.mean(d)))
    return {
        f: {"mean": float(np.mean(v)), "se": float(np.std(v, ddof=1) / np.sqrt(len(v)))}
        for f, v in drops.items()
    }


def one_run(pan: pd.DataFrame, target: str, model: str):
    warnings.filterwarnings("ignore")
    t0 = time.time()
    res = mlsig.walk_forward(pan, target, model, keep_models=True)
    met = mlsig.metrics(res, target)
    imp = mda(res["fits"], target)
    keep = ["date", "ticker", "score", "fwd_rank", "fwd", "fwd_ex", res["ycol"], "base"]
    sc = (
        res["oos"][keep]
        .rename(columns={res["ycol"]: "label"})
        .assign(target=target, model=model)
    )
    return target, model, met, imp, sc, time.time() - t0


def percentile_vs_null(
    val: float, target: str, model: str, col: str, syn: pd.DataFrame
) -> dict:
    g = syn[(syn.world == "noise") & (syn.target == target) & (syn.model == model)][
        f"oos_{col}"
    ].dropna()
    return {
        "value": val,
        "pct_of_noise_seeds_below": float((g < val).mean() * 100),
        "noise_p50": float(g.median()),
        "noise_p95": float(g.quantile(0.95)),
        "noise_max": float(g.max()),
        "n_seeds": int(len(g)),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--jobs", type=int, default=6)
    a = ap.parse_args()
    if os.path.exists(OUT):
        sys.exit(
            f"{OUT} exists: the real-data look is recorded once (plan.md). Refusing to run again."
        )
    t0 = time.time()
    real = mlsig.load_real()
    assert real["tr"].index.max() <= pd.Timestamp(mlsig.CLOCK)
    pan = mlsig.build_panel(real["tr"], real["rf_d"], real["macro"])
    assert pan["date"].max() < pd.Timestamp(mlsig.CLOCK)
    out = Parallel(n_jobs=a.jobs, verbose=5)(
        delayed(one_run)(pan, tg, m) for tg in ("xs", "meta") for m in mlsig.MODELS
    )
    syn = pd.read_csv(f"{HERE}/data/synthetic_runs.csv")
    summ = {"runs": {}, "settings": {}}
    scores = []
    for tg, m, met, imp, sc, sec in out:
        summ["runs"][f"{tg}/{m}"] = {
            "oos": met["oos"],
            "ins": met["ins"],
            "mda": imp,
            "vs_noise": {
                c: percentile_vs_null(met["oos"][c], tg, m, c, syn)
                for c in HEADLINE[tg]
            },
            "seconds": round(sec, 1),
        }
        scores.append(sc)
    sc = pd.concat(scores, ignore_index=True)
    sc["date"] = pd.to_datetime(sc["date"]).dt.strftime("%Y-%m-%d")
    sc.to_csv(f"{HERE}/data/real_oos_scores.csv.gz", index=False, float_format="%.5g")
    summ["settings"] = {
        "clock": mlsig.CLOCK,
        "panel_rows": int(len(pan)),
        "panel_first": str(pan["date"].min().date()),
        "panel_last_feature_month": str(pan["date"].max().date()),
        "n_tickers": int(pan["ticker"].nunique()),
        "trend_on_share": float(pan["trend_on"].mean()),
        "test_years": [mlsig.TEST_YEARS[0], mlsig.TEST_YEARS[-1]],
        "mda_repeats": MDA_REPEATS,
        "mda_metric": "drop in the test block's mean monthly rank IC; ETF features shuffled across ETFs within "
        "each month, macro features shuffled across the block's months (constant within a month)",
        "seconds": round(time.time() - t0, 1),
        "run_at": time.strftime("%Y-%m-%d %H:%M %z"),
    }
    json.dump(summ, open(OUT, "w"), indent=1)
    for k, v in summ["runs"].items():
        print(
            k,
            {c: round(x["value"], 4) for c, x in v["vs_noise"].items()},
            {c: round(x["pct_of_noise_seeds_below"]) for c, x in v["vs_noise"].items()},
        )


if __name__ == "__main__":
    main()
