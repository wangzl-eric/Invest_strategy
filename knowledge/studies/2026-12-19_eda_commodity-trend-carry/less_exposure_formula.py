# 2026-12-20: created by researcher session spare-4 (G178, after the independent check G182).
"""G178 by formula: the same quantities as less_exposure.py, with standard errors that resample nothing (DX155, DX156).

Written after the results were known, to replace the bootstrap p-values as the basis of the conclusion. Definitions are the
plan's, unchanged. The estimates (betas, down-month mean, all-month mean, curvature) solve one stacked set of moment
equations, so the size of the beta match counts as an estimate; the covariance is Newey-West over calendar months (5 lags,
the plan's 6-month block; 3 and 11 shown). One-sided p from the normal. A month outside a window contributes zero at its date.

G182 (researcher session rf-team-g160-bond-state) computed the same numbers first, from hand-derived influence terms on the
saved daily file. This script shares no code with it and rebuilds the returns and costs from the study's engine.
Not counted, no trial. Reads what less_exposure.py and less_exposure_posthoc.py read, nothing else.
Run: PYTHONPATH=. python knowledge/studies/2026-12-19_eda_commodity-trend-carry/less_exposure_formula.py
"""

from __future__ import annotations

import datetime as dt
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import norm

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import less_exposure as L  # noqa: E402

C, cta, r = L.C, L.cta, L.r
LAG, OTHER_LAGS = 5, (3, 11)
Z10 = float(norm.ppf(0.90))  # one-sided 10%, the plan's line


def newey_west(G: np.ndarray, lag: int) -> np.ndarray:
    S = G.T @ G
    for k in range(1, lag + 1):
        X = G[k:].T @ G[:-k]
        S = S + (1 - k / (lag + 1)) * (X + X.T)
    return S


def moments(th, tc, g, c, m, w, kind, s0) -> np.ndarray:
    """One row a month: the two slopes, the down-month mean, the all-month mean, the bent line. Zero in expectation."""
    a1, b1, a2, b2, T, A, p, q, v = th
    d = m < 0
    fit = d if kind == "E" else np.ones_like(d)
    ref = m if kind == "S" else g - c
    if kind in "AE":
        s = b1 / b2
    elif kind == "S":
        s = b1
    else:
        s = s0
    x = tc - (s * m if kind == "S" else s * g - abs(s) * c)
    e1, e2 = fit * (tc - a1 - b1 * m), fit * (ref - a2 - b2 * m)
    z = np.maximum(-m, 0.0)
    e = x - p - q * m - v * z
    return w[:, None] * np.column_stack([e1, e1 * m, e2, e2 * m, d * (x - T), x - A, e, e * m, e * z])  # fmt: skip


def solve(tc, g, c, m, w, kind, s0):
    f = lambda th: moments(th, tc, g, c, m, w, kind, s0)  # noqa: E731
    th = np.array([0.0, 0.1, 0.0, 0.1, 0.0, 0.0, 0.0, 0.0, 0.0])

    def jac(th):
        J = np.empty((9, 9))
        for j in range(9):
            h = np.zeros(9)
            h[j] = 1e-6
            J[:, j] = (f(th + h).sum(0) - f(th - h).sum(0)) / 2e-6
        return J

    for _ in range(200):
        step = np.linalg.solve(jac(th), f(th).sum(0))
        th = th - step
        if np.abs(step).max() < 1e-12:
            break
    assert np.abs(f(th).sum(0)).max() < 1e-9
    return th, jac(th), f(th)


def test(tc, g, c, m, kind: str, s0: float = 0.0, w=None) -> dict:
    w = np.ones(len(m), bool) if w is None else np.asarray(w, bool)
    th, J, G = solve(tc, g, c, m, w, kind, s0)
    Ji = np.linalg.inv(J)
    V = {k: Ji @ newey_west(G, k) @ Ji.T for k in (LAG, *OTHER_LAGS)}

    def read(a, scale=100.0):
        a = np.asarray(a, float)
        est = float(a @ th)
        se = {k: float(np.sqrt(a @ v @ a)) for k, v in V.items()}
        z = float(norm.ppf(0.95))
        return {"value": r(scale * est, 3), "se": r(scale * se[LAG], 3), "t": r(est / se[LAG], 2), "p": r(norm.sf(est / se[LAG]), 5),
                "ci90": [r(scale * (est + q * z * se[LAG]), 3) for q in (-1, 1)],
                "t_lag3_lag11": [r(est / se[k], 2) for k in OTHER_LAGS]}  # fmt: skip

    u = np.eye(9)
    psi = (
        -int(w.sum()) * (G @ Ji.T)[:, 4]
    )  # each month's contribution to the down-month mean; they add up to zero
    s = th[1] / th[3] if kind in "AE" else th[1] if kind == "S" else s0
    return {"size": r(s, 4), "months": int(w.sum()), "down_months": int((w & (m < 0)).sum()), "down": read(u[4]), "all": read(u[5]),
            "extra_in_down": read(u[4] - u[5]), "curvature": read(u[8], 1.0), "_psi": psi}  # fmt: skip


