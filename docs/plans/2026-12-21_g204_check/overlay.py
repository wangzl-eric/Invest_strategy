# 2026-12-21: G204 check of PR 366 (researcher session rf-team-g160-bond-state). My own arithmetic, not the page's functions.
"""Sections 5 to 7: each overlay against the same book held at its volatility, and the vendor gap.

Daily rows 1993-2021 only, dropped as text before parsing; IDEA-105 from G197's saved month-ends to 2010-05.
    python docs/plans/2026-12-21_g204_check/overlay.py knowledge/studies
"""
import gzip
import io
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
    return pd.read_csv(
        io.StringIO(
            raw[0]
            + "".join(r for r in raw[1:] if "1993-01-01" <= r[:10] <= "2021-12-31")
        ),
        index_col=0,
        parse_dates=True,
    )


def dd(r):
    g = (1 + r).cumprod()
    return float(1 - (g / np.maximum(g.cummax(), 1.0)).min())


def k10(r):
    lo, hi = 1e-4, 60.0
    for _ in range(200):
        m = (lo + hi) / 2
        lo, hi = (m, hi) if dd(m * r) < 0.10 else (lo, m)
    return lo


def mon(r, monthly):
    return r if monthly else (1 + r).groupby(r.index.to_period("M")).prod() - 1


def nw(x, L=5):
    x = x - x.mean()
    n = len(x)
    v = x @ x + sum(2 * (1 - j / (L + 1)) * (x[j:] @ x[:-j]) for j in range(1, L + 1))
    return np.sqrt(v) / n


def ifl(
    x,
):  # influence terms of the monthly Sharpe and of (mean of worst 10%)/sd, written from scratch
    m, s = x.mean(), x.std()
    n = len(x)
    q = max(int(round(0.1 * n)), 1)
    c = np.sort(x)[q - 1]
    low = x <= c
    es = x[low].mean()
    p = low.mean()
    ds = ((x - m) ** 2 - s * s) / (2 * s)
    sr = (x - m) / s - m / s**2 * ds
    e = np.where(low, x - c, 0) / p + c - es
    tl = (e - es / s * ds) / s
    return m / s, sr, es / s, tl


def row(o, b, td):
    j = pd.concat([o, b], axis=1, keys=["o", "b"]).dropna()
    k = j.o.std() / j.b.std()
    bb = k * j.b
    mo, mb = mon(j.o, td == 12).to_numpy(), mon(bb, td == 12).to_numpy()
    so, a, to, c = ifl(mo)
    sb, b_, tb, d = ifl(mb)
    n = max(int(round(0.1 * len(mo))), 1)
    sh = [x.mean() / x.std() * np.sqrt(td) for x in (j.o, bb)]
    D = [dd(j.o), dd(bb)]
    tail = [np.sort(mo)[:n].mean(), np.sort(mb)[:n].mean()]
    return dict(
        win=f"{j.index[0].date()}..{j.index[-1].date()}",
        n=len(j),
        k=round(k, 4),
        volO=round(100 * j.o.std() * np.sqrt(td), 3),
        volB=round(100 * j.b.std() * np.sqrt(td), 3),
        sh=[round(x, 4) for x in sh],
        t_sh=round((so - sb) / nw(a - b_), 3),
        dd=[round(100 * x, 3) for x in D],
        cut=round(1 - D[0] / D[1], 4),
        tail=[round(100 * x, 3) for x in tail],
        t_tail=round((to - tb) / nw(c - d), 3),
        r10=[round(100 * y.mean() * td * k10(y), 2) for y in (j.o, bb)],
    )


us = load("2026-12-19_eda_inflation-state-insurance/results/us_daily.csv.gz")
v0 = load("2026-12-19_sandbox_credit-v0-book/results/book_daily.csv.gz").loc["2010":]
m = pd.read_csv(
    f"{ST}/2026-12-19_eda_commodity-trend-carry/results/signoff_reread_monthly.csv",
    index_col=0,
    parse_dates=True,
)[["book_TC", "book_LO"]].dropna()
assert m.index.max() <= pd.Timestamp("2010-05-31")
jobs = {
    "104": (us["h1_12_A"], us["plain"], 252),
    "V0": (v0["B-V0"], v0["A"], 252),
    "HC": (v0["B-HC"], v0["A"], 252),
    "105": (m.book_TC, m.book_LO, 12),
}
for name, (o, b, td) in jobs.items():
    j = pd.concat([o, b], axis=1, keys=["o", "b"]).dropna()
    mid = j.index[len(j) // 2]
    print(name, "whole", row(j.o, j.b, td))
    if td == 12:
        h = len(j) // 2
        print(
            name,
            "halves",
            row(j.o.iloc[:h], j.b.iloc[:h], td)["cut"],
            row(j.o.iloc[h:], j.b.iloc[h:], td)["cut"],
        )
    else:
        print(
            name,
            "halves",
            row(j.o[:mid], j.b[:mid], td)["cut"],
            row(j.o[mid:][1:], j.b[mid:][1:], td)["cut"],
        )
# vendor gap at the same 10% volatility
be = load("2026-12-13_train_bench/results/daily.csv.gz")
p = pd.concat(
    [us["plain"], be["60/40"] - be["cash"]], axis=1, keys=["M-103", "M-001"]
).dropna()
for a, b in (("2005-09-01", "2011-05-31"), ("2005-09-01", "2021-12-31")):
    x = p.loc[a:b]
    d = {c: dd(x[c] * 0.10 / (x[c].std() * np.sqrt(252))) for c in x}
    print(
        "vendors",
        a,
        b,
        {c: round(100 * v, 2) for c, v in d.items()},
        "rel diff at 10% vol",
        round(100 * (1 - min(d.values()) / max(d.values())), 1),
    )
print(
    "years for t 1.2816 from 12y:",
    {tt: round(12 * (1.2816 / tt) ** 2, 1) for tt in (0.65, 0.68, 0.684, 0.7)},
)
