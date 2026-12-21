# 2026-12-21: G204 check of PR 366 (researcher session rf-team-g160-bond-state). My own arithmetic, not the page's functions.
"""Section 3: each book times one constant, to 10% volatility or to a 10% maximum drawdown, over cash, compounded.

Rows before 1993 and after 2021 are dropped as text before parsing. Run from the repo root of PR 366's head:
    python docs/plans/2026-12-21_g204_check/rescale.py knowledge/studies out.json
"""
import gzip
import io
import json
import sys

import numpy as np
import pandas as pd

ST = sys.argv[1]


def load(p):
    raw = (
        gzip.decompress(open(f"{ST}/{p}", "rb").read())
        .decode()
        .splitlines(keepends=True)
    )
    keep = [r for r in raw[1:] if "1993-01-01" <= r[:10] <= "2021-12-31"]
    return pd.read_csv(
        io.StringIO(raw[0] + "".join(keep)), index_col=0, parse_dates=True
    )


us = load("2026-12-19_eda_inflation-state-insurance/results/us_daily.csv.gz")
be = load("2026-12-13_train_bench/results/daily.csv.gz")
r0 = load("2026-12-16_eda_modular-book/results/r0_daily.csv.gz")
la = load("2026-12-16_ladder-r1-r2-r4/results/ladder_daily.csv.gz")
B = {
    "M-103": us["plain"],
    "M-001": be["60/40"] - be["cash"],
    "M-010": r0["recorded"],
    "M-030": r0["candidate|A4"],
    "M-070": la["R1"],
}
B = {k: v.dropna() for k, v in B.items()}


def dd(r):
    g = (1 + r).cumprod()
    return float(1 - (g / np.maximum(g.cummax(), 1.0)).min())


def k10(r):  # bisection, my own
    lo, hi = 1e-4, 50.0
    for _ in range(200):
        m = (lo + hi) / 2
        lo, hi = (m, hi) if dd(m * r) < 0.10 else (lo, m)
    return lo


def row(r, td=252):
    v = r.std() * np.sqrt(td)
    a = r * 0.10 / v
    k = k10(r)
    b = r * k
    return dict(
        n=len(r),
        start=str(r.index[0].date()),
        end=str(r.index[-1].date()),
        sharpe=round(r.mean() / r.std() * np.sqrt(td), 3),
        vol10_excess=round(100 * a.mean() * td, 2),
        vol10_dd=round(100 * dd(a), 2),
        dd10_excess=round(100 * b.mean() * td, 2),
        dd10_vol=round(100 * b.std() * np.sqrt(td), 2),
        dd10_dd=round(100 * dd(b), 3),
        geo10vol=round(100 * ((1 + a).prod() ** (td / len(a)) - 1), 2),
        geo10dd=round(100 * ((1 + b).prod() ** (td / len(b)) - 1), 2),
    )


out = {"daily": {k: row(v) for k, v in B.items()}, "same_days": {}}
for k in ("M-010", "M-030", "M-070"):
    j = pd.concat([B[k], B["M-001"]], axis=1, keys=[k, "M-001"], sort=True).dropna()
    out["same_days"][k] = {k: row(j[k]), "M-001": row(j["M-001"])}
m = pd.read_csv(
    f"{ST}/2026-12-19_eda_commodity-trend-carry/results/signoff_reread_monthly.csv",
    index_col=0,
    parse_dates=True,
)
assert str(m.index.max().date()) <= "2010-05-31"
m = m[["label_6040", "book_LO", "book_TC"]].dropna()
pm = (1 + us["plain"]).groupby(us["plain"].index.to_period("M")).prod() - 1
pm.index = pm.index.to_timestamp("M")
m["M-103"] = pm.reindex(m.index)
out["monthly"] = {
    "months": len(m),
    "from": str(m.index[0].date()),
    **{
        n: row(m[c], 12)
        for n, c in (("M-129", "label_6040"), ("M-103", "M-103"), ("M-130", "book_LO"))
    },
}
json.dump(out, open(sys.argv[2], "w"), indent=1)
for s in ("daily", "monthly"):
    for k, v in out[s].items():
        if isinstance(v, dict):
            print(
                s,
                k,
                {
                    x: v[x]
                    for x in (
                        "start",
                        "end",
                        "n",
                        "sharpe",
                        "vol10_excess",
                        "vol10_dd",
                        "dd10_excess",
                        "dd10_vol",
                        "geo10vol",
                        "geo10dd",
                    )
                },
            )
for k, v in out["same_days"].items():
    print(
        "same",
        k,
        [
            (
                n,
                x["start"],
                x["sharpe"],
                x["vol10_excess"],
                x["dd10_excess"],
                x["vol10_dd"],
                x["dd10_vol"],
            )
            for n, x in v.items()
        ],
    )
