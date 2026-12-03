"""IDEA-071 oracle diagnostic on synthetic worlds only (not a look, never reads a real return).

Same worlds and seeds as power.py. The direction is the planted signal itself (long when the planted
z > 0, else cash), at size 1, through the same book (hold, 5 bp) and spanning alpha vs B1. If even this
fails the alpha bar, the power result comes from drift and costs, not from the model's settings.

    python knowledge/studies/2026-12-03_eda_etf_daily_timing/oracle.py --seeds 20 --workers 6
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


def one(args):
    facts, strength, kappa, seed, z_scale, hd = args
    ex, _, _ = PW.simulate(facts, kappa, seed, z_scale)
    lp = np.log1p(ex).cumsum().where(ex.notna())
    sig = ex.rolling(63, min_periods=45).std()
    z = (
        lp.ewm(span=16, adjust=False).mean() - lp.ewm(span=64, adjust=False).mean()
    ) / sig
    test = ex.loc["2012-01-01":"2021-12-31"]
    w = (z > 0).astype(float).where(z.notna()).loc[test.index]
    res = {"strength": strength, "seed": seed}
    for cost in (0.0, PL.COST_BP):
        bk = PL.book(w, ex.loc[:"2021-12-31"], hd, cost_bp=cost)
        sa = PL.spanning_alpha(bk["net"], bk["b1"])
        tag = "gross" if cost == 0 else "net"
        res.update({f"{tag}_alpha_t": sa["t"], f"{tag}_alpha_ann": sa["alpha_ann"]})
    res["turnover_ann"] = float(bk["turnover"].mean() * 252)
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=int, default=20)
    ap.add_argument("--workers", type=int, default=6)
    a = ap.parse_args()
    cal = json.loads((OUT / "power_calibration.json").read_text())
    facts = PW.real_facts()
    hd = PW.hold_map(list(facts["mu"].index))
    jobs = [
        (
            facts,
            s,
            cal["kappa"][str(s)],
            10_000 * int(s * 1000) + sd,
            cal["z_scale"],
            hd,
        )
        for s in PW.STRENGTHS
        for sd in range(a.seeds)
    ]
    with ProcessPoolExecutor(a.workers) as pool:
        df = pd.DataFrame(list(pool.map(one, jobs)))
    df.to_csv(OUT / "oracle_runs.csv", index=False)
    g = df.groupby("strength")
    print(g.mean().drop(columns="seed").round(4).to_string())
    print(
        (
            g[["gross_alpha_t", "net_alpha_t"]].agg(lambda x: (x >= 1.645).mean())
        ).to_string()
    )


if __name__ == "__main__":
    main()
