# 2026-12-20: created by researcher session rf-team-g162-credit-hedge (lead goal G185). Committed before its first run.
"""Numbers for two charter questions (DX159): the volatility that follows from a 10% maximum drawdown, and an overlay's lines.

Real data from saved series, and formulas. Nothing is simulated or resampled (DX155, DX156). No trial, no new signal. Rows
before 1993 (1970-1992 is RES-001) and after 2021 are dropped as text before any number is parsed.

FIXED HERE, BEFORE THE FIRST RUN (the recorded Sharpe and drawdown of most of these books were already known to the writer)
---------------------------------------------------------------------------------------------------------------------------
Part 1. Daily returns over cash, compounded. rho = maximum drawdown / annualised volatility, both of the same stretch.
  Books: three 60/40s (M-103 proxy, M-001 ETFs, M-129 futures), M-010 recorded book, M-030 candidate, M-070 R1, M-130 book proxy.
  Parts: the five modules M-060..M-064, commodities long only M-125, SPY M-002, S&P 500 and 10-year futures.
  Stretches: the whole saved history, and 1993-97, 1998-2002, 2003-07, 2008-12, 2013-17, 2018-21 (a stretch counts with 3 years).
  Volatility target = 10% / rho, cut down to a tenth of a point, with three choices of rho:
    worst seen   the largest whole-history rho among the books (10 years or more)
    typical      the median rho of the books' stretches
    formula      95th percentile of rho of a normal walk at Sharpe 0.5 over 20 years (the recorded base_book_v1 prior), solved
                 from the known law of a Brownian motion's drawdown, not drawn
  Check on real data: size each series by its own volatility in the stretch before, read the drawdown of the next one.
  "Worst seen" is also run strictly on the past (rho from the books' histories up to the stretch before).
  RECOMMENDATION RULE: worst seen, because the owner's line is about the history's maximum drawdown and it needs no assumed
  Sharpe; if its past-only version broke 10% in any book's stretch, the smaller of worst seen and formula.

Part 2. O = the book with the overlay, B = the same book without it, over cash. Baseline = k B with the rest in cash,
  k = volatility of O / volatility of B over the whole window (daily). Sharpe of the baseline is B's, whatever k is.
  Sharpe: annualised. Drawdown: of k B and of O. Tail: the mean of each book's OWN worst 10% of months (choosing the months by
  B's worst would flatter any overlay: B was picked for being bad there, O was not).
  Errors by formula (Newey-West, 5 months) for the Sharpe difference and the tail difference; a drawdown has none.
  Lines, three options:
    margin       drawdown at least a tenth shallower; Sharpe may fall, but by no larger share than the drawdown; tail not worse
    zero         the same three, any amount
    error bar    zero, and the Sharpe or the tail difference has t >= 1.28
  Illustration, post hoc, decides nothing: IDEA-104 (M-119 on M-103, 1993-2021), IDEA-100 (M-133 and M-117 on M-070,
  2010-2021), IDEA-105 (M-131 on M-130, 1994-2011). IDEA-105's 2011-2021 book was never saved, so it is missing.

Run: PYTHONPATH=. python docs/plans/2026-12-20_risk_target_and_overlay_lines.py
"""

from __future__ import annotations

import gzip
import io
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import brentq

HERE = Path(__file__).resolve().parent
STUDIES = HERE.parents[1] / "knowledge/studies"
OUT = HERE / "2026-12-20_risk_target_and_overlay_lines.json"
FIRST, LAST = "1993-01-01", "2021-12-31"
TD, DD_TARGET, LAGS, TAIL = 252, 0.10, 5, 0.10
BLOCKS = ((1993, 1997), (1998, 2002), (2003, 2007), (2008, 2012), (2013, 2017), (2018, 2021))  # fmt: skip
MIN_DAYS, LONG = 3 * 250, 10 * 250
PRIOR_SHARPE, YEARS, LEVEL = 0.5, 20, 0.95
MARGIN, T_LINE = 0.10, 1.2816


def saved(path: str) -> pd.DataFrame:
    """Rows from 1993 to 2021; the others are dropped as text."""
    raw = gzip.decompress((STUDIES / path).read_bytes()).decode()
    head, *rows = raw.splitlines(keepends=True)
    keep = [r for r in rows if FIRST <= r[:10] <= LAST]
    return pd.read_csv(io.StringIO(head + "".join(keep)), index_col=0, parse_dates=True)


