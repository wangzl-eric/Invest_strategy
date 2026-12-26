# 2026-12-12: created by researcher ml-lit-basis (lead goal G101, theme base-book, DX107). Re-read of two recorded
# review runs of rp_trend_book_v1 (pool runs d8cba4eb = spec v1, gross 1.5; cc1feaca = spec v2, gross 1.0).
# No new trial: it reads the saved daily returns of those runs and the lake's SPY, IEF and DTB3 for the same dates.
# 2026-12-12: G101 follow-up: the recorded walk-forward split, and the Sharpe-difference test behind the owner note.
# 2026-12-13: the 60/40 and SPY bear the book's costs, SPY buy and hold beside the 60/40, one chart per common scale
#   (10% max drawdown, 10% volatility) with axes in words, the assumptions and where each number comes from.
"""Re-read of a recorded run: rp_trend_book_v1 against 60/40 and SPY on the owner's four measures (DX107/DX108).

    PYTHONPATH=. python alpha_research/research/strategies/base_book_v1/reread/reread_rp_trend_book.py \
        --runs-dir <data/backtest_runs of the main checkout>

Writes reread.json, reread.md and the two charts beside this file. Every number is a re-read of a recorded run.
"""

from __future__ import annotations

import argparse
import json
import textwrap
from pathlib import Path
from typing import Dict

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
RUNS = {"d8cba4eb": "spec v1 (gross 1.5)", "cc1feaca": "spec v2 (gross 1.0)"}
TD = 252
DD_LINES = {
    "0%": 0.10,
    "20%": 0.08,
    "33%": 0.067,
}  # owner's 10% max drawdown (DX108) with margins 0, 20, 33%
CRASH_DEPTH = -0.10
LINE = "maxdd_0.100_margin_0%"  # the owner's line, no margin
VOL = 0.10  # the common volatility
NAV, SLIPPAGE_BPS = 100_000.0, 5.0  # as the recorded runs were charged


def max_dd(r: pd.Series) -> float:
    eq = (1 + r).cumprod()
    return float((eq / eq.cummax() - 1).min())


def stats(r: pd.Series, rf: pd.Series, spy: pd.Series) -> dict:
    ex = r - rf
    eq = (1 + r).cumprod()
    years = len(r) / TD
    cagr = float(eq.iloc[-1] ** (1 / years) - 1)
    mdd = max_dd(r)
    m = (1 + r).groupby(r.index.to_period("M")).prod() - 1
    sx = spy - rf
    beta = float(np.cov(ex, sx)[0, 1] / np.var(sx, ddof=1))
    return {
        "vol": float(r.std() * np.sqrt(TD)),
        "sharpe": float(ex.mean() / ex.std() * np.sqrt(TD)),
        "excess_return_ann": float(ex.mean() * TD),
        "cagr": cagr,
        "max_drawdown": mdd,
        "calmar": float(cagr / abs(mdd)) if mdd < 0 else None,
        "calmar_excess": float(ex.mean() * TD / abs(mdd)) if mdd < 0 else None,
        "skew_daily": float(ex.skew()),
        "skew_monthly": float(m.skew()),
        "worst_month": float(m.min()),
        "spy_beta": beta,
    }


def scaled(r: pd.Series, rf: pd.Series, k: float) -> pd.Series:
    """Excess return scaled by k, financed (or parked) at the cash rate: rf + k (r - rf)."""
    return rf + k * (r - rf)


STREAMS = ("book", "sixty_forty", "spy")


def at_scale(r: pd.Series, rf: pd.Series, spy: pd.Series, k: float) -> dict:
    st = stats(scaled(r, rf, k), rf, spy)
    keep = ("vol", "excess_return_ann", "cagr", "max_drawdown", "calmar_excess")
    return {"k": k, **{name: st[name] for name in keep}}


def scale_for(r: pd.Series, rf: pd.Series, target: float) -> float:
    lo, hi = 0.01, 20.0
    for _ in range(80):
        mid = (lo + hi) / 2
        if abs(max_dd(scaled(r, rf, mid))) > target:
            hi = mid
        else:
            lo = mid
    return lo


def catalogue(tr: pd.Series, depth: float = CRASH_DEPTH) -> list:
    rows, peak_d, peak_v, trough_d, trough_v, in_dd = (
        [],
        tr.index[0],
        tr.iloc[0],
        None,
        None,
        False,
    )
    for d, v in tr.items():
        if v >= peak_v:
            if in_dd:
                rows.append((peak_d, trough_d, trough_v / peak_v - 1))
            peak_d, peak_v, in_dd, trough_d, trough_v = d, v, False, None, None
        else:
            if not in_dd or v < trough_v:
                trough_d, trough_v = d, v
            in_dd = True
    if in_dd:
        rows.append((peak_d, trough_d, trough_v / peak_v - 1))
    return [r for r in rows if r[2] <= depth]


BOOT_PATHS, BOOT_BLOCK, BOOT_SEED, BOOT_VOL = 10_000, 63, 20261212, 0.03
LEVELS = (0.50, 0.80, 0.95)