def months_needed(effect: float, se: float, n: int) -> dict:
    """Months of the same kind of data until a true ``effect`` clears the one-sided 10% line half the time, and 80% of the time."""
    out = {}
    for name, power in (("half_the_time", 0.5), ("80pct", 0.8)):
        k = n * ((Z10 + norm.ppf(power)) * se / effect) ** 2
        out[name] = {"months": int(np.ceil(k)), "years": r(k / 12, 1)}
    return out


def first_window() -> dict:
    S = L.setup()
    a = S["a"]
    J = json.loads((HERE / "results/less_exposure.json").read_text())
    saved = pd.read_csv(HERE / "results/less_exposure_daily.csv.gz", index_col=0, parse_dates=True)  # fmt: skip
    first = saved.index[0]
    ten = pd.DataFrame(10.0, index=a.sig.index, columns=a.sig.columns)
    net, cost = {}, {}
    for n, F in (("LO", ten), ("TC", a.F)):
        net[n], cost[n], _, _ = L.arm(a.d, F, a.sig, S["ok"], S["start"])
        gap = float((net[n].loc[first:].reindex(saved.index) - saved[n]).abs().max())
        assert gap < 1e-6, (n, gap)
    M = C.month(S["lab"]["6040"].dropna().loc[first:])
    TC, LO = (C.month(net[n].loc[first:]).reindex(M.index) for n in ("TC", "LO"))
    c = L.monthly_sum(cost["LO"].loc[first:]).reindex(M.index).to_numpy()
    tc, lo, m = TC.to_numpy(), LO.to_numpy(), M.to_numpy()
    g, yr = lo + c, M.index.year
    win = {"full": np.ones(len(m), bool), "without_2008": yr != 2008, "1994_2005": yr <= 2005,
           "half_1994_2002": yr <= 2002, "half_2003_2011": yr >= 2003}  # fmt: skip
    out = {}
    for v in "ABCDE":
        out[v] = {}
        for k, w in win.items():
            if v in "CD" and k.startswith("half"):
                continue
            s0 = J["versions"][v][k]["s"] if v in "CD" else 0.0
            x = out[v][k] = test(tc, g, c, m, v, s0, w)
            if not k.startswith(
                "half"
            ):  # same estimates as the recorded run, only the errors are new
                old = J["versions"][v][k]
                got = (
                    x["down"]["value"],
                    x["all"]["value"],
                    x["extra_in_down"]["value"],
                    x["curvature"]["value"],
                )
                want = (
                    old["T_pct"],
                    old["mean_all_pct"],
                    old["shape_part_pct"],
                    old["curvature_c"],
                )
                assert np.allclose(got, want, atol=0.0021), (v, k, got, want)  # fmt: skip
    psi_oct08 = r(100 * float(out["A"]["full"]["_psi"][list(M.index.strftime("%Y-%m")).index("2008-10")]), 1)  # fmt: skip
    out["S"] = {"full": test(tc, g, c, m, "S")}
    zero = np.zeros(len(m))
    small = J["betas"]["TC_on_6040"]["beta"]
    big = -0.10 / (float(M.std()) * np.sqrt(12))
    arms = {"TC_minus_LO": tc - lo, "bills_minus_LO": -lo, "half_LO_minus_LO": -0.5 * lo,
            "small_short_minus_LO": small * m - lo, "big_short_minus_LO": big * m - lo, "big_short_against_cash": big * m}  # fmt: skip
    rule = {n: {k: {q: test(x, zero, zero, m, "B", 0.0, win[k])[q] for q in ("down", "all")} for k in ("full", "without_2008")}
            for n, x in arms.items()}  # fmt: skip
    ex = out["A"]["full"]["extra_in_down"]
    # the same test with the 60/40 scaled to 10% volatility (G163's saved P6040), which the plan did not choose
    daily = pd.read_csv(HERE / "results/daily.csv.gz", index_col=0, parse_dates=True)
    m10 = C.month(daily["P6040"].dropna()).reindex(M.index).to_numpy()
    has = np.isfinite(m10)
    m10 = np.where(has, m10, 0.0)
    scaled = {v: {k: test(tc, g, c, m10, v, 0.0, has & win[k]) for k in ("full", "without_2008")} for v in "AB"}  # fmt: skip
    s10 = scaled["A"]["full"]["size"]
    x10 = (tc - (s10 * g - abs(s10) * c))[has]
    q = pd.qcut(m10[has], 5, labels=False)
    scaled["A_quintiles_pct"] = [r(100 * float(x10[q == i].mean()), 2) for i in range(5)]  # fmt: skip
    need = {f"true_extra_{e}": months_needed(e, ex["se"], len(m)) for e in (ex["value"], L.PLANNING)}  # fmt: skip
    return {"window": f"{M.index[0].date()}..{M.index[-1].date()}", "versions": out, "G163_rule": rule, "with_6040_scaled_to_10pct": scaled, "contribution_2008_10_pct": psi_oct08,
            "extra_found_half_the_time_pct": r(Z10 * ex["se"], 3), "months_needed_one_sided_10pct": need}  # fmt: skip