def series() -> tuple[dict, dict]:
    com = "2026-12-19_eda_commodity-trend-carry"
    sys.path.insert(0, str(STUDIES / com))
    import pst

    us = saved("2026-12-19_eda_inflation-state-insurance/results/us_daily.csv.gz")
    bench = saved("2026-12-13_train_bench/results/daily.csv.gz")
    old = saved("2026-12-16_eda_modular-book/results/r0_daily.csv.gz")
    lad = saved("2026-12-16_ladder-r1-r2-r4/results/ladder_daily.csv.gz")
    mod = saved("2026-12-16_module-profiles/results/streams.csv.gz")
    pair = saved(f"{com}/results/daily.csv.gz")
    fut = pst.label_returns()
    books = {"M-103": us["plain"], "M-001": bench["60/40"] - bench["cash"], "M-129": fut["6040"], "M-010": old["recorded"],
             "M-030": old["candidate"], "M-070": lad["R1"], "M-130": pair["BB_LO"]}  # fmt: skip
    parts = {"M-060": mod["EQ"], "M-061": mod["DURATION"], "M-062": mod["CREDIT"], "M-063": mod["COMMOD"], "M-064": mod["GOLD"],
             "M-125": pair["LO"], "M-002": bench["SPY"] - bench["cash"], "SP500 futures": fut["SP500"], "US10 futures": fut["US10"]}  # fmt: skip
    return {k: v.dropna() for k, v in books.items()}, {k: v.dropna() for k, v in parts.items()}  # fmt: skip


# ---------------------------------------------------------------- reading a stretch
def maxdd(r: pd.Series) -> float:
    g = np.cumprod(1 + r.to_numpy())
    return float(-(g / np.maximum(np.maximum.accumulate(g), 1.0) - 1).min())


def vol(r: pd.Series) -> float:
    return float(r.std() * np.sqrt(TD))


def read(r: pd.Series) -> dict:
    v, d = vol(r), maxdd(r)
    return {"from": str(r.index[0].date()), "to": str(r.index[-1].date()), "years": round(len(r) / TD, 1), "vol_pct": round(100 * v, 2),
            "maxdd_pct": round(100 * d, 2), "rho": round(d / v, 3), "sharpe": round(float(r.mean() / r.std() * np.sqrt(TD)), 2)}  # fmt: skip


def blocks(r: pd.Series) -> dict:
    out = {}
    for a, b in BLOCKS:
        x = r[(r.index.year >= a) & (r.index.year <= b)]
        if len(x) >= MIN_DAYS:
            out[f"{a}-{b}"] = x
    return out


# ---------------------------------------------------------------- the drawdown of a Brownian motion
def stays_inside(depth: float, sharpe: float, years: float, n: int = 60) -> float:
    """P(maximum drawdown <= depth) when volatility is 1 a year: survival of the drawdown process, reflected at 0, killed at depth.

    Eigenfunctions f = exp(s x) (cos w x - (s / w) sin w x) of f''/2 - s f', weight exp(-2 s x), f'(0) = 0, f(depth) = 0.
    """
    s, h = sharpe, depth
    x = np.linspace(0.0, h, 4001)
    weight = np.exp(-2 * s * x)
    terms = []
    # roots of cos(w h) = (s / w) sin(w h), one per half turn; the first is imaginary when s h > 1
    for j in range(n):
        lo, hi = j * np.pi / h + 1e-9, (j + 1) * np.pi / h - 1e-9

        def g(w):
            return w * np.cos(w * h) - s * np.sin(w * h)

        if g(lo) * g(hi) < 0:
            w = brentq(g, lo, hi, xtol=1e-13)
            terms.append(((w**2 + s**2) / 2, np.exp(s * x) * (np.cos(w * x) - s / w * np.sin(w * x))))  # fmt: skip
    if s * h > 1:
        w = brentq(lambda w: w * np.cosh(w * h) - s * np.sinh(w * h), 1e-9, s)
        terms.append(((s**2 - w**2) / 2, np.exp(s * x) * (np.cosh(w * x) - s / w * np.sinh(w * x))))  # fmt: skip
    p = 0.0
    for lam, f in terms:
        c = np.trapezoid(weight * f, x) / np.trapezoid(weight * f * f, x)
        p += c * f[0] * np.exp(-lam * years)
    return float(p)


def rho_quantile(q: float, sharpe: float, years: float) -> float:
    return float(brentq(lambda h: stays_inside(h, sharpe, years) - q, 0.4, 25.0, xtol=1e-6))  # fmt: skip


