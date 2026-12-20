# 2026-12-20: created by researcher session rf-team-g160-bond-state (lead goal G182, independent check of PR #357).
"""Formula versions of G178's resampled p-values, from its saved daily series. Nothing is resampled, shifted or made up.

Every figure (T, shape part, curvature, size of the match) is the plan's own definition. Its standard error comes from the
month-by-month contributions to the estimate (the delta method), added up with Newey-West weights, so it allows for
neighbouring months moving together and for the size of the match being an estimate. Months keep their calendar distance:
a month outside the window, or an up month in a down-month average, contributes zero at its own date.

The 60/40 is rebuilt with the study's own engine (pst.label_returns, 1993-01..2011-05): the saved column P6040 is the
60/40 scaled to 10% volatility, not the one the plan uses. It is run as well, to show how much the beta match moves.

Run in a checkout of PR #357 (the folder is its study folder):
PYTHONPATH=. python <this file> knowledge/studies/2026-12-19_eda_commodity-trend-carry <out.json>
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import norm

LAGS = (
    5,
    3,
    11,
)  # 5 decides (the 6-month block of the plan); 3 and 11 show how much the choice matters


def month(r: pd.Series) -> pd.Series:
    return (1 + r).groupby(r.index.to_period("M")).prod() - 1


def se(psi: np.ndarray, n: int, lag: int) -> float:
    v = psi @ psi + sum(2 * (1 - k / (lag + 1)) * (psi[k:] @ psi[:-k]) for k in range(1, lag + 1))  # fmt: skip
    return float(np.sqrt(v)) / n


def read(est: float, psi: np.ndarray, n: int, scale: float = 100.0) -> dict:
    s = {k: se(psi, n, k) for k in LAGS}
    z = norm.ppf(0.95)
    return {"value": round(scale * est, 3), "t": round(est / s[5], 2), "p": round(float(norm.sf(est / s[5])), 4),
            "ci90": [round(scale * (est + q * z * s[5]), 3) for q in (-1, 1)],
            "p_lag3_lag11": [round(float(norm.sf(est / s[k])), 4) for k in (3, 11)]}  # fmt: skip


def test(tc, g, c, m, w, kind: str, size: float | None = None) -> dict:
    """``w`` marks the months of the window. kind A = beta-matched short or long LO, B = bills, S = short 60/40 at TC's beta."""
    n = int(w.sum())

    def mean(x):
        return float(x[w].mean())

    lo, dm = g - c, np.where(w, m - mean(m), 0.0)
    var = float((dm @ dm) / n)

    def slope(y):
        return float((dm @ np.where(w, y - mean(y), 0.0)) / n / var)

    def res(y):
        return np.where(w, y - mean(y) - slope(y) * (m - mean(m)), 0.0)

    if kind == "A":
        s = slope(tc) / slope(lo)
        h = g - np.sign(s) * c  # LO-less is s times h: gross plus cost when short
        psi_s = dm * (res(tc) - s * res(lo)) / (var * slope(lo))
    elif kind == "S":
        s, h = slope(tc), m
        psi_s = dm * res(tc) / var
    else:
        s, h, psi_s = 0.0, g, np.zeros_like(m)
    x = tc - s * h
    d = w & (m < 0)
    pd_ = d.sum() / n
    T, all_ = float(x[d].mean()), mean(x)
    psi_T = np.where(d, x - T, 0.0) / pd_ - float(h[d].mean()) * psi_s
    psi_all = np.where(w, x - all_, 0.0) - mean(h) * psi_s

    def curv(y):
        z = np.where(w, np.maximum(-m, 0.0), 0.0)
        zr = res(z)
        q = float(zr @ zr) / n
        coef = float(zr @ np.where(w, y, 0.0)) / n / q
        return coef, zr * (res(y) - coef * zr) / q

    cx, psi_c = curv(x)
    psi_c = psi_c - curv(h)[0] * psi_s
    out = {"size": round(s, 4), "months": n, "down_months": int(d.sum()), "down": read(T, psi_T, n), "all": read(all_, psi_all, n),
           "extra_in_down": read(T - all_, psi_T - psi_all, n), "curvature": read(cx, psi_c, n, 1.0)}  # fmt: skip
    if kind != "B":
        out["size_se"] = round(se(psi_s, n, 5), 3)
        out["t_of_LO_beta"] = round(slope(lo) / se(dm * res(lo) / var, n, 5), 2)
    return out