def seen_window() -> dict:
    """CME 2011-08..2021-12: post hoc, seen before, never in the verdict. Built as in less_exposure_posthoc.seen_window."""
    d = cta.load()
    sig = cta.ann_vol(d.ret)
    F = cta.combined(cta.trend_forecast(d, sig), cta.carry_forecast(d, sig))
    start = cta.book_start(d)
    ten = pd.DataFrame(10.0, index=sig.index, columns=sig.columns)
    mon, cost = {}, {}
    for n, f in (("LO", ten), ("TC", F)):
        b = cta.run_book(d, f, sig, classes=cta.COMMODITY, start=start)
        k = C.scale_ex_ante(b.net.loc[start:])
        mon[n] = C.month((k * b.net.loc[start:]).dropna().loc["2011-06-01":])
        cost[n] = L.monthly_sum((k * b.cost.loc[start:]).dropna().loc["2011-06-01":])
    idx = mon["TC"].index
    es = d.ret["ES"].fillna(0.0) * 0.6 + d.ret["ZN"].fillna(0.0) * 0.4
    r1 = pd.read_csv(HERE.parent / "2026-12-16_ladder-r1-r2-r4/results/ladder_daily.csv.gz", index_col=0, parse_dates=True)["R1"]  # fmt: skip
    old = json.loads((HERE / "results/less_exposure_posthoc.json").read_text())["seen_cme"]  # fmt: skip
    tc, lo = mon["TC"].to_numpy(), mon["LO"].to_numpy()
    c = cost["LO"].reindex(idx).to_numpy()
    zero = np.zeros(len(idx))
    out = {"window": f"{idx[0].date()}..{idx[-1].date()}", "post_hoc": True}
    for name, lab in (("cme_6040", C.month(es.loc["2011-06-01" : cta.END])), ("R1", C.month(r1.loc[: cta.END]))):  # fmt: skip
        m = lab.reindex(idx).to_numpy()
        x = {v: test(tc, lo + c, c, m, v) for v in "AB"}
        for v in "AB":
            assert abs(x[v]["down"]["value"] - old[name][v]["T_pct"]) < 0.0021, (name, v)  # fmt: skip
        out[name] = {**x, "TC_minus_LO": test(tc - lo, zero, zero, m, "B"), "bills_minus_LO": test(-lo, zero, zero, m, "B")}  # fmt: skip
    return out


def main() -> None:
    out = {"run_at": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
           "method": "stacked moment equations, Newey-West covariance, one-sided normal p; nothing resampled, shifted or made up",
           "newey_west_lag": LAG, "first_window": first_window(), "seen_cme": seen_window()}  # fmt: skip

    def drop(x):
        return (
            {k: drop(v) for k, v in x.items() if k != "_psi"}
            if isinstance(x, dict)
            else x
        )

    out = drop(out)
    (HERE / "results/less_exposure_formula.json").write_text(json.dumps(out, indent=1) + "\n")  # fmt: skip
    L.log("g178_formula", note="standard errors by formula after the check G182; same estimates; not counted, no verdict")  # fmt: skip

    def show(n, x):
        cells = [
            f"{k}: {v['value']:+.3f} t{v['t']:+.2f} p{v['p']:.4f} {v['ci90']} {v['t_lag3_lag11']}"
            for k, v in x.items()
            if isinstance(v, dict)
        ]
        print(f"{n:34s}", *cells, sep=" | ")

    f = out["first_window"]
    for v, ws in f["versions"].items():
        for k, x in ws.items():
            show(f"{v} {k} s={x['size']}", x)
    for n, ws in f["G163_rule"].items():
        for k, x in ws.items():
            show(f"rule {n} {k}", x)
    for v in "AB":
        for k, x in f["with_6040_scaled_to_10pct"][v].items():
            show(f"60/40 at 10% {v} {k} s={x['size']}", x)
    print(
        f["with_6040_scaled_to_10pct"]["A_quintiles_pct"], f["contribution_2008_10_pct"]
    )
    print(f["extra_found_half_the_time_pct"], f["months_needed_one_sided_10pct"])
    for lab in ("cme_6040", "R1"):
        for n, x in out["seen_cme"][lab].items():
            show(f"SEEN {lab} {n} s={x['size']}", x)


if __name__ == "__main__":
    main()
