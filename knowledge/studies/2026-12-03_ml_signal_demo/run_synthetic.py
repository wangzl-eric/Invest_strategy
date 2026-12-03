# 2026-12-03: created by researcher ml-signal-demo, plan G38 block 1 (owner decision DX60).
"""Block 1: synthetic panels with the real panel's shape (to 2021-12-31), run through the exact G38 pipeline.

Real data is read only for its shape: trading days, availability, each ETF's daily vol, the daily
correlation matrix, a common vol-clustering scale, cash and the macro series. No model sees a real return.

Run from the repo root:
    PYTHONPATH=.:knowledge/studies/2026-12-03_ml_signal_demo python \
        knowledge/studies/2026-12-03_ml_signal_demo/run_synthetic.py --seeds 20 --jobs 6
"""
from __future__ import annotations

import argparse
import json
import os
import time
import warnings

import mlsig
import numpy as np
import pandas as pd
from joblib import Parallel, delayed
from scipy.stats import norm

HERE = os.path.dirname(os.path.abspath(__file__))
WORLDS = [("noise", 0.0), ("xs", 0.03), ("xs", 0.06), ("meta", 0.04), ("meta", 0.08)]


def calibrate(tr: pd.DataFrame, rf_d=None) -> dict:
    r = tr.pct_change(fill_method=None)
    # 2026-12-03 (lead request, drift-only null): each ETF's mean daily excess return over cash, data <= clock
    mu = (
        r.sub(np.asarray(rf_d), axis=0).mean().to_numpy()
        if rf_d is not None
        else np.zeros(tr.shape[1])
    )
    sig = r.std().to_numpy().copy()
    c = r.corr(min_periods=252).fillna(0.0).to_numpy().copy()
    np.fill_diagonal(c, 1.0)
    w, v = np.linalg.eigh(c)
    c = (v * np.clip(w, 1e-6, None)) @ v.T
    dd = np.sqrt(np.diag(c))
    c = c / np.outer(dd, dd)
    med = r.rolling(21, min_periods=15).std().median(axis=1)
    s = (med / med.median()).fillna(1.0).clip(0.3, 5.0).to_numpy()
    s = s / np.sqrt(np.mean(s**2))
    first = np.array([tr.index.get_loc(tr[k].first_valid_index()) for k in tr.columns])
    return {
        "sig": sig,
        "L": np.linalg.cholesky(c),
        "s": s,
        "first": first,
        "max_offdiag": float(np.max(c - np.eye(len(c)))),
        "mu": mu,
    }


def generate(
    cal: dict,
    idx: pd.DatetimeIndex,
    cols,
    rf_d: np.ndarray,
    world: str,
    k: float,
    seed: int,
):
    rng = np.random.default_rng(seed)
    T, N = len(idx), len(cols)
    r = rf_d[:, None] + cal["s"][:, None] * cal["sig"][None, :] * (
        rng.standard_normal((T, N)) @ cal["L"].T
    )
    live = (
        np.arange(T)[:, None] > cal["first"][None, :]
    )  # the first day is the index base, no return
    if (
        world == "drift"
    ):  # drift-only null: the noise world plus each ETF's real mean excess drift
        r = r + cal["mu"][None, :]
    r[~live] = np.nan
    me = mlsig.month_ends(idx)
    pos = idx.get_indexer(me)
    lr = np.log1p(r)
    rf_cum = np.concatenate(
        [[0.0], np.cumsum(np.log1p(rf_d))]
    )  # log cash, rf_cum[t+1] = through day t
    oracle = []
    if world not in ("noise", "drift"):
        d = norm.ppf(0.5 + k) if world == "meta" else k
        c = np.zeros(
            (T, N)
        )  # cumulative log TR, 0 before an ETF is live; features read only eligible ETFs
        prev = 0
        for j in range(len(pos) - 1):
            p, q = pos[j], pos[j + 1]
            base = c[prev - 1] if prev > 0 else 0.0
            c[prev : p + 1] = base + np.cumsum(np.nan_to_num(lr[prev : p + 1]), axis=0)
            prev = p + 1
            if p < 252:
                continue
            elig = (p - cal["first"]) >= mlsig.MIN_HIST - 1
            mom = np.where(elig, np.exp(c[p - 21] - c[p - 252]) - 1, np.nan)
            days = slice(p + 1, q + 1)
            sm = cal["sig"] * np.sqrt(np.sum(cal["s"][days] ** 2))
            n = q - p
            if world == "xs":
                z = mlsig.normal_score(mom)
                add = np.nan_to_num(d * z * sm / n)
                lr[days] = np.log1p(np.expm1(lr[days]) + add[None, :])
                nxt = np.expm1(np.nansum(lr[days], axis=0))
                ok = ~np.isnan(z)
                if ok.sum() >= 10:
                    oracle.append(
                        pd.Series(z[ok]).rank().corr(pd.Series(nxt[ok]).rank())
                    )
            else:
                cash = np.exp(rf_cum[p - 21 + 1] - rf_cum[p - 252 + 1]) - 1
                on = elig & (mom - cash > 0)
                m1 = np.exp(c[p] - c[p - 21]) - 1
                sgn = np.where(m1 > 0, 1.0, -1.0)
                add = np.where(on, d * sgn * sm / n, 0.0)
                lr[days] = np.log1p(np.expm1(lr[days]) + add[None, :])
                ex = np.expm1(np.nansum(lr[days], axis=0)) - (
                    np.exp(rf_cum[q + 1] - rf_cum[p + 1]) - 1
                )
                for i in np.where(on)[0]:
                    oracle.append((m1[i] > 0, ex[i] > 0))
    tr = np.exp(np.nancumsum(np.nan_to_num(lr), axis=0))
    tr[~(np.arange(T)[:, None] >= cal["first"][None, :])] = np.nan
    if world == "meta" and oracle:
        a = np.array(oracle)
        orc = float(a[a[:, 0], 1].mean() - a[:, 1].mean())
    else:
        orc = float(np.mean(oracle)) if oracle else 0.0
    return pd.DataFrame(tr, index=idx, columns=cols), orc