def main(folder: Path, out: Path) -> None:
    d = pd.read_csv(folder / "results/less_exposure_daily.csv.gz", index_col=0, parse_dates=True)  # fmt: skip
    old = pd.read_csv(folder / "results/daily.csv.gz", index_col=0, parse_dates=True)
    J = json.loads((folder / "results/less_exposure.json").read_text())
    sA = J["versions"]["A"]["full"]["s"]
    cost_d = (d["A"] / sA - d["LO"]) / 2  # A = s (gross + cost), LO = gross - cost
    sys.path.insert(0, str(folder))
    import pst

    raw = month(pst.label_returns()["6040"].dropna().loc[d.index[0] :])
    scaled = month(old["P6040"].dropna())
    tc, lo, m = month(d["TC"]), month(d["LO"]), raw
    c = cost_d.groupby(cost_d.index.to_period("M")).sum()
    idx = tc.index
    tc, lo, m, c = (x.reindex(idx).to_numpy() for x in (tc, lo, m, c))
    yr = idx.year.to_numpy()
    g = lo + c
    win = {"full": yr > 0, "without_2008": yr != 2008, "1994_2005": yr <= 2005,
           "half_1994_2002": yr <= 2002, "half_2003_2011": yr >= 2003}  # fmt: skip
    m10 = scaled.reindex(idx).to_numpy()
    has = ~np.isnan(m10)
    other = {k: test(tc, g, c, np.nan_to_num(m10), has, k) for k in "AB"}
    R = {k: {n: test(tc, g, c, m, w, k) for n, w in win.items()} for k in "ABS"}
    big = {"LO": lo, "TC": tc}
    years = {}
    for y in np.unique(yr):
        k = (yr == y) & (m < 0)
        if k.any():
            years[int(y)] = {"down_months": int(k.sum()), **{n: round(100 * float(v[k].mean()), 2) for n, v in big.items()},
                             "A": round(100 * float((sA * (g + c))[k].mean()), 2)}  # fmt: skip
    gap = test(lo * 0 + tc - lo, g, c, m, win["full"], "B")["down"]
    cme = pd.read_csv(folder / "results/seen_cme_daily.csv.gz", index_col=0, parse_dates=True)  # fmt: skip
    lab = pd.read_csv(folder / "results/seen_cme_label.csv", index_col=0, parse_dates=True)["P6040"]  # fmt: skip
    t2, l2 = month(cme["TC"]), month(cme["LO"])
    m2 = month(lab).reindex(t2.index)
    k = np.ones(len(t2), bool)
    z = np.zeros(len(t2))
    seen = {v: test(t2.to_numpy(), l2.to_numpy(), z, m2.to_numpy(), k, v) for v in "AB"}

    # G163's rule by formula on swaps for LO (G178's table 8), then the same shorts judged against cash, as G176 judged its fakes
    def alone(x, mm, w):
        zero = np.zeros(len(x))
        return test(x, zero, zero, mm, w, "B")

    full_short = -0.10 / (m.std(ddof=1) * np.sqrt(12)) * m
    small_short = np.cov(tc, m)[0, 1] / m.var(ddof=1) * m
    arms = {"bills_minus_LO": -lo, "half_LO_minus_LO": -lo / 2, "short_0.16_of_6040_minus_LO": small_short - lo,
            "short_1.07_of_6040_minus_LO": full_short - lo, "short_0.16_of_6040_against_cash": small_short,
            "short_1.07_of_6040_against_cash": full_short}  # fmt: skip
    rule = {
        n: {
            w: {q: alone(x, m, win[w])[q] for q in ("down", "all")}
            for w in ("full", "without_2008")
        }
        for n, x in arms.items()
    }
    rule_seen = {n: {q: alone(x.to_numpy(), m2.to_numpy(), k)[q] for q in ("down", "all")}
                 for n, x in (("TC_minus_LO", t2 - l2), ("bills_minus_LO", -l2))}  # fmt: skip
    post_hoc = {"window": f"{t2.index[0]}..{t2.index[-1]}", **seen}
    post_hoc["G163_rule_by_formula"] = rule_seen
    res = {
        "source": "PR #357 at 0e8c2849, results/less_exposure_daily.csv.gz and daily.csv.gz",
        "newey_west_lag": 5,
        "first_window": R,
        "full_window_with_the_60_40_scaled_to_10pct": other,
        "gap_TC_minus_LO_down": gap,
        "G163_rule_by_formula": rule,
        "by_year_down_months_pct": years,
        "post_hoc_2011_2021_cost_left_out_of_the_short": post_hoc,
    }
    out.write_text(json.dumps(res, indent=1) + "\n")
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
