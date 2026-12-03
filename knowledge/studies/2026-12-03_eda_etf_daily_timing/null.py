"""IDEA-071 critical values c1, c2, c3 for the P7 looks (eda_plan.md §4 reading rule), before any real look.

Null panels: returns with no timing (power.simulate at kappa 0: real mu, real vol, GARCH, the real median
pairwise correlation, each ETF's real start date), 2012-2021, horizon 10. Null scores: for look k an AR(1)
score per ETF, drawn independently of the returns, with the median lag-1 autocorrelation and the median
cross-ETF correlation of look k's score in the strength-0 worlds of power.py (data/power_runs.csv). The
statistic is the same pooled_within Driscoll-Kraay t the real look uses.

    python knowledge/studies/2026-12-03_eda_etf_daily_timing/null.py --seeds 1000 --workers 6
"""

from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import pipeline as PL  # noqa: E402
import power as PW  # noqa: E402

OUT = HERE / "data"
LOOKS = {1: "score", 2: "size", 3: "weight"}
SEED0 = 500_000  # null seeds 500000..; power.py worlds use 0..20019


def ar1_panel(rng, index, cols, phi: float, xc: float) -> pd.DataFrame:
    T, N = len(index), len(cols)
    u = np.sqrt(xc) * rng.standard_normal((T, 1)) + np.sqrt(
        1 - xc
    ) * rng.standard_normal((T, N))
    s = np.empty((T, N))
    s[0] = u[0]
    k = np.sqrt(1 - phi**2)
    for t in range(1, T):
        s[t] = phi * s[t - 1] + k * u[t]
    return pd.DataFrame(s, index=index, columns=cols)


def one(args):
    facts, z_scale, params, seed = args
    from knowledge.shared.eda.predictive import pooled_within

    rng = np.random.default_rng(seed)
    ex, _, _ = PW.simulate(facts, 0.0, seed, z_scale)
    fwd = PL.labels(ex)["fwd"].loc["2012-01-01":"2021-12-31"]
    # score exists where the real pipeline would have one: the ETF is live and has 252 sessions of history
    live = ex.notna().cumsum().ge(253).loc[fwd.index]
    res = {"seed": seed}
    for k, (phi, xc) in params.items():
        sc = ar1_panel(rng, fwd.index, fwd.columns, phi, xc).where(live)
        res[f"t{k}"] = pooled_within(sc, fwd, PL.H)["t"]
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=int, default=1000)
    ap.add_argument("--workers", type=int, default=6)
    a = ap.parse_args()
    runs = pd.read_csv(OUT / "power_runs.csv")
    s0 = runs[runs["strength"] == 0.0]
    if len(s0) < 20:
        raise SystemExit(
            f"only {len(s0)} strength-0 worlds in power_runs.csv; the plan needs all 20 first"
        )
    params = {
        k: (
            float(s0[f"p7_{k}_ac1_median"].median()),
            float(s0[f"p7_{k}_xcorr_median"].median()),
        )
        for k in LOOKS
    }
    cal = json.loads((OUT / "power_calibration.json").read_text())
    facts = PW.real_facts()
    jobs = [(facts, cal["z_scale"], params, SEED0 + i) for i in range(a.seeds)]
    rows = []
    with ProcessPoolExecutor(a.workers) as pool:
        for i, r in enumerate(pool.map(one, jobs, chunksize=4)):
            rows.append(r)
            if (i + 1) % 100 == 0:
                print(f"{i + 1} null panels", flush=True)
    df = pd.DataFrame(rows)
    df.to_csv(OUT / "null_t.csv", index=False)
    out = {
        "seeds": f"{SEED0}..{SEED0 + a.seeds - 1}",
        "n": a.seeds,
        "strength0_worlds": int(len(s0)),
        "score_params": {
            f"p7_{k}": {"ac1": params[k][0], "xcorr": params[k][1]} for k in LOOKS
        },
    }
    for k in LOOKS:
        t = df[f"t{k}"].dropna()
        q95, q05 = float(t.quantile(0.95)), float(t.quantile(0.05))
        out[f"c{k}"] = {
            "q95": q95,
            "q05": q05,
            "used_upper": max(q95, 1.645),
            "used_lower": min(q05, -1.645) if k == 2 else None,
            "naive_reject_1645": float((t > 1.645).mean()),
            "sd": float(t.std()),
            "n_ok": int(len(t)),
        }
    (OUT / "null_critical_values.json").write_text(json.dumps(out, indent=2) + "\n")
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
