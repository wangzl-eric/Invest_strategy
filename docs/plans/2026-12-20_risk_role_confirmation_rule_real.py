# 2026-12-20: created by researcher session rf-team-g162-credit-hedge (lead goal G176, after the check in PR #362).
"""The real-data numbers of 2026-12-20_risk_role_confirmation_rule.md. Nothing is simulated, resampled or shifted.

Positions over cash, monthly, against the 60/40's months:
  a short of the 60/40 (at 10% volatility, and at the beta of IDEA-105's TC), TC itself, and the saved returns of IDEA-103 and
  IDEA-100; then TC against the two "hold less" baselines G178 ran (bills, and LO scaled to TC's beta).
Errors: every estimate is the root of a list of averages (means, slopes, the size of the beta match), solved exactly. The error
comes from those averages' own monthly terms, added with Newey-West weights (5 lags), so neighbouring months may move together
and the size of the match is itself an estimate. A second implementation: it shares no code with the check's
2026-12-20_g182_closed_form.py (PR #362), which solves the same estimates by hand-derived terms.

Windows: pysystemtrade 1994-03..2011-05; CME 2011-08..2021-12 read apart, post hoc (DX146). IDEA-103 and IDEA-100 use rows from 1993 to
2021 only; earlier rows (reserved, RES-001) are dropped as text before any number is parsed. Nothing from 2022 on.
NOT RUN HERE: stock at the same beta inside the book, the comparison the page proposes.

TC, LO and the books come from G178's saved series, read from its commit. Run:
PYTHONPATH=. python docs/plans/2026-12-20_risk_role_confirmation_rule_real.py
"""

from __future__ import annotations

import gzip
import io
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import norm

HERE = Path(__file__).resolve().parent
STUDIES = HERE.parents[1] / "knowledge/studies"
COM = "2026-12-19_eda_commodity-trend-carry"
G178 = "0e8c2849"  # PR #357
LAGS = 5
FIRST, LAST = "1993-01-01", "2021-12-31"


def table(raw: bytes) -> pd.DataFrame:
    """Rows from 1993 to 2021; the others are dropped as text."""
    text = gzip.decompress(raw).decode() if raw[:2] == b"\x1f\x8b" else raw.decode()
    head, *rows = text.splitlines(keepends=True)
    keep = [r for r in rows if FIRST <= r[:10] <= LAST]
    return pd.read_csv(io.StringIO(head + "".join(keep)), index_col=0, parse_dates=True)


def saved(path: str) -> pd.DataFrame:
    return table((STUDIES / path).read_bytes())


def from_g178(name: str) -> bytes:
    ref = f"{G178}:knowledge/studies/{COM}/results/{name}"
    return subprocess.run(["git", "show", ref], cwd=HERE, check=True, capture_output=True).stdout  # fmt: skip


def month(r: pd.Series) -> pd.Series:
    r = r.dropna()
    return (1 + r).groupby(r.index.to_period("M")).prod() - 1