# ---------------------------------------------------------------- part 1
def cut(x: float) -> float:
    """Down to a tenth of a point."""
    return float(np.floor(round(1000 * x, 6)) / 1000)


def part1(books: dict, parts: dict) -> tuple[dict, dict]:
    whole = {k: read(r) for k, r in {**books, **parts}.items()}
    bl = {k: {b: read(x) for b, x in blocks(r).items()} for k, r in {**books, **parts}.items()}  # fmt: skip
    worst = max((whole[k]["rho"], k) for k, r in books.items() if len(r) >= LONG)
    inner = [v["rho"] for k in books for v in bl[k].values()]
    formula = rho_quantile(LEVEL, PRIOR_SHARPE, YEARS)
    rhos = {"worst_seen": worst[0], "typical": float(np.median(inner)), "formula": formula}  # fmt: skip
    target = {k: cut(DD_TARGET / v) for k, v in rhos.items()}

    rows = []
    for k, r in {**books, **parts}.items():
        bs = list(blocks(r).items())
        for (b0, x0), (b1, x1) in zip(bs, bs[1:]):
            end = pd.Timestamp(f"{b0[-4:]}-12-31")
            past = [maxdd(q[:end]) / vol(q[:end]) for q in books.values() if len(q[:end]) >= MIN_DAYS]  # fmt: skip
            row = {"series": k, "book": k in books, "sized_on": b0, "read_on": b1}
            for name, t in {**target, "worst_seen_past_only": cut(DD_TARGET / max(past))}.items():  # fmt: skip
                row[name] = {"target_pct": round(100 * t, 1), "maxdd_pct": round(100 * maxdd(x1 * t / vol(x0)), 2),
                             "vol_pct": round(100 * vol(x1) * t / vol(x0), 2)}  # fmt: skip
            rows.append(row)
    names = [*target, "worst_seen_past_only"]
    score = {g: {n: {"stretches": len(sel), "deeper_than_10pct": sum(x[n]["maxdd_pct"] > 10 for x in sel),
                     "deepest_pct": max(x[n]["maxdd_pct"] for x in sel)} for n in names}
             for g, sel in (("books", [x for x in rows if x["book"]]), ("parts", [x for x in rows if not x["book"]]))}  # fmt: skip
    broke = score["books"]["worst_seen_past_only"]["deeper_than_10pct"] > 0
    pick = min(("worst_seen", "formula"), key=target.get) if broke else "worst_seen"
    grid = {f"sharpe {s}": {f"{y} years": {f"{q:.0%}": round(rho_quantile(q, s, y), 2) for q in (0.5, 0.8, 0.95)} for y in (5, 10, 20)}
            for s in (0.3, 0.5, 0.7, 1.0)}  # fmt: skip
    chance = {f"vol {v:.1%}": {f"{y} years": round(1 - stays_inside(DD_TARGET / v, PRIOR_SHARPE, y), 3) for y in (5, 10, 20)}
              for v in sorted({*target.values(), 0.02, 0.03, 0.04, 0.05, 0.10})}  # fmt: skip
    size = {k: {"realised_vol_pct": whole[k]["vol_pct"], "maxdd_pct": whole[k]["maxdd_pct"],
                **{n: round(t / vol(books[k]), 3) for n, t in target.items()}} for k in books}  # fmt: skip
    spread = {g: {"min": min(v), "median": round(float(np.median(v)), 2), "max": max(v), "n": len(v)} for g, v in
              (("books", inner), ("parts", [x["rho"] for k in parts for x in bl[k].values()]))}  # fmt: skip
    return {"whole": whole, "stretches": bl, "spread_of_rho_across_stretches": spread, "rho": rhos, "worst_seen_is": worst[1], "target": target,
            "next_stretch": rows, "next_stretch_score": score, "recommended": pick, "formula_rho": grid,
            "formula_chance_of_more_than_10pct": chance, "multiplier_on_recorded_size": size}, target  # fmt: skip


# ---------------------------------------------------------------- part 2
def month(r: pd.Series) -> pd.Series:
    return (1 + r).groupby(r.index.to_period("M")).prod() - 1


def nw_se(psi: np.ndarray) -> float:
    n = len(psi)
    v = psi @ psi + sum(2 * (1 - j / (LAGS + 1)) * (psi[j:] @ psi[:-j]) for j in range(1, LAGS + 1))  # fmt: skip
    return float(np.sqrt(v)) / n