def one_world(cal, idx, cols, rf_d, macro, world, k, seed, xs_scale=1.0):
    warnings.filterwarnings("ignore")
    t0 = time.time()
    k_eff = k * xs_scale if world == "xs" else k
    tr, orc = generate(
        cal,
        idx,
        cols,
        rf_d,
        world,
        k_eff,
        1000 * seed
        + {"noise": 0, "xs": 1, "meta": 2}[world] * 100
        + int(round(k * 100)),
    )
    pan = mlsig.build_panel(tr, pd.Series(rf_d, index=idx), macro)
    targets = ["xs", "meta"] if world == "noise" else [world]
    rows = []
    for tg in targets:
        for m in mlsig.MODELS:
            res = mlsig.walk_forward(pan, tg, m)
            met = mlsig.metrics(res, tg)
            row = {
                "world": world,
                "strength": k,
                "seed": seed,
                "target": tg,
                "model": m,
                "oracle": orc,
                "rows": int(len(pan)),
            }
            for side in ("oos", "ins"):
                for key, val in met[side].items():
                    row[f"{side}_{key}"] = (
                        json.dumps(val) if isinstance(val, dict) else val
                    )
            rows.append(row)
    return rows, time.time() - t0


def summarise(df: pd.DataFrame) -> dict:
    out = {"null": {}, "detection": {}, "in_vs_out_on_noise": {}, "oracle": {}}
    noise = df[df.world == "noise"]
    stats = {
        "xs": [
            "oos_ic_mean",
            "oos_ic_t",
            "oos_spread_mean",
            "oos_turnover",
            "ins_ic_mean",
        ],
        "meta": [
            "oos_uplift",
            "oos_precision",
            "oos_hit_rate",
            "oos_ic_mean",
            "oos_pnl_diff_t",
            "ins_uplift",
            "ins_ic_mean",
        ],
    }
    for tg, cols in stats.items():
        for m in mlsig.MODELS:
            g = noise[(noise.target == tg) & (noise.model == m)]
            out["null"][f"{tg}/{m}"] = {
                c: {q: float(g[c].quantile(q / 100)) for q in (5, 50, 95)}
                | {"mean": float(g[c].mean())}
                for c in cols
            }
            out["in_vs_out_on_noise"][f"{tg}/{m}"] = {
                "ins_ic_mean": float(g["ins_ic_mean"].mean()),
                "oos_ic_mean": float(g["oos_ic_mean"].mean()),
            }
    for (w, k), g in df[df.world != "noise"].groupby(["world", "strength"]):
        out["oracle"][f"{w}/{k}"] = {
            "mean": float(g["oracle"].mean()),
            "sd": float(g["oracle"].std()),
        }
        for m in mlsig.MODELS:
            gm = g[g.model == m]
            col = "oos_ic_mean" if w == "xs" else "oos_uplift"
            bar = out["null"][f"{w}/{m}"][col][95]
            out["detection"][f"{w}/{k}/{m}"] = {
                "metric": col,
                "null_p95": bar,
                "median": float(gm[col].median()),
                "rate": float((gm[col] > bar).mean()),
                "n_seeds": int(len(gm)),
            }
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=int, default=20)
    ap.add_argument("--jobs", type=int, default=6)
    ap.add_argument("--worlds", default="all")
    a = ap.parse_args()
    real = mlsig.load_real()
    tr, rf_d, macro = real["tr"], real["rf_d"].to_numpy(), real["macro"]
    cal = calibrate(tr)
    worlds = (
        WORLDS
        if a.worlds == "all"
        else [w for w in WORLDS if w[0] in a.worlds.split(",")]
    )
    # Plant strength: b = target gives a cross-sectional oracle rank IC above the target, because the common
    # (correlated) part of the noise does not move ranks. Scale b so the oracle IC equals the target, measured
    # on calibration seeds 900-904 that are not among the evaluation seeds (plan.md, dated change).
    orc = [
        generate(cal, tr.index, tr.columns, rf_d, "xs", 0.06, 900 + i)[1]
        for i in range(5)
    ]
    xs_scale = 0.06 / float(np.mean(orc))
    tasks = [(w, k, s) for (w, k) in worlds for s in range(a.seeds)]
    t0 = time.time()
    res = Parallel(n_jobs=a.jobs, verbose=5)(
        delayed(one_world)(cal, tr.index, tr.columns, rf_d, macro, w, k, s, xs_scale)
        for (w, k, s) in tasks
    )
    rows = [r for rr, _ in res for r in rr]
    df = pd.DataFrame(rows)
    os.makedirs(f"{HERE}/data", exist_ok=True)
    df.to_csv(f"{HERE}/data/synthetic_runs.csv", index=False)
    summ = summarise(df)
    summ["settings"] = {
        "seeds": a.seeds,
        "xs_scale": xs_scale,
        "xs_scale_calibration_oracle_at_b_0.06": orc,
        "worlds": worlds,
        "calibration_max_offdiag_corr": cal["max_offdiag"],
        "clock": mlsig.CLOCK,
        "test_years": [mlsig.TEST_YEARS[0], mlsig.TEST_YEARS[-1]],
        "seconds": round(time.time() - t0, 1),
        "sec_per_world_median": float(np.median([t for _, t in res])),
    }
    json.dump(summ, open(f"{HERE}/data/synthetic_summary.json", "w"), indent=1)
    print(json.dumps(summ["detection"], indent=1))


if __name__ == "__main__":
    main()
