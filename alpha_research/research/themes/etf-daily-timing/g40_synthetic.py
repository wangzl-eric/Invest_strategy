# 2026-12-03: created by researcher ml-signal-demo, plan G40 (RF-TEAM): synthetic runs for the theme's
# close memo. Synthetic paths only: no real return is paired with any signal, nothing after 2025-09-30.
"""G40 synthetic runs on the IDEA-071 harness (knowledge/studies/2026-12-03_eda_etf_daily_timing/).

    python alpha_research/research/themes/etf-daily-timing/g40_synthetic.py bias --seeds 20
    python alpha_research/research/themes/etf-daily-timing/g40_synthetic.py reopen --seeds 20
    python alpha_research/research/themes/etf-daily-timing/g40_synthetic.py costs --seeds 5

bias   - review theme_stop-7 F1: why is the null off-centre? The oracle (long when the planted
         trend z > 0) at strength 0 and 0.01, its spanning alpha against B1 built three ways:
         in-sample average weight (the pipeline's B1), past-only expanding average weight, and the
         weight averaged over 2008-2011 (before the test window).
reopen - the re-open bar: the exact pipeline (power.world) at planted IC 0.04, 0.06 and 0.09 beyond
         drift, read against null-centred bars (95th percentile of the 20 strength-0 worlds of
         power_runs.csv for P7-1 t and for spanning alpha t).
costs  - the owner's cost line (2026-12-03, via the lead): the ML book's daily orders in the same synthetic
         worlds as power_runs.csv at IC 0.01, priced per order with alpha_research/backtests/costs/ibkr.py
         (ibkr_tiered, the factory default, and ibkr_fixed) at the design capital and first-live capital, against the flat 5 bp of
         pipeline.py. Price levels only: each ETF's close at 2025-09-30, held fixed; no return is read.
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
REPO = HERE.parents[3]
EDA = REPO / "knowledge" / "studies" / "2026-12-03_eda_etf_daily_timing"
sys.path.insert(0, str(EDA))
import pipeline as PL  # noqa: E402
import power as PW  # noqa: E402

OUT = HERE / "g40_output"
REOPEN = [0.04, 0.06, 0.09]


def kappa_for(cal: dict, strength: float) -> float:
    """Interpolate the pilot grid (power.py) for an IC above the kappa = 0 world."""
    ks = np.array([float(k) for k in cal["ic_by_kappa"]])
    vs = np.maximum.accumulate(np.array(list(cal["ic_by_kappa"].values())))
    target = cal["ic_null"] + strength
    if target > vs.max():
        raise ValueError(f"strength {strength} is beyond the pilot grid")
    return float(np.interp(target, vs, ks))


def _alpha(gross_or_net: pd.Series, base: pd.Series) -> dict:
    return PL.spanning_alpha(gross_or_net, base)


def bias_world(args):
    facts, strength, kappa, seed, z_scale, _hd = args
    ex, _, _ = PW.simulate(facts, kappa, seed, z_scale)
    ex = ex.loc[:"2021-12-31"]
    lp = np.log1p(ex).cumsum().where(ex.notna())
    sig = ex.rolling(63, min_periods=45).std()
    z = (
        lp.ewm(span=16, adjust=False).mean() - lp.ewm(span=64, adjust=False).mean()
    ) / sig
    w_all = (z > 0).astype(float).where(z.notna())
    test = ex.loc["2012-01-01":].index
    w = w_all.loc[test]
    # no hold here, so the three B1 differ only in how the average weight is formed
    bk = PL.book(
        w, ex, None, cost_bp=0.0
    )  # gross; bk["b1"] uses the in-sample average weight
    r = ex.reindex_like(w).shift(-1)
    live = w.notna() & r.notna()
    n = live.sum(axis=1).replace(0, np.nan)
    # past-only expanding average of the (pre-hold) weight, per ETF, known at t
    w_exp = w_all.expanding(min_periods=63).mean().shift(1).loc[test]
    b1_exp = (r * w_exp).where(live).sum(axis=1) / n
    # weight averaged over 2008-2011, before the test window
    w_pre = w_all.loc["2008-01-01":"2011-12-31"].mean()
    b1_pre = r.mul(w_pre, axis=1).where(live).sum(axis=1) / n
    res = {"strength": strength, "seed": seed}
    for tag, base in (
        ("insample", bk["b1"]),
        ("expanding", b1_exp.dropna()),
        ("pre2012", b1_pre.dropna()),
    ):
        sa = _alpha(bk["gross"], base)
        res[f"{tag}_alpha_ann"], res[f"{tag}_alpha_t"] = sa["alpha_ann"], sa["t"]
    return res


def cost_world(args):
    facts, strength, kappa, seed, z_scale, hd, px, nav = args
    from alpha_research.backtests.costs.ibkr import ibkr_cost
    from alpha_research.backtests.hold import apply_min_hold

    ex, vix, vix3m = PW.simulate(facts, kappa, seed, z_scale)
    wf = PL.walk_forward(ex, vix, vix3m, facts["classes"])
    weight = wf["weight"]
    w = weight.fillna(0.0)
    trade_dates = list(w.index[1:]) + [w.index[-1] + pd.offsets.BDay(1)]
    w = apply_min_hold(w, hd, trade_dates)
    r = ex.reindex_like(w).shift(-1)
    live = weight.notna() & r.notna()
    n = live.sum(axis=1).replace(0, np.nan)
    # equal sleeves: each live ETF gets nav / n_t, so its book weight is w / n_t
    bw = w.where(live, 0.0).div(n, axis=0).fillna(0.0)
    dw = bw.diff().fillna(bw).loc[live.any(axis=1)]
    prices = pd.DataFrame(
        [px.reindex(dw.columns).to_numpy()] * len(dw),
        index=dw.index,
        columns=dw.columns,
    )
    days = len(dw)
    gross = (w * r).where(live).sum(axis=1) / n
    avg_w = w.where(live).mean()
    b1 = (r.mul(avg_w, axis=1)).where(live).sum(axis=1) / n
    res = {"strength": strength, "seed": seed}
    flat = dw.abs().sum(axis=1) * PL.COST_BP / 1e4
    res["flat5_ann"] = float(flat.sum() / days * 252)
    turn_ann = float(dw.abs().sum(axis=1).sum() / days * 252)
    res["turnover_ann"] = turn_ann
    res["orders_per_day"] = float((dw.abs() > 0).sum(axis=1).mean())
    for nv in nav:
        tag = f"{int(nv / 1000)}k"
        notional = dw.abs() * nv
        res[f"order_usd_median_{tag}"] = float(notional[notional > 0].stack().median())
        for cid in ("ibkr_tiered", "ibkr_fixed"):
            c = ibkr_cost(cid, nv)(dw, prices)
            ann = float(c.sum() / days * 252)
            res[f"{cid}_{tag}_ann"] = ann
            res[f"{cid}_{tag}_bp_per_unit"] = (
                ann / turn_ann * 1e4
            )  # effective bp per unit of weight traded
            sa = PL.spanning_alpha(
                (gross - c.reindex(gross.index).fillna(0.0)).dropna(), b1.dropna()
            )
            res[f"{cid}_{tag}_alpha_t"], res[f"{cid}_{tag}_alpha_ann"] = (
                sa["t"],
                sa["alpha_ann"],
            )
    sa = PL.spanning_alpha(
        (gross - flat.reindex(gross.index).fillna(0.0)).dropna(), b1.dropna()
    )
    res["flat5_alpha_t"], res["flat5_alpha_ann"] = sa["t"], sa["alpha_ann"]
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["bias", "reopen", "costs"])
    ap.add_argument("--seeds", type=int, default=20)
    ap.add_argument("--workers", type=int, default=6)
    a = ap.parse_args()
    OUT.mkdir(exist_ok=True)
    cal = json.loads((EDA / "data" / "power_calibration.json").read_text())
    facts = PW.real_facts()
    hd = PW.hold_map(list(facts["mu"].index))
    if a.mode == "bias":
        jobs = [
            (
                facts,
                s,
                cal["kappa"][str(s)],
                10_000 * int(s * 1000) + sd,
                cal["z_scale"],
                hd,
            )
            for s in (0.0, 0.01)
            for sd in range(a.seeds)
        ]
        with ProcessPoolExecutor(a.workers) as pool:
            df = pd.DataFrame(list(pool.map(bias_world, jobs)))
        df.to_csv(OUT / "bias_oracle.csv", index=False)
        print(df.groupby("strength").mean().drop(columns="seed").round(4).to_string())
        return
    if a.mode == "costs":
        from knowledge.shared.eda.data import load_etf_panel

        px = load_etf_panel(
            list(facts["mu"].index), start="2025-09-01", clock="2025-09-30"
        )["close"]
        px = px.ffill().iloc[-1]
        nav = (
            100_000.0,
            50_000.0,
        )  # factory_config capital.design and capital.first_live
        jobs = [
            (
                facts,
                0.01,
                cal["kappa"]["0.01"],
                10_000 * 10 + sd,
                cal["z_scale"],
                hd,
                px,
                nav,
            )
            for sd in range(a.seeds)
        ]
        with ProcessPoolExecutor(a.workers) as pool:
            df = pd.DataFrame(list(pool.map(cost_world, jobs)))
        df.to_csv(OUT / "costs_ibkr.csv", index=False)
        print(df.mean().round(5).to_string())
        return
    jobs = [
        (
            facts,
            s,
            kappa_for(cal, s),
            10_000 * int(round(s * 1000)) + sd,
            cal["z_scale"],
            hd,
        )
        for s in REOPEN
        for sd in range(a.seeds)
    ]
    out_csv = OUT / "reopen_runs.csv"
    rows = []
    with ProcessPoolExecutor(a.workers) as pool:
        for res in pool.map(PW.world, jobs):
            rows.append(res)
            pd.DataFrame(rows).to_csv(out_csv, index=False)
            print(
                {
                    k: (round(v, 3) if isinstance(v, float) else v)
                    for k, v in res.items()
                },
                flush=True,
            )
    s0 = pd.read_csv(EDA / "data" / "power_runs.csv")
    base = s0[s0.strength == 0.0]
    bar = {
        "p7_1_t": float(base.p7_1_t.quantile(0.95)),
        "alpha_t": float(base.alpha_t.quantile(0.95)),
    }
    allr = pd.concat([s0, pd.DataFrame(rows)], ignore_index=True)
    summary = {}
    for s, g in allr.groupby("strength"):
        summary[str(s)] = {
            "n": int(len(g)),
            "p7_1_share_null_centred": float((g.p7_1_t > bar["p7_1_t"]).mean()),
            "alpha_share_null_centred": float((g.alpha_t > bar["alpha_t"]).mean()),
            "pass_null_centred": float(
                ((g.p7_1_t > bar["p7_1_t"]) & (g.alpha_t > bar["alpha_t"])).mean()
            ),
            "pass_recorded_rule": float(
                ((g.p7_1_t > 1.9942) & (g.alpha_t >= 1.645)).mean()
            ),
            "p7_1_t_mean": float(g.p7_1_t.mean()),
            "alpha_t_mean": float(g.alpha_t.mean()),
            "alpha_ann_mean": float(g.alpha_ann.mean()),
            "turnover_ann_mean": float(g.turnover_ann.mean()),
        }
    out = {
        "null_centred_bars": bar,
        "kappa": {str(s): kappa_for(cal, s) for s in REOPEN},
        "by_strength": summary,
    }
    (OUT / "reopen_summary.json").write_text(json.dumps(out, indent=2) + "\n")
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