def scale_free(x: np.ndarray) -> tuple[float, np.ndarray, float, np.ndarray]:
    """Monthly Sharpe and worst-10%-mean over volatility, each with its month-by-month terms."""
    m, s = x.mean(), x.std()
    ps = ((x - m) ** 2 - s**2) / (2 * s)
    sr, psr = m / s, (x - m) / s - m / s**2 * ps
    cut_ = np.sort(x)[max(int(round(TAIL * len(x))), 1) - 1]
    low = x <= cut_
    p = low.mean()
    es = x[low].mean()
    pes = np.where(low, x - cut_, 0.0) / p + cut_ - es
    return float(sr), psr, float(es / s), (pes - es / s * ps) / s


def overlay(o: pd.Series, b: pd.Series) -> dict:
    j = pd.concat([o, b], axis=1, keys=["o", "b"]).dropna()
    k = vol(j["o"]) / vol(j["b"])
    less = k * j["b"]
    mo, ml = month(j["o"]), month(less)
    so, pso, to, pto = scale_free(mo.to_numpy())
    sb, psb, tb, ptb = scale_free(ml.to_numpy())
    n = max(int(round(TAIL * len(mo))), 1)
    sh = [float(x.mean() / x.std() * np.sqrt(TD)) for x in (j["o"], less)]
    dd = [maxdd(x) for x in (j["o"], less)]
    tail = [float(x.nsmallest(n).mean()) for x in (mo, ml)]
    t_sh, t_tail = (so - sb) / nw_se(pso - psb), (to - tb) / nw_se(pto - ptb)
    shallower, kept = 1 - dd[0] / dd[1], sh[0] / sh[1]
    lines = {"drawdown": {"margin": shallower >= MARGIN, "zero": shallower > 0},
             "sharpe": kept >= 1 - shallower, "tail": tail[0] >= tail[1]}  # fmt: skip
    zero = lines["drawdown"]["zero"] and lines["sharpe"] and lines["tail"]
    return {"window": f"{j.index[0].date()}..{j.index[-1].date()}", "months": len(mo), "k": round(k, 3),
            "vol_pct": round(100 * vol(j["o"]), 2), "correlation": round(float(j.corr().iloc[0, 1]), 3),
            "sharpe": [round(x, 3) for x in sh], "sharpe_diff_t": round(t_sh, 2), "sharpe_kept": round(kept, 3),
            "maxdd_pct": [round(100 * x, 2) for x in dd], "drawdown_shallower_by": round(shallower, 3),
            "tail_months": n, "tail_pct": [round(100 * x, 3) for x in tail], "tail_diff_t": round(t_tail, 2),
            "return_at_10pct_drawdown_pct": [round(100 * float(x.mean()) * TD * DD_TARGET / d, 2) for x, d in zip((j["o"], less), dd)],
            "lines": lines,
            "passes": {"margin": bool(zero and lines["drawdown"]["margin"]), "zero": bool(zero),
                       "error_bar": bool(zero and max(t_sh, t_tail) >= T_LINE)}}  # fmt: skip


def part2() -> dict:
    us = saved("2026-12-19_eda_inflation-state-insurance/results/us_daily.csv.gz")
    v0 = saved("2026-12-19_sandbox_credit-v0-book/results/book_daily.csv.gz").loc["2010":]  # fmt: skip
    pair = saved("2026-12-19_eda_commodity-trend-carry/results/daily.csv.gz")
    jobs = {"IDEA-104 M-119 on M-103": (us["h1_12_A"], us["plain"]), "IDEA-100 M-133 on M-070": (v0["B-V0"], v0["A"]),
            "IDEA-100 M-117 on M-070": (v0["B-HC"], v0["A"]), "IDEA-105 M-131 on M-130": (pair["BB_TC"], pair["BB_LO"])}  # fmt: skip
    out = {}
    for name, (o, b) in jobs.items():
        j = pd.concat([o, b], axis=1, keys=["o", "b"]).dropna()
        mid = j.index[len(j) // 2]
        out[name] = {"whole": overlay(j["o"], j["b"]), "first_half": overlay(j["o"][:mid], j["b"][:mid]),
                     "second_half": overlay(j["o"][mid:][1:], j["b"][mid:][1:])}  # fmt: skip
    return out


def main() -> None:
    books, parts = series()
    p1, _ = part1(books, parts)
    out = {"kind": "real saved series and formulas; nothing simulated or resampled", "drawdown_target": DD_TARGET,
           "part1": p1, "part2": part2()}  # fmt: skip
    OUT.write_text(json.dumps(out, indent=1, default=float) + "\n")
    print(json.dumps(out, default=float)[:200])


if __name__ == "__main__":
    main()
