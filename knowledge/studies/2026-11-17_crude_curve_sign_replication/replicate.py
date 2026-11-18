"""IDEA-060 replication: crude curve sign vs next-month rolled return (EIA, 1985-2024).

Run from the repo root:  python knowledge/studies/2026-11-17_crude_curve_sign_replication/replicate.py
Design and written prior are fixed in README.md; this script only executes them.
"""
import json
import sys

import numpy as np
import pandas as pd
import statsmodels.api as sm

LAKE = "data_lake/clean/eia/futures_chain/nymex_energy_nearby/1d/product=CL/part-000.parquet"
d = pd.read_parquet(LAKE)
px = d.pivot_table(index="date", columns="contract", values="settle").sort_index()
sessions = (
    px.index
)  # full EIA session calendar (any contract settled) for the expiry rule
px = px[px.index >= "1985-01-02"].dropna(subset=[1, 2, 3, 4])
px = px[
    (px > 0).all(axis=1)
]  # 2020-04-20 contract 1 settled negative; logs need positive prices
kept = px.index


def expiry(year, month):
    """NYMEX CL last trade: 3 sessions before the 25th (or the last session before it)."""
    d25 = pd.Timestamp(year, month, 25)
    prior = sessions[sessions <= d25]
    if len(prior) == 0:
        return None
    k = (
        len(prior) - 1 if prior[-1] == d25 else len(prior)
    )  # if 25th not a session, count from last before it
    # k = index of the 25th itself (if a session) else one past the last session before it
    i = k - 3
    return sessions[i] if i >= 0 else None


exp = set()
for y in range(1985, 2025):
    for m in range(1, 13):
        e = expiry(y, m)
        if e is not None:
            exp.add(e)
roll_day = pd.Series(False, index=kept)
for e in exp:
    after = kept[kept > e]
    if len(after):
        roll_day.loc[after[0]] = True  # first retained session after contract 1 expires

c1, c2 = px[1], px[2]
r = c2 / c2.shift(1) - 1
r[roll_day] = (c1 / c2.shift(1) - 1)[roll_day]
r = r.iloc[1:]

# calibration check on roll days: after a roll, today's C1 should sit near yesterday's C2
# on roll days with a wide curve (|C2/C3 - 1| > 2%), the chained return without the roll fix,
# C2(t)/C2(t-1), carries the spread; with it, C1(t)/C2(t-1), it should not
wide = roll_day & ((c2 / px[3] - 1).abs().shift(1) > 0.02)
chk = (
    (np.log(c1 / c2.shift(1))[wide]).abs().median(),
    (np.log(c2 / c2.shift(1))[wide]).abs().median(),
    int(wide.sum()),
)

monthly = (1 + r).groupby(r.index.to_period("M")).prod() - 1
me = px.groupby(px.index.to_period("M")).tail(1)
me.index = me.index.to_period("M")
spot = (
    np.log(me[1]).diff().shift(-1)
)  # next-month change in log C1 (diagnostic; ignores the roll)
st = pd.DataFrame(
    {
        "front": np.log(me[1]) - np.log(me[2]),
        "slope4": np.log(me[1]) - np.log(me[4]),
        "ret_next": monthly.shift(-1).reindex(me.index),
        "spot_next": spot,
    }
).dropna()
st = st[
    st.index <= pd.Period("2024-02", "M")
]  # last state whose next month (2024-03) is complete


def nw(y, x, lags=3):
    X = sm.add_constant(x)
    f = sm.OLS(y, X).fit(cov_type="HAC", cov_kwds={"maxlags": lags})
    return float(f.params.iloc[1]), float(f.tvalues.iloc[1])


out = {
    "n_months": len(st),
    "start": str(st.index[0]),
    "end": str(st.index[-1]),
    "roll_check_wide_curve_median_abs_log": {
        "with_roll_fix": float(chk[0]),
        "without": float(chk[1]),
        "n_days": chk[2],
    },
}
for s in ["front", "slope4"]:
    b = (st[s] > 0).astype(float)
    row = {
        "share_backwardated": float(b.mean()),
        "sign_changes": int((b.diff().abs() == 1).sum()),
    }
    for y in ["ret_next", "spot_next"]:
        diff, t = nw(st[y], b)
        beta, tb = nw(st[y], st[s])
        row[y] = {
            "mean_backw": float(st[y][b == 1].mean()),
            "mean_contango": float(st[y][b == 0].mean()),
            "diff": diff,
            "t_diff": t,
            "beta_slope": beta,
            "t_slope": tb,
        }
    for lo, hi in [("1985-01", "2009-12"), ("2010-01", "2024-02")]:
        sub = st[(st.index >= pd.Period(lo, "M")) & (st.index <= pd.Period(hi, "M"))]
        bs = (sub[s] > 0).astype(float)
        dd, tt = nw(sub["ret_next"], bs)
        row[f"ret_next_{lo[:4]}_{hi[:4]}"] = {"n": len(sub), "diff": dd, "t_diff": tt}
    g = st["ret_next"] * b
    a = st["ret_next"]
    sh = lambda x: float(x.mean() / x.std() * np.sqrt(12))  # noqa: E731
    row["gate_descriptive"] = {
        "sharpe_always": sh(a),
        "sharpe_gated": sh(g),
        "ann_ret_always": float(a.mean() * 12),
        "ann_ret_gated": float(g.mean() * 12),
        "ann_vol_always": float(a.std() * np.sqrt(12)),
        "ann_vol_gated": float(g.std() * np.sqrt(12)),
    }
    out[s] = row
json.dump(out, sys.stdout, indent=1)
