# 2026-12-20: RF-TEAM G188 (researcher session spare-4): own recomputation for the check of PR 366. Post hoc, saved series to 2021, no trial.
# Run from the repo root: PYTHONPATH=. python docs/plans/2026-12-20_g188_independent_check.py <folder with the PR json as pr_*.json>
import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

T = Path(sys.argv[1])
D = Path("docs/plans")


def walk(a, b, p=""):
    if isinstance(a, dict) and isinstance(b, dict):
        for k in a.keys() | b.keys():
            yield from walk(a.get(k), b.get(k), p + "/" + str(k))
    elif isinstance(a, list) and isinstance(b, list) and len(a) == len(b):
        for i, (x, y) in enumerate(zip(a, b)):
            yield from walk(x, y, p + f"/{i}")
    else:
        yield p, a, b


for f in ("risk_target_conflict", "risk_target_and_overlay_lines"):
    q = D / f"2026-12-20_{f}.json"
    if not q.exists():
        print(f, "no output")
        continue
    c = list(
        walk(json.loads((T / f"pr_{f}.json").read_text()), json.loads(q.read_text()))
    )
    d = [
        x
        for x in c
        if not (
            x[1] == x[2]
            or (
                isinstance(x[1], float)
                and isinstance(x[2], (int, float))
                and abs(x[1] - x[2]) < 1e-9
            )
        )
    ]
    print(f, "cells", len(c), "different", len(d), d[:5])
# own code, two books: own readers, own episode count, own brake
S = Path("knowledge/studies")


def rd(p, c):
    x = pd.read_csv(S / p, index_col=0, parse_dates=True)[c]
    return x["1993":"2021"].dropna()


def stats(r):
    w = hi = 1.0
    br = False
    n = 0
    worst = 0
    hd = r.index[0]
    longest = 0
    me = {}
    for d, x in r.items():
        w *= 1 + x
        if w >= hi:
            if br:
                longest = max(longest, (d - hd).days / 365.25)
            hi = w
            hd = d
            br = False
        u = w / hi - 1
        worst = min(worst, u)
        if u <= -0.1 and not br:
            br = True
            n += 1
        me[(d.year, d.month)] = u
    if br:
        longest = max(longest, (r.index[-1] - hd).days / 365.25)
    return dict(
        vol=round(100 * r.std() * 252**0.5, 2),
        dd=round(-100 * worst, 2),
        n=n,
        longest=round(longest, 2),
        months=round(100 * np.mean([v < -0.1 for v in me.values()]), 1),
        ex=round(25200 * r.mean(), 2),
        sr=round(r.mean() / r.std() * 252**0.5, 3),
    )


def brake(r):
    w = hi = 1.0
    m = 1.0
    cost = 0
    st = "full"
    wait = 0
    pr = None
    out = []
    H = F = 0
    for x in r:
        y = m * x - cost
        w *= 1 + y
        out.append(y)
        hi = max(hi, w)
        u = w / hi - 1
        new = m
        if st == "flat":
            wait += 1
            if wait >= 21:
                new = 0.5
                st = "half"
                hi = w
                pr = 0
        elif u <= -0.2:
            new = 0
            st = "flat"
            wait = 0
            F += 1
        elif st == "full" and u <= -0.1:
            new = 0.5
            st = "half"
            H += 1
        elif st == "half" and pr is not None:
            if u <= -0.1:
                pr = None
            else:
                pr += 1
                if pr >= 21:
                    new = 1
                    st = "full"
                    pr = None
        elif st == "half" and u > -0.05:
            new = 1
            st = "full"
        cost = 0.0006 * 1.5 * abs(new - m)
        m = new
    return pd.Series(out, r.index), H, F


for name, p, c in (
    (
        "M-103",
        "2026-12-19_eda_inflation-state-insurance/results/us_daily.csv.gz",
        "plain",
    ),
    ("M-010", "2026-12-16_eda_modular-book/results/r0_daily.csv.gz", "recorded"),
):
    r = rd(p, c)
    k = 0.1 / (r.std() * 252**0.5)
    a = r * k
    print(name, "hindsight", round(k, 2), stats(a))
    size = 0.1 / (r.rolling(252).std() * 252**0.5)
    s = size.groupby([r.index.year, r.index.month]).transform("last")
    first = pd.Series(r.index.to_period("M"), r.index)
    last = size.groupby(r.index.to_period("M")).last()
    lag = pd.Series([last.get(q - 1, np.nan) for q in r.index.to_period("M")], r.index)
    print("   past vol", stats((r * lag).dropna()))
    b, H, F = brake(a)
    print("   brake", H, F, stats(b))


def mdd(x):
    g = np.r_[1, np.cumprod(1 + x)]
    return -(g / np.maximum.accumulate(g) - 1).min()


for n, (p, o, b, a0) in {
    "104": (
        "2026-12-19_eda_inflation-state-insurance/results/us_daily.csv.gz",
        "h1_12_A",
        "plain",
        "1993",
    ),
    "100V0": (
        "2026-12-19_sandbox_credit-v0-book/results/book_daily.csv.gz",
        "B-V0",
        "A",
        "2010",
    ),
    "100HC": (
        "2026-12-19_sandbox_credit-v0-book/results/book_daily.csv.gz",
        "B-HC",
        "A",
        "2010",
    ),
    "105": (
        "2026-12-19_eda_commodity-trend-carry/results/daily.csv.gz",
        "BB_TC",
        "BB_LO",
        "1993",
    ),
}.items():
    j = pd.concat([rd(p, o), rd(p, b)], axis=1).dropna()[a0:]
    h = len(j) // 2
    for w, q in (("all", j), ("h1", j.iloc[: h + 1]), ("h2", j.iloc[h + 1 :])):
        O, B = q.iloc[:, 0], q.iloc[:, 1]
        k = O.std() / B.std()
        d = mdd(O.values), mdd(k * B.values)
        sr = [x.mean() / x.std() * 252**0.5 for x in (O, B)]
        tl = []
        for x in (O, k * B):
            m = (1 + x).groupby([x.index.year, x.index.month]).prod() - 1
            tl.append(m.nsmallest(round(0.1 * len(m))).mean())
        print(
            n,
            w,
            q.index[0].date(),
            q.index[-1].date(),
            "k %.3f sr %.3f %.3f dd %.2f %.2f shallower %.1f%% tail %.3f %.3f calmar ok %s"
            % (
                k,
                *sr,
                100 * d[0],
                100 * d[1],
                100 * (1 - d[0] / d[1]),
                100 * tl[0],
                100 * tl[1],
                sr[0] / d[0] >= sr[1] / d[1],
            ),
        )


# mean time to the first 10% loss, solved by finite differences: v^2/2 f'' - m f' = -1, f'(0) = 0, f(a) = 0
def first_passage(m, a, v=0.1, n=20001):
    from scipy.linalg import solve_banded

    h = a / (n - 1)
    A = np.zeros((3, n))
    rhs = -np.ones(n)
    A[1, 1:-1] = -v * v / h / h
    A[0, 2:] = v * v / 2 / h / h - m / 2 / h
    A[2, :-2] = v * v / 2 / h / h + m / 2 / h
    A[1, 0] = -v * v / h / h
    A[0, 1] = v * v / h / h
    A[1, -1] = 1
    rhs[-1] = 0
    return solve_banded((1, 1), A, rhs)[0]


for s in (0.3, 0.5, 0.7, 1.0):
    print(
        "sharpe",
        s,
        "compounded",
        round(first_passage(s * 0.1 - 0.005, -math.log(0.9)), 2),
        "simple sum",
        round(first_passage(s * 0.1, 0.1), 2),
    )