def _maxdd_paths(paths: np.ndarray) -> np.ndarray:
    """Max drawdown (positive) of each row of simple returns."""
    eq = np.cumprod(1.0 + paths, axis=1)
    return 1.0 - (eq / np.maximum.accumulate(eq, axis=1)).min(axis=1)


def _sb_index(rng: np.random.Generator, m: int, n: int) -> np.ndarray:
    """m stationary-bootstrap paths of n dates: blocks of geometric length, mean BOOT_BLOCK."""
    idx = np.empty((m, n), dtype=np.int64)
    idx[:, 0] = rng.integers(0, n, m)
    new = rng.random((m, n)) < 1.0 / BOOT_BLOCK
    jump = rng.integers(0, n, (m, n))
    for t in range(1, n):
        idx[:, t] = np.where(new[:, t], jump[:, t], (idx[:, t - 1] + 1) % n)
    return idx


def stationary_bootstrap_rho(
    r: pd.Series, rf: pd.Series, seed: int = BOOT_SEED
) -> dict:
    """Max drawdown / vol of rf + k (r - rf) at a 3% vol, on stationary-bootstrap paths.

    Politis-Romano (1994) stationary bootstrap: blocks of geometric length, mean
    BOOT_BLOCK sessions, dates resampled jointly for the book and the cash rate; each
    path has the history's length. rho = max drawdown / annual vol; the target vol that
    holds the q-quantile drawdown to 10% is 0.10 / rho_q.
    """
    ex = (r - rf).values
    cash = rf.values
    n = len(ex)
    k = BOOT_VOL / (ex.std() * np.sqrt(TD))
    rng = np.random.default_rng(seed)
    rhos = []
    for _ in range(BOOT_PATHS // 500):
        idx = _sb_index(rng, 500, n)
        paths = cash[idx] + k * ex[idx]
        rhos.append(_maxdd_paths(paths) / BOOT_VOL)
    rho = np.concatenate(rhos)
    hist = abs(max_dd(rf + k * (r - rf))) / BOOT_VOL
    out = {
        "rho_hist": float(hist),
        "paths": BOOT_PATHS,
        "mean_block": BOOT_BLOCK,
        "seed": seed,
    }
    for q in LEVELS:
        rq = float(np.quantile(rho, q))
        out[f"rho_q{int(q * 100)}"] = rq
        out[f"target_vol_q{int(q * 100)}"] = 0.10 / rq
        out[f"margin_q{int(q * 100)}"] = 1.0 - hist / rq
    return out


def gaussian_rho(sharpe: float, n: int, seed: int = BOOT_SEED) -> dict:
    """The same ratio for i.i.d. normal daily returns at a given annual Sharpe (no fat tails)."""
    rng = np.random.default_rng(seed)
    sd = BOOT_VOL / np.sqrt(TD)
    rhos = []
    for _ in range(BOOT_PATHS // 1000):
        paths = rng.normal(sharpe * BOOT_VOL / TD, sd, (1000, n))
        rhos.append(_maxdd_paths(paths) / BOOT_VOL)
    rho = np.concatenate(rhos)
    return {f"rho_q{int(q * 100)}": float(np.quantile(rho, q)) for q in LEVELS}


def _memmel(x1: np.ndarray, x2: np.ndarray, per_year: int) -> dict:
    """Memmel (2003): Jobson-Korkie test of a Sharpe difference with the corrected variance."""
    n = len(x1)
    s1, s2 = x1.mean() / x1.std(ddof=1), x2.mean() / x2.std(ddof=1)
    rho = float(np.corrcoef(x1, x2)[0, 1])
    var = (2 - 2 * rho + 0.5 * (s1**2 + s2**2 - 2 * s1 * s2 * rho**2)) / n
    se = float(np.sqrt(var * per_year))
    diff = float((s1 - s2) * np.sqrt(per_year))
    return {"diff": diff, "se": se, "t": diff / se, "corr": rho, "n": n}


def sharpe_difference(
    r1: pd.Series, r2: pd.Series, rf: pd.Series, seed: int = BOOT_SEED
) -> dict:
    """Annual Sharpe of r1 minus r2 (excess of cash), with three standard errors.

    Memmel (2003) on daily and on monthly excess returns (normal returns assumed), and the
    spread of the difference over stationary-bootstrap paths that draw the same dates for
    both books, which keeps fat tails, serial dependence and the books' co-movement.
    """
    x1, x2 = (r1 - rf).values, (r2 - rf).values

    def monthly(s: pd.Series) -> pd.Series:
        return (1 + s).groupby(s.index.to_period("M")).prod() - 1

    m1, m2, mf = monthly(r1), monthly(r2), monthly(rf)
    out = {
        "daily_memmel": _memmel(x1, x2, TD),
        "monthly_memmel": _memmel((m1 - mf).values, (m2 - mf).values, 12),
    }
    rng = np.random.default_rng(seed)
    diffs = []
    for _ in range(BOOT_PATHS // 500):
        idx = _sb_index(rng, 500, len(x1))
        a, c = x1[idx], x2[idx]
        sa = a.mean(axis=1) / a.std(axis=1, ddof=1)
        sc = c.mean(axis=1) / c.std(axis=1, ddof=1)
        diffs.append((sa - sc) * np.sqrt(TD))
    d = np.concatenate(diffs)
    out["bootstrap"] = {
        "se": float(d.std(ddof=1)),
        "paths": BOOT_PATHS,
        "mean_block": BOOT_BLOCK,
        "seed": seed,
    }
    return out


def charge(trades: pd.DataFrame, prices: pd.DataFrame) -> pd.Series:
    """What the recorded book's cost model takes from a book that makes these trades."""
    from alpha_research.backtests.costs.ibkr import ibkr_cost

    model = ibkr_cost("ibkr_tiered", nav=NAV, slippage_bps=SLIPPAGE_BPS)
    return model(trades, prices)


def load_series(runs_dir: Path, run: str) -> Dict[str, pd.Series]:
    """The run's saved daily returns, cash, and both benchmarks with and without the book's costs.

    60/40: reset at each month's first session, so a month's trade is only what the month before
    drifted away from 60/40. SPY buy and hold: one purchase on the first day.
    """
    from knowledge.shared.eda.data import load_etf_panel, load_fred

    ret = load_etf_panel(["SPY", "IEF"], clock="2025-09-30")["ret"]
    fred = load_fred(["DTB3"], clock="2025-09-30")
    book = pd.read_parquet(runs_dir / run / "daily_returns.parquet")["returns"]
    idx = book.index.intersection(ret.dropna().index)
    legs = ret.loc[idx, ["SPY", "IEF"]]
    target = pd.Series({"SPY": 0.6, "IEF": 0.4})
    parts, trades, held = [], {}, pd.Series(0.0, index=target.index)
    for _, g in legs.groupby(idx.to_period("M")):
        value = ((1 + g).cumprod() * target).sum(axis=1)
        parts.append(value / value.shift(1).fillna(1.0) - 1)
        trades[g.index[0]] = (target - held).abs()
        grown = target * (1 + g).prod()
        held = grown / grown.sum()
    prices = pd.read_parquet(runs_dir / run / "stages/01_data/prices.parquet")
    first = pd.DataFrame({"SPY": [1.0]}, index=idx[:1])
    cost = charge(pd.DataFrame(trades).T, prices[["SPY", "IEF"]])
    cost_spy = charge(first, prices[["SPY"]])
    gross = pd.concat(parts)
    cash = fred["DTB3"].reindex(ret.index, method="ffill") / 100 / TD
    return {
        "book": book.loc[idx],
        "cash": cash.reindex(idx).fillna(0.0),
        "spy_gross": legs["SPY"],
        "spy": legs["SPY"] - cost_spy.reindex(idx).fillna(0.0),
        "sixty_forty_gross": gross,
        "sixty_forty": gross - cost.reindex(idx).fillna(0.0),
    }


def main(runs_dir: Path) -> dict:
    out = {"label": "re-read of a recorded run", "runs": {}}
    for run, desc in RUNS.items():
        s = load_series(runs_dir, run)
        book, rf, b6040, idx = s["book"], s["cash"], s["sixty_forty"], s["book"].index
        spy = s["spy_gross"]  # the market itself: betas and crash legs
        bk = stats(book, rf, spy)
        beta_hold = rf + bk["spy_beta"] * (spy - rf)
        res = {
            "description": desc,
            "window": [str(idx[0].date()), str(idx[-1].date())],
            "sessions": int(len(idx)),
            "book": bk,
            "sixty_forty": stats(b6040, rf, spy),
            "sixty_forty_no_costs": stats(s["sixty_forty_gross"], rf, spy),
            "sixty_forty_cost_bps_a_year": float(
                (s["sixty_forty_gross"] - b6040).mean() * TD * 1e4
            ),
            "spy": stats(s["spy"], rf, spy),
            "spy_hold_at_book_beta": stats(beta_hold, rf, spy),
            "scale_to_drawdown": {},
            "crash_legs": [],
        }
        weights = pd.read_parquet(
            runs_dir / run / "stages/05_portfolio/effective_weights.parquet"
        ).loc[idx[0] : idx[-1]]
        invested = (
            weights.drop(columns=["SGOV", "BIL"], errors="ignore").abs().sum(axis=1)
        )
        res["invested"] = {  # share of the capital outside T-bills
            "mean": float(invested.mean()),
            "max": float(invested.max()),
        }
        for name, line in DD_LINES.items():
            row = {}
            for label in STREAMS:
                row[label] = at_scale(s[label], rf, spy, scale_for(s[label], rf, line))
            row["cash_cagr"] = float((1 + rf).prod() ** (TD / len(rf)) - 1)
            res["scale_to_drawdown"][f"maxdd_{line:.3f}_margin_{name}"] = row
        res["at_common_volatility"] = {
            label: at_scale(s[label], rf, spy, VOL / stats(s[label], rf, spy)["vol"])
            for label in STREAMS
        }
        kv = res["sixty_forty"]["vol"] / bk["vol"]
        vm = stats(scaled(book, rf, kv), rf, spy)
        res["book_at_6040_vol"] = {
            "k": kv,
            **{
                x: vm[x]
                for x in ("vol", "excess_return_ann", "max_drawdown", "calmar_excess")
            },
        }
        on_scale = {
            "as_run": {lab: s[lab] for lab in STREAMS},
            "at_max_drawdown": {
                lab: scaled(s[lab], rf, res["scale_to_drawdown"][LINE][lab]["k"])
                for lab in STREAMS
            },
            "at_volatility": {
                lab: scaled(s[lab], rf, res["at_common_volatility"][lab]["k"])
                for lab in STREAMS
            },
        }
        res["bootstrap"] = {
            "book": stationary_bootstrap_rho(book, rf),
            "sixty_forty": stationary_bootstrap_rho(b6040, rf),
        }
        tr = (1 + spy).cumprod()
        for p, t, depth in catalogue(tr):
            w = slice(p + pd.Timedelta(days=1), t)
            res["crash_legs"].append(
                {
                    "spy_peak": str(p.date()),
                    "spy_trough": str(t.date()),
                    "spy": float(depth),
                    **{
                        scale: {
                            lab: float((1 + r.loc[w]).prod() - 1)
                            for lab, r in streams.items()
                        }
                        for scale, streams in on_scale.items()
                    },
                }
            )
        mb = (1 + b6040).groupby(b6040.index.to_period("M")).prod() - 1
        bb = (1 + book).groupby(book.index.to_period("M")).prod() - 1
        worst = mb.nsmallest(int(round(len(mb) * 0.10)))
        res["sixty_forty_worst_decile_months"] = {
            "n": int(len(worst)),
            "sixty_forty_mean": float(worst.mean()),
            "book_mean": float(bb.reindex(worst.index).mean()),
        }
        res["sharpe_difference_vs_6040"] = sharpe_difference(book, b6040, rf)
        sb_path = runs_dir / run / "stats_battery.json"
        if sb_path.exists():
            battery = json.loads(sb_path.read_text())
            segs = battery.get("walkforward_segments") or []
            res["walkforward"] = {
                "method": battery.get("walkforward_method"),
                "oos_start": battery.get("walkforward_oos_start"),
                "oos_end": battery.get("walkforward_oos_end"),
                "oos_sharpe_mean": battery.get("walkforward_oos_sharpe_mean"),
                "segment_sharpes": [float(x["sharpe"]) for x in segs],
                "first_train_days": int(segs[0]["train_days"]) if segs else None,
            }
            # the same split read on both books as recorded (display): before and inside the out-of-sample span
            oos = slice(
                pd.Timestamp(battery["walkforward_oos_start"]),
                pd.Timestamp(battery["walkforward_oos_end"]),
            )
            pre = slice(
                None,
                pd.Timestamp(battery["walkforward_oos_start"]) - pd.Timedelta(days=1),
            )
            for part, sl in (("first_train_block", pre), ("out_of_sample", oos)):
                res["walkforward"][part] = {
                    lab: {
                        x: stats(ser.loc[sl], rf.loc[sl], spy.loc[sl])[x]
                        for x in ("sharpe", "vol", "excess_return_ann", "max_drawdown")
                    }
                    for lab, ser in (("book", book), ("sixty_forty", b6040))
                }
        out["runs"][run] = res
    n = max(r["sessions"] for r in out["runs"].values())
    out["gaussian_reference"] = {
        f"sharpe_{sr}": gaussian_rho(sr, n) for sr in (0.3, 0.5, 0.7, 1.0)
    }
    (HERE / "reread.json").write_text(json.dumps(out, indent=1) + "\n")
    return out


def _pct(x, d=1):
    return "—" if x is None else f"{100 * x:.{d}f}%"


def _gauss_at(o: dict, sharpe: float) -> float:
    """Gaussian rho_q95 at a Sharpe, linear between the simulated grid points."""
    grid = sorted(
        (float(k.split("_")[1]), v["rho_q95"])
        for k, v in o["gaussian_reference"].items()
    )
    xs, ys = [g[0] for g in grid], [g[1] for g in grid]
    return float(np.interp(sharpe, xs, ys))


NAMES = {"book": "recorded book", "sixty_forty": "60/40", "spy": "SPY buy and hold"}
COLORS = {"book": "#2a78d6", "sixty_forty": "#eb6834", "spy": "#1baf7a"}
SCALES = {
    "maxdd10": ("at_max_drawdown", "at a 10% maximum drawdown, the owner's line"),
    "vol10": ("at_volatility", "at 10% volatility a year"),
}
LEGS = {"2007-10": "2007-09", "2020-02": "February and March 2020", "2022-01": "2022"}


def at(a: dict, scale: str) -> dict:
    """The streams' numbers on one of the two common scales."""
    return (
        a["scale_to_drawdown"][LINE]
        if scale == "maxdd10"
        else a["at_common_volatility"]
    )


def assumptions(a: dict) -> str:
    plain, costed = a["sixty_forty_no_costs"]["sharpe"], a["sixty_forty"]["sharpe"]
    return (
        "The book is net of IBKR Tiered commissions and 5 bp slippage on every trade: whole shares on "
        "USD 100,000, rebalanced monthly on data up to the close, filled at the next open. The 60/40 (SPY "
        "60, IEF 40, reset at each month's first session) and SPY (bought once and held) are total returns "
        f"and bear the same costs. That takes {a['sixty_forty_cost_bps_a_year']:.1f} bp a year from the "
        f"60/40 and moves its Sharpe from {plain:.3f} to {costed:.3f}. Cash earns the 3-month Treasury bill."
    )


def scale_table(a: dict, scale: str) -> list:
    x, block = at(a, scale), SCALES[scale][0]
    rows = [
        ("return over cash times", lambda k: f"{x[k]['k']:.2f}"),
        ("volatility", lambda k: _pct(x[k]["vol"])),
        ("return over cash, a year", lambda k: _pct(x[k]["excess_return_ann"], 2)),
        ("total return, a year", lambda k: _pct(x[k]["cagr"], 2)),
        ("max drawdown", lambda k: _pct(x[k]["max_drawdown"])),
        ("return over cash / max drawdown", lambda k: f"{x[k]['calmar_excess']:.2f}"),
    ]
    L = [
        "| | " + " | ".join(NAMES[k] for k in STREAMS) + " |",
        "|---|---|---|---|",
        *(
            f"| {name} | " + " | ".join(f(k) for k in STREAMS) + " |"
            for name, f in rows
        ),
    ]
    for month, name in LEGS.items():
        leg = next(c for c in a["crash_legs"] if c["spy_peak"].startswith(month))
        L.append(
            f"| SPY's fall of {name} | "
            + " | ".join(f"{100 * leg[block][k]:+.1f}%" for k in STREAMS)
            + " |"
        )
    return L


def render(o: dict) -> str:
    """reread.md: every number a re-read of a recorded run."""
    runs = o["runs"]
    a, b = runs["d8cba4eb"], runs["cc1feaca"]
    sixty, spy = a["sixty_forty"], a["spy"]
    dd, inv = at(a, "maxdd10"), a["invested"]
    kd, kv = dd["book"]["k"], at(a, "vol10")["book"]["k"]
    sd = a["sharpe_difference_vs_6040"]
    dm, mm, bs = sd["daily_memmel"], sd["monthly_memmel"], sd["bootstrap"]
    leg = {
        m: next(c for c in a["crash_legs"] if c["spy_peak"].startswith(m)) for m in LEGS
    }
    gfc, y22 = leg["2007-10"]["at_max_drawdown"], leg["2022-01"]["at_max_drawdown"]
    L = [
        "<!-- generated by reread_rp_trend_book.py from reread.json: edit the script, not this file -->",
        "# The recorded base book against a 60/40 and SPY",
        "",
        "**A re-read of an old run. No new backtest, no trial.** The book is `rp_trend_book_v1`, run on "
        "2026-11-04. Its successor `base_book_v1` has not been run.",
        "",
        "## In short",
        "",
        f"Scaled to the owner's 10% maximum drawdown, the old book earned {_pct(dd['book']['excess_return_ann'], 2)} a year "
        f"over cash, the 60/40 {_pct(dd['sixty_forty']['excess_return_ann'], 2)} and SPY "
        f"{_pct(dd['spy']['excess_return_ann'], 2)}. Its Sharpe is {a['book']['sharpe']:.2f}, against {sixty['sharpe']:.2f} "
        f"for the 60/40 and {spy['sharpe']:.2f} for SPY. Twenty years cannot rank them: luck alone moves the "
        f"gap between the first two by about {dm['se']:.2f}.",
        "",
        "What the book did better is when it lost. On the same scale it made "
        f"{_pct(gfc['book'])} in SPY's fall of 2007-09, when the 60/40 lost {_pct(-gfc['sixty_forty'])}, and lost "
        f"{_pct(-y22['book'])} in 2022 against {_pct(-y22['sixty_forty'])}. Its own worst loss came in eight sessions of "
        "March 2020, from bonds that fell together.",
        "",
        "| what | kind | made on | data to |",
        "|---|---|---|---|",
        "| the book: `rp_trend_book_v1`, runs `d8cba4eb` (up to 1.5 times its capital, the one shown) and `cc1feaca` "
        "(up to 1.0) | re-read of saved daily returns, no new backtest | runs 2026-11-04, re-read 2026-12-13 | "
        f"{a['window'][1]} |",
        "| 60/40, SPY and cash over the same days | computed from the lake's prices and the 3-month bill | 2026-12-13 "
        f"| {a['window'][1]} |",
        "| `base_book_v1` | design only, not run | not run | not run |",
        "",
        f"**Assumptions behind every number and chart.** {assumptions(a)}",
        "",
        "## 1. How the book works",
        "",
        "Five sleeves (stocks, Treasuries, TIPS, credit with EM debt, commodities) hold 18 ETFs.",
        "",
        "- **Inside a sleeve**, each ETF's weight is one over its volatility: $w_i \\propto 1/\\sigma_i$, with "
        "$\\sigma_i$ from the last 63 sessions. A calm ETF gets more money, so each brings the same risk.",
        "- **Across sleeves**, weights aim at the same share of the book's risk per sleeve, measured on 252 sessions. "
        "The 25% cap per ETF acts after that step, so the real shares are not equal. In the same five sleeves without "
        "the trend gate and the other switches (M-020) they are stocks 30%, credit 25%, commodities 22%, inflation "
        "bonds 14%, Treasuries 9%.",
        "- **Size.** The target is 10% volatility, with at most 1.5 times the money invested and 25% in one ETF. The "
        "1.5 limit binds.",
        "- **Trend gate.** Each ETF's weight is then multiplied by $\\mathrm{clip}(z_i, 0, 2)/2$, where $z_i$ averages "
        "moving-average and breakout signals over 8 to 320 sessions. A falling ETF goes to zero and its money to "
        f"T-bills. On average {_pct(inv['mean'], 0)} of the capital was invested, at most {_pct(inv['max'], 0)}, which is "
        f"why the book ran at {_pct(a['book']['vol'])} volatility instead of 10%.",
        "",
        "## 2. Same max drawdown: 10%, the owner's line",
        "",
        "Each stream's return over cash is multiplied by one number for the whole history, chosen so that its deepest "
        f"fall is 10%. For the book that is {kd:.2f} times: {kd * inv['mean']:.1f} times its capital on average and "
        f"{kd * inv['max']:.1f} at the peak, about its own limit of 1.5. This compares them after the fact; it is not a "
        "sizing.",
        "",
        "![growth and drawdown at a 10% max drawdown](reread_maxdd10.png)",
        "",
        *scale_table(a, "maxdd10"),
        "",
        "## 3. Same volatility: 10% a year",
        "",
        f"The book needs {kv:.1f} times its recorded size for this: {kv * inv['mean']:.1f} times its capital on average and "
        f"{kv * inv['max']:.1f} at the peak, far over its own limit of 1.5. The chart shows the shape of the losses at "
        "equal everyday risk; it is not a book anyone could hold.",
        "",
        "![growth and drawdown at 10% volatility](reread_vol10.png)",
        "",
        *scale_table(a, "vol10"),
        "",
        "## 4. As run, not scaled",
        "",
        "| | book, up to 1.5x | book, up to 1.0x | 60/40 | SPY buy and hold |",
        "|---|---|---|---|---|",
    ]
    rows = [
        ("volatility", "vol", _pct),
        ("Sharpe, over cash", "sharpe", lambda x: f"{x:.2f}"),
        ("return over cash, a year", "excess_return_ann", _pct),
        ("total return, a year", "cagr", _pct),
        ("max drawdown", "max_drawdown", _pct),
        ("total return / max drawdown (Calmar)", "calmar", lambda x: f"{x:.2f}"),
        ("return over cash / max drawdown", "calmar_excess", lambda x: f"{x:.2f}"),
        ("skew, daily", "skew_daily", lambda x: f"{x:+.2f}"),
        ("skew, monthly", "skew_monthly", lambda x: f"{x:+.2f}"),
        ("worst month", "worst_month", _pct),
        ("SPY beta (daily, over cash)", "spy_beta", lambda x: f"{x:.2f}"),
    ]
    for name, key, f in rows:
        cells = (f(x[key]) for x in (a["book"], b["book"], sixty, spy))
        L.append(f"| {name} | " + " | ".join(cells) + " |")
    vm = a["book_at_6040_vol"]
    L += [
        "",
        f"The book at the 60/40's volatility ({vm['k']:.2f} times its return over cash): {_pct(vm['excess_return_ann'])} a "
        f"year over cash, max drawdown {_pct(vm['max_drawdown'])}. The 60/40: {_pct(sixty['excess_return_ann'])} and "
        f"{_pct(sixty['max_drawdown'])}.",
        "",
        "## 5. Can twenty years rank the two?",
        "",
        f"No. The book's Sharpe is {-dm['diff']:.2f} below the 60/40's, and the standard error of that gap, the usual size "
        f"of luck in it, is {dm['se']:.2f}: t {dm['t']:+.2f}. A gap would have to be about {2 * dm['se']:.2f} to show.",
        "",
        "| how the standard error is measured | standard error | t |",
        "|---|---|---|",
        f"| Memmel (2003), daily returns (correlation {dm['corr']:.2f}) | {dm['se']:.2f} | {dm['t']:+.2f} |",
        f"| Memmel (2003), monthly returns | {mm['se']:.2f} | {mm['t']:+.2f} |",
        f"| {bs['paths']:,} bootstrap paths, blocks of about {bs['mean_block']} sessions | {bs['se']:.2f} | "
        f"{dm['diff'] / bs['se']:+.2f} |",
        "",
        "## 6. SPY's falls of 10% or more, peak to trough",
        "",
        "| SPY peak | trough | SPY | 60/40 | book, up to 1.5x | book, up to 1.0x | 60/40 at the 10% line | book at the "
        "10% line |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for c1, c2 in zip(a["crash_legs"], b["crash_legs"]):
        run, line = c1["as_run"], c1["at_max_drawdown"]
        L.append(
            f"| {c1['spy_peak']} | {c1['spy_trough']} | {_pct(c1['spy'])} | {_pct(run['sixty_forty'])} | "
            f"{_pct(run['book'])} | {_pct(c2['as_run']['book'])} | {_pct(line['sixty_forty'])} | {_pct(line['book'])} |"
        )
    wd = a["sixty_forty_worst_decile_months"]
    row = a["scale_to_drawdown"][LINE]
    L += [
        "",
        f"In the 60/40's worst {wd['n']} months, its worst tenth, the 60/40 lost {_pct(-wd['sixty_forty_mean'], 2)} on "
        f"average and the book {_pct(-wd['book_mean'], 2)} (up to 1.0x: "
        f"{_pct(-b['sixty_forty_worst_decile_months']['book_mean'], 2)}), as run.",
        "",
        "## 7. Smaller drawdown lines: 10%, 8% and 6.7%",
        "",
        "Each cell: multiple of the return over cash, volatility, return over cash a year. Cash alone made "
        f"{_pct(row['cash_cagr'], 2)} a year.",
        "",
        "| max drawdown held to | book, up to 1.5x | book, up to 1.0x | 60/40 | SPY |",
        "|---|---|---|---|---|",
    ]
    for key, row in a["scale_to_drawdown"].items():
        sources = (
            row["book"],
            b["scale_to_drawdown"][key]["book"],
            row["sixty_forty"],
            row["spy"],
        )
        cells = (
            f"{x['k']:.2f}, {_pct(x['vol'])}, {_pct(x['excess_return_ann'], 2)}"
            for x in sources
        )
        L.append(f"| {_pct(float(key.split('_')[1]))} | " + " | ".join(cells) + " |")
    L += [
        "",
        "## 8. The target-volatility rule, applied to the recorded returns (illustration only)",
        "",
        "How much volatility can a book run before a 10% drawdown becomes likely? The rule (proposal section 5) reads "
        "rho, the ratio of max drawdown to volatility, and divides 10% by a rho that only one history in twenty would "
        "exceed. It takes the larger of two estimates: the series' own days reshuffled in blocks of about "
        f"{a['bootstrap']['book']['mean_block']} sessions ({a['bootstrap']['book']['paths']:,} paths, seed "
        f"{a['bootstrap']['book']['seed']}), and a random walk with normal days at the series' Sharpe.",
        "",
        "| | rho, history | reshuffled, 50 / 80 / 95% | random walk, 95% | rho used | target volatility | margin | return "
        "over cash at the target |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for lab, src, st in (
        ("book, up to 1.5x", a["bootstrap"]["book"], a["book"]),
        ("book, up to 1.0x", b["bootstrap"]["book"], b["book"]),
        ("60/40", a["bootstrap"]["sixty_forty"], sixty),
    ):
        g = _gauss_at(o, st["sharpe"])
        rho = max(src["rho_q95"], g)
        L.append(
            f"| {lab} | {src['rho_hist']:.2f} | {src['rho_q50']:.2f} / {src['rho_q80']:.2f} / {src['rho_q95']:.2f}"
            f" | {g:.2f} | {rho:.2f} | {_pct(0.10 / rho, 2)} | {_pct(1 - src['rho_hist'] / rho, 0)}"
            f" | {_pct(st['sharpe'] * 0.10 / rho, 2)} |"
        )
    L += [
        "",
        "The random walk's rho at 50 / 80 / 95% over the same length of history: "
        + "; ".join(
            f"Sharpe {k.split('_')[1]}: {v['rho_q50']:.2f} / {v['rho_q80']:.2f} / {v['rho_q95']:.2f}"
            for k, v in o["gaussian_reference"].items()
        )
        + ".",
        "",
    ]
    wf = a.get("walkforward")
    if wf:
        L += [
            "## 9. The recorded review's later sub-periods",
            "",
            f"The review read the book in {len(wf['segment_sharpes'])} later sub-periods from {wf['oos_start']} to "
            f"{wf['oos_end']}. Their Sharpes: "
            + ", ".join(f"{x:.2f}" for x in wf["segment_sharpes"])
            + f"; mean {wf['oos_sharpe_mean']:.2f}. The book has no fitted parameters, so the training block is only "
            "where the review's window starts, not a period the rule was tuned on.",
            "",
            "| as run | book Sharpe | 60/40 Sharpe | book volatility | book max drawdown | 60/40 max drawdown |",
            "|---|---|---|---|---|---|",
        ]
        for part, name in (
            ("first_train_block", "first training block"),
            ("out_of_sample", "later sub-periods, fixed rule"),
        ):
            x = wf[part]
            L.append(
                f"| {name} | {x['book']['sharpe']:.2f} | {x['sixty_forty']['sharpe']:.2f} | {_pct(x['book']['vol'])} | "
                f"{_pct(x['book']['max_drawdown'])} | {_pct(x['sixty_forty']['max_drawdown'])} |"
            )
        L.append("")
    L += [
        "Replay: `python reread_rp_trend_book.py --runs-dir <data/backtest_runs>` in this folder, from the repo root with "
        "`PYTHONPATH=.`.",
        "",
    ]
    return "\n".join(L)


def figure(runs_dir: Path, o: dict) -> None:
    """One chart per common scale: growth over drawdown, the book beside the 60/40 and SPY."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    a, s = o["runs"]["d8cba4eb"], load_series(runs_dir, "d8cba4eb")
    ink, grid, paper = "#52514e", "#e1e0d9", "#fcfcfb"
    title = dict(loc="left", fontsize=10, color=ink)
    for scale, (_, words) in SCALES.items():
        x = at(a, scale)
        fig, (top, under) = plt.subplots(
            2,
            1,
            figsize=(11.5, 6.4),
            facecolor=paper,
            gridspec_kw={"height_ratios": [1.7, 1], "hspace": 0.3},
        )
        for key in ("sixty_forty", "spy", "book"):
            k, name = x[key]["k"], NAMES[key]
            equity = (1 + scaled(s[key], s["cash"], k)).cumprod()
            drop = equity / equity.cummax() - 1
            borrowed = "levered " if k > 1 else ""
            top.plot(
                equity.index,
                equity,
                color=COLORS[key],
                lw=1.6,
                label=f"{name},\n{borrowed}{k:.2f}x: ends at {equity.iloc[-1]:.2f}",
            )
            under.plot(
                drop.index,
                drop * 100,
                color=COLORS[key],
                lw=1.1,
                label=f"{name}: {drop.min():.1%}\nin {drop.idxmin():%B %Y}",
            )
            under.plot(drop.idxmin(), drop.min() * 100, "o", color=COLORS[key], ms=5)
        bills = (1 + s["cash"]).cumprod()
        top.plot(
            bills.index,
            bills,
            color="#8c8b86",
            lw=1.1,
            ls="--",
            label=f"cash: ends at {bills.iloc[-1]:.2f}",
        )
        for ax, head in ((top, None), (under, "deepest fall")):
            ax.legend(
                title=head,
                loc="center left",
                bbox_to_anchor=(1.0, 0.5),
                frameon=False,
                fontsize=8.5,
                title_fontsize=8.5,
                labelcolor=ink,
                labelspacing=1.1,
                alignment="left",
            )
            ax.axvline(pd.Timestamp("2022-01-01"), color=ink, lw=0.8, ls=":")
            ax.set_facecolor(paper)
            ax.grid(axis="y", color=grid, lw=0.7)
            ax.set_axisbelow(True)
            ax.tick_params(colors=ink, length=0, labelsize=8.5)
            ax.spines[["top", "right", "left"]].set_visible(False)
            ax.spines["bottom"].set_color("#c3c2b7")
        top.set_yscale("log")
        ticks = [1, 1.25, 1.5, 2] if scale == "maxdd10" else [1, 1.5, 2, 3, 4]
        top.set_yticks(ticks, [f"{v:g}" for v in ticks])
        top.minorticks_off()
        top.set_ylabel("growth of 1, log scale", color=ink, fontsize=9)
        under.set_ylabel("% below the last peak,\nlinear scale", color=ink, fontsize=9)
        top.set_title(
            f"All three {words}: each one's return over cash times a fixed multiple. "
            "A comparison, not a sizing",
            **title,
        )
        under.set_title("Drawdown from the last peak", **title)
        low = top.get_ylim()[0]
        for when, text, side in (
            ("2021-11-15", "training period to 2021", "right"),
            ("2022-02-15", "validation", "left"),
        ):
            top.annotate(
                text,
                (pd.Timestamp(when), low),
                xytext=(0, 5),
                textcoords="offset points",
                ha=side,
                color=ink,
                fontsize=8,
            )
        note = (
            "Re-read of recorded run d8cba4eb (rp_trend_book_v1, made 2026-11-04, daily returns "
            f"{a['window'][0]} to {a['window'][1]}); no new backtest. " + assumptions(a)
        )
        fig.text(
            0.07,
            0.0,
            "\n".join(textwrap.wrap(note, 178)),
            fontsize=8.2,
            color=ink,
            va="top",
        )
        fig.subplots_adjust(left=0.07, right=0.77, top=0.95, bottom=0.07)
        fig.savefig(HERE / f"reread_{scale}.png", dpi=130, bbox_inches="tight")
        plt.close(fig)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs-dir", required=True, type=Path)
    a = ap.parse_args()
    o = main(a.runs_dir)
    (HERE / "reread.md").write_text(render(o))
    figure(a.runs_dir, o)
    for run, r in o["runs"].items():
        print(
            run,
            r["window"],
            {k: round(v, 4) for k, v in r["book"].items() if v is not None},
        )
        print(
            "  60/40",
            {k: round(v, 4) for k, v in r["sixty_forty"].items() if v is not None},
        )
