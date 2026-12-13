"""How often the frozen book would pass, on made-up markets whose truth is known (G127, 2026-12-13). No market data.

Each path is 1969 to 1992 in weeks, with the 21 futures starting on their real first dates. Two things can pay: a steady
premium, and slow drifts a trend rule can follow. ``share`` scales both: 1 is the published size, 0 is a world in which
nothing pays. Every part of every return, the common part of commodities as well as one market's own, drifts by the same
amount relative to its volatility, so one market, a group and the whole basket trend equally well. The book's own code
(``book.py``, the file the real run uses) trades every path and its own judge reads it.

``--without`` takes one thing away from the full-size world: the stock, Treasury or commodity premium, or the drifts.
``--trend`` lets the trend sleeve trade fewer or more things than the frozen design, for the design's record.
``--estimate own`` keeps each sleeve's own variance and shrinks only the correlations, and ``--risk-shares N`` measures what
each sleeve really adds to the book's variance with both estimates (plan section 2, written after the freeze).

    PYTHONPATH=. python alpha_research/research/strategies/base_book_1970_1992/chances.py --paths 1000 --workers 8
"""

from __future__ import annotations

import argparse
import copy
import importlib.util
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Any, Dict, List, Tuple

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
SEED = 20261213
START, END = "1969-01-10", "1992-12-25"
# Yearly volatility and Sharpe ratio before costs of stocks, bonds and an equal-weight futures basket: Gorton & Rouwenhorst
# (2006), 1959-2004 (excess return 5.65%, 2.22% and 5.23% a year).
VOL = {"stocks": 0.149, "treasury": 0.085}
PREMIUM = {"stocks": 0.38, "treasury": 0.26}
BASKET_RETURN = 0.0523  # a year, the same for every futures market
STOCK_BOND = 0.3  # correlation of stocks and the Treasury; my round number
# Slow drift of every part of a return, in Sharpe units (one standard deviation), and how long it lasts. With these the
# trend rule earns 0.42 before costs on one market with an average premium; Hurst, Ooi & Pedersen (2017) report about 0.4
# for the average of their 67 markets, 1880-2016.
DRIFT, HALF_LIFE = 1.0, 26
TAIL = 6  # degrees of freedom of the weekly shocks
# Futures: first price in the file, contract changes a year before 1993 (names and dates only), volatility of its own part.
MARKETS = {
    "OJ": ("1969-12-02", 6, 0.23),
    "SOYOIL": ("1970-02-03", 8, 0.23),
    "SUGAR11": ("1970-02-16", 4, 0.23),
    "COTTON2": ("1970-03-10", 4, 0.23),
    "COCOA": ("1970-03-25", 5, 0.23),
    "OATIES": ("1970-04-03", 5, 0.23),
    "SOYMEAL": ("1970-05-05", 8, 0.23),
    "SILVER": ("1970-06-15", 5, 0.25),
    "PLAT": ("1970-06-30", 4, 0.15),
    "WHEAT_mini": ("1970-08-17", 2, 0.23),
    "CORN_mini": ("1970-08-18", 2, 0.23),
    "LIVECOW": ("1971-10-21", 2, 0.23),
    "LEANHOG": ("1974-07-22", 2, 0.23),
    "GOLD-mini": ("1975-01-29", 6, 0.08),
    "FEEDCOW": ("1977-02-01", 8, 0.23),
    "PALLAD": ("1977-06-01", 4, 0.20),
    "HEATOIL": ("1980-02-19", 12, 0.12),
    "SOYBEAN_mini": ("1981-08-03", 2, 0.23),
    "GASOILINE": ("1985-01-15", 12, 0.12),
    "RICE": ("1988-08-03", 6, 0.23),
    "GAS_US_mini": ("1990-05-23", 8, 0.30),
}
ALL_COMMODITIES = 0.06  # volatility of the part all futures share, and of the part a group shares (round numbers)
GROUP = {"farm": 0.10, "metal": 0.20, "energy": 0.25}
METALS, ENERGY = ("SILVER", "PLAT", "GOLD-mini", "PALLAD"), (
    "HEATOIL",
    "GASOILINE",
    "GAS_US_mini",
)
WITHOUT = ("stocks", "treasury", "commodities", "trend")


