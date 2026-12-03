"""IDEA-071 synthetic power check (eda_plan.md §8), through the exact pipeline (pipeline.py).

Synthetic worlds on the real calendar and panel shape. From real data it reads only unconditional
facts: each ETF's start date, mean daily excess return and daily vol (2008-2021), and the median
pairwise correlation of daily returns. No signal is ever paired with a real return here.

    python knowledge/studies/2026-12-03_eda_etf_daily_timing/power.py pilot
    python knowledge/studies/2026-12-03_eda_etf_daily_timing/power.py run --seeds 20 --workers 4
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import pipeline as PL  # noqa: E402

OUT = HERE / "data"
STRENGTHS = [0.0, 0.005, 0.01, 0.02]  # planted timing IC at 10 sessions (plan §8)
GARCH = dict(alpha=0.08, beta=0.90)  # persistence 0.98
DF = 5


def real_facts():
    from checks import build_context

    ctx = build_context()
    cash = (ctx.fred["DTB3"] / 100 / 252).reindex(ctx.ret.index).ffill()
    ex = ctx.ret.sub(cash, axis=0).loc[:"2021-12-31"]
    win = ex.loc["2008-01-02":]
    corr = win.corr(min_periods=500).to_numpy()
    rho = float(np.nanmedian(corr[np.triu_indices_from(corr, 1)]))
    facts = {
        "index": ex.loc["2006-01-01":].index,
        "start": ex.apply(lambda c: c.first_valid_index()),
        "mu": win.mean(),
        "vol": win.std(),
        "rho": rho,
        "classes": ctx.classes,
    }
    return facts


def simulate(facts, kappa: float, seed: int, z_scale: float = 1.0):
    rng = np.random.default_rng(seed)
    idx = facts["index"]
    cols = facts["mu"].index
    T, N = len(idx), len(cols)
    mu, vol = facts["mu"].to_numpy(), facts["vol"].to_numpy()
    rho = facts["rho"]
    a, b = GARCH["alpha"], GARCH["beta"]
    omega = vol**2 * (1 - a - b)
    tscale = np.sqrt((DF - 2) / DF)
    common = rng.standard_t(DF, size=(T, 1)) * tscale
    idio = rng.standard_t(DF, size=(T, N)) * tscale
    eps = np.sqrt(rho) * common + np.sqrt(1 - rho) * idio
    r = np.zeros((T, N))
    s2 = vol**2
    lp = np.zeros(N)
    ef, es = np.zeros(N), np.zeros(N)
    kf, ks = 2 / 17, 2 / 65
    sig_hist = np.zeros((T, N))
    for t in range(T):
        sig = np.sqrt(s2)
        sig_hist[t] = sig
        z = ((ef - es) / sig) / z_scale if t > 64 else np.zeros(N)
        r[t] = mu + sig * (
            kappa * z + eps[t]
        )  # z uses prices up to t-1: return of day t
        lp = lp + np.log1p(np.clip(r[t], -0.95, None))
        ef = ef + kf * (lp - ef)
        es = es + ks * (lp - es)
        s2 = omega + a * (eps[t] ** 2) * s2 + b * s2
    ex = pd.DataFrame(r, index=idx, columns=cols)
    start = facts["start"]
    ex = ex.where(np.asarray(idx)[:, None] >= start.reindex(cols).to_numpy()[None, :])
    eq = facts["classes"].reindex(cols).str.startswith("equity").to_numpy()
    vix = pd.Series(
        100
        * np.sqrt(252)
        * sig_hist[:, eq].mean(1)
        * np.exp(0.1 * rng.standard_normal(T)),
        index=idx,
    )
    vix3m = vix.ewm(span=63, adjust=False).mean()
    return ex, vix, vix3m


def persistence(frame: pd.DataFrame) -> dict:
    ac = frame.apply(lambda c: c.autocorr(1) if c.count() > 50 else np.nan)
    c = frame.corr(min_periods=250).to_numpy()
    return {
        "ac1_median": float(np.nanmedian(ac)),
        "xcorr_median": float(np.nanmedian(c[np.triu_indices_from(c, 1)])),
    }


def world(args):
    facts, strength, kappa, seed, z_scale, hold_days = args
    from knowledge.shared.eda.predictive import pooled_within

    t0 = time.time()
    ex, vix, vix3m = simulate(facts, kappa, seed, z_scale)
    wf = PL.walk_forward(ex, vix, vix3m, facts["classes"])
    fwd = wf["fwd"]
    res = {"strength": strength, "kappa": kappa, "seed": seed}
    for k, name in ((1, "score"), (2, "size"), (3, "weight")):
        st = pooled_within(wf[name], fwd, PL.H)
        res[f"p7_{k}_t"], res[f"p7_{k}_ic"] = st["t"], st["ic_mean"]
        res.update({f"p7_{k}_{a}": v for a, v in persistence(wf[name]).items()})
    bk = PL.book(wf["weight"], ex, hold_days)
    sa = PL.spanning_alpha(bk["net"], bk["b1"])
    res.update(
        {
            "alpha_t": sa["t"],
            "alpha_ann": sa["alpha_ann"],
            "turnover_ann": float(bk["turnover"].mean() * 252),
            "avg_weight": float(bk["avg_weight"].mean()),
            "secs": time.time() - t0,
        }
    )
    return res


def hold_map(tickers):
    from core.universe import TradableRegistry

    return TradableRegistry.load().hold_map(tickers)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["pilot", "smoke", "run"])
    ap.add_argument("--seeds", type=int, default=20)
    ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args()
    OUT.mkdir(exist_ok=True)
    facts = real_facts()
    cal_path = OUT / "power_calibration.json"
    if a.mode == "pilot":
        # z scale and IC per unit kappa, on synthetic paths only
        from knowledge.shared.eda.predictive import pooled_within

        ex0, _, _ = simulate(facts, 0.0, 999)
        lp = np.log1p(ex0).cumsum()
        raw = (
            lp.ewm(span=16, adjust=False).mean() - lp.ewm(span=64, adjust=False).mean()
        ) / ex0.rolling(63).std()
        z_scale = float(raw.stack().std())
        # the planted trend feeds on itself, so IC is not linear in kappa: measure a grid (mean of 5
        # seeds) and interpolate kappa for each target IC
        # a persistent past-return feature has a negative small-sample IC with future returns even with
        # no timing (Stambaugh bias), so a strength is the IC above the kappa = 0 world, not above zero
        ics = {}
        for kappa in (0.0, 0.0025, 0.005, 0.01, 0.015, 0.02, 0.03):
            vals = []
            for sd in range(1000, 1005):
                ex, _, _ = simulate(facts, kappa, sd, z_scale)
                lp = np.log1p(ex).cumsum()
                z = (
                    lp.ewm(span=16, adjust=False).mean()
                    - lp.ewm(span=64, adjust=False).mean()
                ) / ex.rolling(63).std()
                fwd = PL.labels(ex)["fwd"]
                vals.append(
                    pooled_within(z.loc["2012":"2021"], fwd.loc["2012":"2021"], PL.H)[
                        "ic_mean"
                    ]
                )
            ics[kappa] = float(np.mean(vals))
        ks, vs = np.array(list(ics)), np.maximum.accumulate(
            np.array(list(ics.values()))
        )
        cal = {
            "rho_real": facts["rho"],
            "z_scale": z_scale,
            "ic_by_kappa": {str(k): v for k, v in ics.items()},
            "ic_null": ics[0.0],
            "kappa": {
                str(s): (0.0 if s == 0 else float(np.interp(ics[0.0] + s, vs, ks)))
                for s in STRENGTHS
            },
        }
        cal_path.write_text(json.dumps(cal, indent=2) + "\n")
        print(json.dumps(cal, indent=2))
        return
    cal = json.loads(cal_path.read_text())
    hd = hold_map(list(facts["mu"].index))
    print(f"hold applies to {len(hd)} of {len(facts['mu'])} ETFs (counts only)")
    jobs = []
    seeds = range(2) if a.mode == "smoke" else range(a.seeds)
    strengths = [0.01] if a.mode == "smoke" else STRENGTHS
    for s in strengths:
        for seed in seeds:
            jobs.append(
                (
                    facts,
                    s,
                    cal["kappa"][str(s)],
                    10_000 * int(s * 1000) + seed,
                    cal["z_scale"],
                    hd,
                )
            )
    out_csv = OUT / ("power_smoke.csv" if a.mode == "smoke" else "power_runs.csv")
    rows = []
    with ProcessPoolExecutor(a.workers) as pool:
        for res in pool.map(world, jobs):
            rows.append(res)
            pd.DataFrame(rows).to_csv(out_csv, index=False)
            print(
                {
                    k: (round(v, 3) if isinstance(v, float) else v)
                    for k, v in res.items()
                },
                flush=True,
            )


if __name__ == "__main__":
    main()