# ---------------------------------------------------------------- estimates and their errors
def solve(terms, theta: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """``terms(theta)`` gives months x averages; returns the exact root and its Newey-West covariance."""

    def mean(t):
        return terms(t).mean(axis=0)

    def slope(t):
        h = 1e-6 * np.maximum(np.abs(t), 1e-2)
        return np.column_stack([(mean(t + s) - mean(t - s)) / (2 * s.max()) for s in np.diag(h)])  # fmt: skip

    for _ in range(50):
        step = np.linalg.solve(slope(theta), mean(theta))
        theta = theta - step
        if np.abs(step).max() < 1e-13:
            break
    g = terms(theta)
    n = len(g)
    S = g.T @ g
    for k in range(1, LAGS + 1):
        c = g[k:].T @ g[:-k]
        S += (1 - k / (LAGS + 1)) * (c + c.T)
    J = np.linalg.inv(slope(theta))
    return theta, J @ S @ J.T / n**2


def pct(value: float, se: float, scale: float = 100.0) -> dict:
    if (
        se < 1e-9
    ):  # exact by construction, such as the slope of a short of the 60/40 itself
        return {
            "value": round(scale * value, 3),
            "t": None,
            "p_one_sided": None,
            "ci90": None,
        }
    t, z = value / se, norm.ppf(0.95)
    return {"value": round(scale * value, 3), "t": round(t, 2), "p_one_sided": round(float(norm.sf(t)), 4),
            "ci90": [round(scale * (value + q * z * se), 3) for q in (-1, 1)]}  # fmt: skip


def read(x, m, lo=None, cost=None, keep=None) -> dict:
    """x against the 60/40's months. With ``lo``, x minus LO scaled to x's beta (size re-estimated inside the error).

    ``cost`` is LO's monthly trading cost, paid on the absolute size. ``keep`` marks the months of a sub-period; the others
    count as zero at their own date, so months keep their distance.
    """
    x, m = np.asarray(x, float), np.asarray(m, float)
    keep = np.ones(len(m), bool) if keep is None else np.asarray(keep)
    d, z = (m < 0).astype(float), np.maximum(-m, 0.0)
    matched = lo is not None
    if matched:
        cost = np.zeros(len(m)) if cost is None else np.asarray(cost, float)
        lo = np.asarray(lo, float)
        gross = lo + cost

    def terms(t):
        a1, b1, down, every, ca, cb, cc = t[:7]
        y, extra = x, []
        if matched:
            s = b1 / t[8]
            y = x - (s * gross - abs(s) * cost)
            f = lo - t[7] - t[8] * m
            extra = [f, f * m]
        e, u = x - a1 - b1 * m, y - ca - cb * m - cc * z
        cols = [e, e * m, d * (y - down), y - every, u, u * m, u * z, *extra]
        return np.column_stack(cols) * keep[:, None]

    mk, xk = m[keep], x[keep]
    start = [0.0, np.polyfit(mk, xk, 1)[0], 0.0, 0.0, 0.0, 0.0, 0.0]
    if matched:
        start += [0.0, np.polyfit(mk, lo[keep], 1)[0]]
    t, V = solve(terms, np.array(start))
    se = np.sqrt(np.diag(V))
    out = {"months": int(keep.sum()), "down_months": int((d * keep).sum()), "beta": pct(t[1], se[1], 1.0),
           "down_months_pct": pct(t[2], se[2]), "all_months_pct": pct(t[3], se[3]),
           "extra_in_down_pct": pct(t[2] - t[3], float(np.sqrt(V[2, 2] + V[3, 3] - 2 * V[2, 3]))),
           "curvature": pct(t[6], se[6], 1.0)}  # fmt: skip
    if matched:
        out["size_of_LO"] = round(t[1] / t[8], 3)
    return out


def book(r: pd.Series) -> dict:
    g = np.cumprod(1 + r.to_numpy())
    dd = float((g / np.maximum(np.maximum.accumulate(g), 1.0) - 1).min())
    cagr = float(g[-1] ** (12 / len(g)) - 1)
    return {"months": len(g), "mean_pct": round(100 * float(r.mean()), 3), "maxdd_pct": round(100 * dd, 1),
            "calmar": round(cagr / -dd, 2)}  # fmt: skip


def years_to_show(
    limit: float, vol: float, chance: float, level: float = 0.10
) -> float:
    """Years until a true cost of 0 is told from ``limit`` a year with this chance (one-sided ``level``)."""
    return ((norm.ppf(1 - level) + norm.ppf(chance)) * vol / limit) ** 2


# ---------------------------------------------------------------- main
def main() -> None:
    sys.path.insert(0, str(STUDIES / COM))
    import pst

    daily = table(from_g178("less_exposure_daily.csv.gz"))
    old = json.loads(from_g178("less_exposure.json"))
    size = old["versions"]["A"]["full"]["s"]
    six = month(pst.label_returns()["6040"].loc[daily.index[0] :])
    tc, lo = month(daily["TC"]), month(daily["LO"])
    # the saved short is size * (LO + cost) - |size| * cost; the match's size comes from the series itself, not its rounding
    exact = np.polyfit(six, tc, 1)[0] / np.polyfit(six, lo, 1)[0]
    assert abs(exact - size) < 1e-3, (exact, size)
    cd = (daily["A"] / exact - daily["LO"]) / 2
    cost = cd.groupby(cd.index.to_period("M")).sum()
    assert tc.index.equals(six.index) and tc.index.equals(cost.index)
    yr = six.index.year
    parts = {"1994-03..2011-05": None, "1994-2002": yr <= 2002, "2003-2011": yr >= 2003, "without 2008": yr != 2008}  # fmt: skip

    big = 0.10 / (float(six.std()) * np.sqrt(12))
    small = -float(np.polyfit(six, tc, 1)[0])
    first = {
        "short_6040_at_10pct_volatility": {"size": round(big, 3), **read(-big * six, six)},
        "short_6040_at_TC_beta": {"size": round(small, 3), **read(-small * six, six)},
        "LO": read(lo, six),
        "TC_minus_bills": {n: read(tc, six, keep=k) for n, k in parts.items()},
        "TC_minus_LO_at_TC_beta": {n: read(tc, six, lo, cost, k) for n, k in parts.items()},
        "short_small_minus_LO": read(-small * six - lo, six),
        "short_big_minus_LO": read(-big * six - lo, six),
        "bills_minus_LO": read(-lo, six),
    }  # fmt: skip
    first["short_6040_size_where_gap_to_LO_reaches_t_1.28"] = next(
        round(k, 2) for k in np.arange(0.01, 1.5, 0.01)
        if read(-k * six - lo, six)["down_months_pct"]["t"] >= 1.2816)  # fmt: skip

    bb = pd.DataFrame({n: month(daily["BB_" + n]) for n in ("TC", "LO", "B", "A")}).dropna()  # fmt: skip
    by = bb.index.year
    books = {w: {n: book(bb[n][k]) for n in bb} for w, k in
             (("full", by > 0), ("1994-2002", by <= 2002), ("2003-2011", by >= 2003))}  # fmt: skip
    for n in bb:
        assert books["full"][n]["maxdd_pct"] == round(old["books"][n]["full"]["maxdd_pct"], 1), n  # fmt: skip

    cme, lab = saved(f"{COM}/results/seen_cme_daily.csv.gz"), saved(f"{COM}/results/seen_cme_label.csv")  # fmt: skip
    t2, l2 = month(cme["TC"]), month(cme["LO"])
    m2 = month(lab["P6040"]).reindex(t2.index)
    r1 = month(saved("2026-12-16_ladder-r1-r2-r4/results/ladder_daily.csv.gz")["R1"]).reindex(t2.index)  # fmt: skip
    k2 = 0.10 / (float(m2.std()) * np.sqrt(12))
    later = {
        "window": f"{t2.index[0]}..{t2.index[-1]}",
        "note": "post hoc; LO's trading cost is left out of the scaled LO",
        "short_6040_at_10pct_volatility": {"size": round(k2, 3), **read(-k2 * m2, m2)},
        "TC_minus_bills": read(t2, m2),
        "TC_minus_LO_at_TC_beta": read(t2, m2, l2),
        "LO": read(l2, m2),
        "bills_minus_LO": read(-l2, m2),
        "TC_in_R1_down_months": read(t2, r1),
    }

    ins = saved("2026-12-16_eda_duration-insurance/results/proxy_daily.csv.gz")
    v0 = saved("2026-12-19_sandbox_credit-vol-scaling/results/variants_daily.csv.gz")["V0"]  # fmt: skip
    plain = month(ins["plain"])
    others = {}
    for n, h in (("IDEA-103", month(ins["A"]) - plain), ("IDEA-100", month(v0))):
        j = pd.concat([h, plain], axis=1, keys=["h", "m"]).dropna()
        others[n] = {"window": f"{j.index[0]}..{j.index[-1]}", "own_volatility_pct": round(100 * float(j["h"].std()) * np.sqrt(12), 2),
                     **read(j["h"], j["m"])}  # fmt: skip

    years = {f"limit {c:.0%} a year": {f"{p:.0%}": round(years_to_show(c, 0.10, p), 1) for p in (0.5, 0.8)} for c in (0.02, 0.05, 0.10)}  # fmt: skip
    out = {"kind": "real data, errors by formula; nothing simulated or resampled", "newey_west_lags": LAGS, "g178_commit": G178,
           "not_run": "stock at the same beta inside the book", "first_window": first, "books_first_window": books,
           "later_window_post_hoc": later, "other_cards": others, "years_to_show_the_cost_by_formula": years}  # fmt: skip
    (HERE / "2026-12-20_risk_role_confirmation_rule_real.json").write_text(json.dumps(out, indent=1) + "\n")  # fmt: skip
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