def _book() -> Any:
    spec = importlib.util.spec_from_file_location("g127_book", HERE / "book.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules["g127_book"] = mod
    spec.loader.exec_module(mod)
    return mod


B = _book()
FROZEN_COV = B._cov


def own_variances(x: np.ndarray) -> np.ndarray:
    """The frozen estimator on standardised columns: each keeps its own variance, only the correlations shrink."""
    x = np.asarray(x, dtype=float)
    x = x[np.isfinite(x).all(axis=1)]
    sd = x.std(axis=0)
    corr = FROZEN_COV((x - x.mean(axis=0)) / sd)
    d, s = np.sqrt(np.diag(corr)), sd * np.sqrt(B.WEEKS)
    return corr / np.outer(d, d) * np.outer(s, s)


ESTIMATES = {"frozen": FROZEN_COV, "own": own_variances}


def group_of(name: str) -> str:
    return "metal" if name in METALS else "energy" if name in ENERGY else "farm"


def world(rng: np.random.Generator, share: float, without: str = "") -> Any:
    """One made-up history as :class:`book.Weekly`."""
    index = pd.date_range(START, END, freq="W-FRI")
    n, dt, names = len(index), 1.0 / B.WEEKS, list(MARKETS)
    k = 2 + 1 + len(GROUP) + len(names)
    phi = 0.5 ** (1.0 / HALF_LIFE)
    e = rng.standard_normal((n, k)) * np.sqrt(1 - phi**2)
    g = np.empty((n, k))
    g[0] = rng.standard_normal(k)
    for s in range(1, n):
        g[s] = phi * g[s - 1] + e[s]
    shocks = (
        rng.standard_normal((n, k))
        * np.sqrt((TAIL - 2) / rng.chisquare(TAIL, n))[:, None]
    )
    pays = {w: share * (w != without) for w in WITHOUT}
    part = pays["trend"] * DRIFT * g * dt + shocks * np.sqrt(dt)
    bond = STOCK_BOND * part[:, 0] + np.sqrt(1 - STOCK_BOND**2) * part[:, 1]
    assets = pd.DataFrame({"stocks": part[:, 0], "treasury": bond}, index)
    for c in ("stocks", "treasury"):
        assets[c] = VOL[c] * (assets[c] + pays[c] * PREMIUM[c] * dt)
    column = {name: 3 + i for i, name in enumerate(GROUP)}
    markets, rolls = {}, {}
    for i, (m, (first, changes, own)) in enumerate(MARKETS.items()):
        kind = group_of(m)
        r = (
            ALL_COMMODITIES * part[:, 2]
            + GROUP[kind] * part[:, column[kind]]
            + own * part[:, 3 + len(GROUP) + i]
            + pays["commodities"] * BASKET_RETURN * dt
        )
        before = index <= pd.Timestamp(first) + pd.Timedelta(days=6)
        markets[m] = np.where(before, np.nan, r)
        rolls[m] = (
            (np.arange(n) + 3 * i) % max(1, round(B.WEEKS / changes)) == 0
        ).astype(float)
    frame = pd.DataFrame(markets, index)
    return B.Weekly(assets, frame, frame.notna(), pd.DataFrame(rolls, index))


def design_with(trend: str) -> Dict[str, Any]:
    """The frozen design, or the same with the trend on three classes or on every market."""
    design = copy.deepcopy(B.load_design())
    if trend == "three":
        design["trend"]["trades"] = ["stocks", "treasury", "basket"]
    if trend == "every":
        design["instruments"]["basket"]["parts"] = {m: [m] for m in MARKETS}
        design["trend"]["trades"] = ["stocks", "treasury", *MARKETS]
    return design


def one(args: Tuple[int, float, str, str, str]) -> Dict[str, Any]:
    path, share, without, trend, estimate = args
    B._cov = ESTIMATES[estimate]
    design = design_with(trend)
    run = B.run_book(world(np.random.default_rng([SEED, path]), share, without), design)
    nets = {m: h.net for m, h in run["book"].items()}
    mix = run["equal_weight"].net
    out: Dict[str, Any] = {}
    for tier in ("documented", "novel"):
        for n in (1, 29):
            j = B.judge(
                nets, run["stocks"], mix, n_trials=n, tier=tier, rules=design["judge"]
            )
            ok = {k: c["ok"] for k, c in j["checks"].items()}
            out[f"pass_{tier}_{n}"] = j["verdict"] == "PASS"
            out[f"luck_{tier}_{n}"] = ok["psr"] and ok["dsr"] and ok["weeks"]
            if (tier, n) == ("documented", 1):
                out.update({f"ok_{k}": v for k, v in ok.items()})
                out["alpha_t"] = j["checks"]["alpha_t"]["value"]
                out["weeks"] = j["weeks"]
    x, t = run["book"][1.0], run["targets"]
    out.update(
        sharpe=B.sharpe(x.net),
        sharpe_before_costs=B.sharpe(x.gross),
        sharpe_costs_of_the_time=B.sharpe(run["of_the_time"].net),
        sharpe_sixty_forty=B.sharpe(run["sixty_forty"].net),
        sharpe_equal_weight=B.sharpe(mix),
        volatility=float(x.net.std() * np.sqrt(B.WEEKS)),
        max_drawdown=B.max_drawdown(x.net),
        turnover=float(x.turnover.mean() * B.WEEKS),
        rolled=float(x.rolled.mean() * B.WEEKS),
    )
    for s in B.SLEEVES:
        out[f"sleeve_{s}"] = B.sharpe(t.sleeves[s].reindex(x.net.index))
    return out


def risk_added(args: Tuple[int, str]) -> Dict[str, float]:
    """Full-size world: each sleeve's share of the variance the book really had, and its volatility, estimated and seen."""
    path, estimate = args
    B._cov = ESTIMATES[estimate]
    targets = B.build_targets(
        world(np.random.default_rng([SEED, path]), 1.0), design_with("six")
    )
    x, r = targets.sleeve_weights, targets.sleeves
    part = (x.reindex(r.index).ffill().shift(2) * r).dropna()
    total = part.sum(axis=1)
    pasts = [r.loc[:t].tail(52).dropna().to_numpy() for t in x.index[::3]]
    said = np.mean([np.sqrt(np.diag(B._cov(p))) for p in pasts], axis=0)
    seen = np.mean([p.std(axis=0) * np.sqrt(B.WEEKS) for p in pasts], axis=0)
    out = {f"share_{s}": part[s].cov(total) / total.var() for s in B.SLEEVES}
    out.update({f"estimated_{s}": said[i] for i, s in enumerate(B.SLEEVES)})
    out.update({f"volatility_{s}": seen[i] for i, s in enumerate(B.SLEEVES)})
    return out


def alike(path: int) -> float:
    """Full-size world: correlation of the weekly net returns of the book sized with one estimate and with the other."""
    nets = []
    for cov in ESTIMATES.values():
        B._cov = cov
        history = world(np.random.default_rng([SEED, path]), 1.0)
        nets.append(B.run_book(history, design_with("six"))["book"][1.0].net)
    return float(nets[0].corr(nets[1]))


def sweep(
    share: float,
    without: str,
    trend: str,
    estimate: str,
    paths: int,
    pool: ProcessPoolExecutor,
) -> Dict[str, float]:
    jobs = [(p, share, without, trend, estimate) for p in range(paths)]
    table = pd.DataFrame(pool.map(one, jobs, chunksize=8)).astype(float)
    out = table.mean().round(4).to_dict()
    out["sharpe_5_95"] = [
        round(float(q), 3) for q in table["sharpe"].quantile([0.05, 0.95])
    ]
    out["paths"] = paths
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--paths", type=int, default=1000)
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--shares", type=float, nargs="*", default=[0.0, 0.5, 0.75, 1.0])
    ap.add_argument("--without", nargs="*", default=[], choices=WITHOUT)
    ap.add_argument(
        "--trend", nargs="*", default=["six"], choices=("three", "six", "every")
    )
    ap.add_argument("--estimate", default="frozen", choices=tuple(ESTIMATES))
    ap.add_argument("--risk-shares", type=int, default=0, metavar="HISTORIES")
    ap.add_argument("--out", type=Path, default=HERE / "chances.json")
    a = ap.parse_args()
    e, tag = a.estimate, "" if a.estimate == "frozen" else ", own variances"
    cases: List[Tuple[str, Tuple[float, str, str, str]]] = [
        (f"share {s:g}{tag}", (s, "", "six", e)) for s in a.shares
    ]
    cases += [(f"share 1 without {w}{tag}", (1.0, w, "six", e)) for w in a.without]
    cases += [
        (f"share 1, trend trades {t}{tag}", (1.0, "", t, e))
        for t in a.trend
        if t != "six"
    ]
    done = json.loads(a.out.read_text()) if a.out.exists() else {}
    with ProcessPoolExecutor(a.workers) as pool:
        for kind in ESTIMATES if a.risk_shares else ():
            jobs = [(p, kind) for p in range(a.risk_shares)]
            mean = pd.DataFrame(pool.map(risk_added, jobs, chunksize=4)).mean()
            done[f"risk by sleeve, {kind}"] = {
                **mean.round(4).to_dict(),
                "paths": a.risk_shares,
            }
            a.out.write_text(json.dumps(done, indent=1) + "\n")
            print(
                kind,
                {s: done[f"risk by sleeve, {kind}"][f"share_{s}"] for s in B.SLEEVES},
            )
        if a.risk_shares:
            same = list(pool.map(alike, range(a.risk_shares)))
            done["frozen against own, correlation of weekly net returns"] = {
                "mean": round(float(np.mean(same)), 4),
                "lowest": round(min(same), 4),
                "paths": a.risk_shares,
            }
            a.out.write_text(json.dumps(done, indent=1) + "\n")
        for name, case in cases:
            done[name] = sweep(*case, a.paths, pool)
            a.out.write_text(json.dumps(done, indent=1) + "\n")
            row = done[name]
            keys = ("pass_documented_1", "pass_documented_29", "pass_novel_1")
            print(name, {k: row[k] for k in (*keys, "sharpe", "alpha_t")}, flush=True)


if __name__ == "__main__":
    main()
