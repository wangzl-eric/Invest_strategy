"""Statistics of a book's saved daily returns: the DX69 table, the owner's not-Sharpe-only reads, the matched baselines.

Every function takes plain arrays of simple daily returns (decimals) and reads nothing from disk. The formulas are
the ones G50 checked against quantstats (``knowledge/studies/2026-12-04_afml_walkthrough/deliverable/build.py``) and
G52's tail addendum (``knowledge/studies/2026-12-04_afml_features/tail.py``):

* Sharpe and Sortino on excess returns (total minus the T-bill), annualised with 252 sessions;
* annual return, volatility, maximum drawdown and Calmar on total returns; the start counts as a peak;
* beta and alpha from an OLS of the book's excess on SPY's excess, Newey-West standard errors (21 lags);
* matched baselines: :func:`matched_book` is the one function that scales a reference and keeps the freed capital in
  cash at the T-bill rate (PP-119: scaling the whole return, cash yield included, is wrong).
"""

from __future__ import annotations

from typing import Dict, List, Optional, Sequence

import numpy as np
import pandas as pd

YEAR = 252
LAGS = 21
#: A flat day earns exactly the T-bill; float noise below this is rounded to zero before counting hits (as G50).
FLAT = 1e-12
#: One-sided 99% quantile of the standard normal, and the 99% expected shortfall in units of sigma.
Z99 = 2.3263478740408408
ES99 = 2.6652142203458076
NORMAL_PATHS = 10_000
NORMAL_SEED = 20261204  # the lead's read of 2026-12-04 used this seed


# ---------------------------------------------------------------------------
# The shared matched-book function (PP-119)
# ---------------------------------------------------------------------------


def matched_book(reference_total, rf, k) -> np.ndarray:
    """The reference held at ``k`` times its positions, the freed capital in cash at the T-bill rate.

    ``rf + k * (reference - rf)``: only the return over cash scales. ``k`` may be a number or one value per day
    (a daily exposure ratio). At ``k = 0`` the book is all cash and earns ``rf`` exactly; at ``k = 1`` it is the
    reference itself. A negative ``k`` (a negative beta) shorts the reference and the short proceeds earn ``rf``.
    """
    reference_total = np.asarray(reference_total, dtype=float)
    rf = np.asarray(rf, dtype=float)
    return rf + np.asarray(k, dtype=float) * (reference_total - rf)


def exposure_ratio(book_gross, reference_gross) -> float:
    """``k`` of the exposure-matched baseline: the book's average gross over the reference's (PP-117)."""
    ref = float(np.mean(reference_gross))
    if ref <= 0:
        raise ValueError("the reference book has no gross exposure to scale")
    return float(np.mean(book_gross)) / ref


# ---------------------------------------------------------------------------
# Single-series statistics
# ---------------------------------------------------------------------------


def excess_returns(total, rf) -> np.ndarray:
    x = np.asarray(total, dtype=float) - np.asarray(rf, dtype=float)
    return np.where(np.abs(x) > FLAT, x, 0.0)


def equity(total) -> tuple:
    """Growth of 1 and the drawdown from the running peak; the start (1.0) counts as a peak."""
    e = np.cumprod(1 + np.asarray(total, dtype=float))
    return e, e / np.maximum.accumulate(np.maximum(e, 1.0)) - 1


def sharpe(excess) -> float:
    x = np.asarray(excess, dtype=float)
    sd = x.std(ddof=1)
    return float(x.mean() / sd * np.sqrt(YEAR)) if sd > 0 else float("nan")


def sortino(excess) -> float:
    """quantstats' Sortino: the downside deviation divides by all days, not only the losing ones."""
    x = np.asarray(excess, dtype=float)
    down = np.sqrt((x[x < 0] ** 2).sum() / len(x))
    return float(x.mean() / down * np.sqrt(YEAR)) if down > 0 else float("nan")


def annual_return(total) -> float:
    e, _ = equity(total)
    return float(e[-1] ** (YEAR / len(e)) - 1)


def volatility(total) -> float:
    return float(np.asarray(total, dtype=float).std(ddof=1) * np.sqrt(YEAR))


def max_drawdown(total, closes: Optional[Sequence[str]] = None) -> Dict[str, object]:
    """Deepest fall from a running peak, with the peak and trough closes when ``closes`` is given.

    ``closes`` has one more entry than ``total``: the close before the first return, then the close each return
    ends at (``[position_date[0]] + date``).
    """
    total = np.asarray(total, dtype=float)
    path = np.concatenate([[1.0], np.cumprod(1 + total)])
    dd = path / np.maximum.accumulate(path) - 1
    q = int(dd.argmin())
    p = int(path[: q + 1].argmax())
    out: Dict[str, object] = {"max_drawdown": float(dd[q])}
    if closes is not None:
        if len(closes) != len(path):
            raise ValueError("closes needs one entry more than the returns")
        out["mdd_peak"] = str(closes[p])
        out["mdd_trough"] = str(closes[q])
    return out


def calmar(total) -> float:
    mdd = max_drawdown(total)["max_drawdown"]
    return float(annual_return(total) / abs(mdd)) if mdd < 0 else float("nan")


def hit_rate(excess) -> float:
    """Share of days with a positive excess return among days that are not flat."""
    x = np.asarray(excess, dtype=float)
    traded = (x != 0).sum()
    return float((x > 0).sum() / traded) if traded else float("nan")


def regress(y, x, lags: int = LAGS) -> tuple:
    """OLS of ``y`` on ``(1, x)``: coefficients and Newey-West standard errors (G52 tail.py)."""
    y = np.asarray(y, dtype=float)
    X = np.column_stack([np.ones(len(x)), np.asarray(x, dtype=float)])
    bread = np.linalg.inv(X.T @ X)
    b = bread @ (X.T @ y)
    g = X * (y - X @ b)[:, None]
    meat = g.T @ g
    for lag in range(1, min(lags, len(y) - 1) + 1):
        c = g[lag:].T @ g[:-lag]
        meat += (1 - lag / (lags + 1)) * (c + c.T)
    return b, np.sqrt(np.diag(bread @ meat @ bread))


def beta_alpha(total, bench_total, rf) -> Dict[str, float]:
    """Beta and annual alpha to the benchmark on excess returns, with down- and up-market betas."""
    rf = np.asarray(rf, dtype=float)
    y = np.asarray(total, dtype=float) - rf
    x = np.asarray(bench_total, dtype=float) - rf
    b, se = regress(y, x)
    down = regress(y[x < 0], x[x < 0])[0] if (x < 0).sum() > 2 else [np.nan, np.nan]
    up = regress(y[x > 0], x[x > 0])[0] if (x > 0).sum() > 2 else [np.nan, np.nan]
    return {
        "beta": float(b[1]),
        "beta_se": float(se[1]),
        "alpha": float(b[0] * YEAR),
        "alpha_se": float(se[0] * YEAR),
        "beta_down": float(down[1]),
        "beta_up": float(up[1]),
    }


def worst_days_mean(total, bench_total, share: float = 0.05) -> float:
    """Mean daily return of the book on the benchmark's worst ``share`` of days (benchmark total returns)."""
    bench = np.asarray(bench_total, dtype=float)
    worst = bench <= np.quantile(bench, share)
    return float(np.asarray(total, dtype=float)[worst].mean())


def leg_returns(total, closes: Sequence[str], events: List[dict]) -> Dict[int, float]:
    """Compound return of the book from each event's peak close to its trough close."""
    total = np.asarray(total, dtype=float)
    where = {c: k for k, c in enumerate(closes)}
    out = {}
    for e in events:
        i, j = where[e["peak"]], where[e["trough"]]
        out[int(e["id"])] = float(np.prod(1 + total[i:j]) - 1)
    return out


def monthly(total, dates: Sequence[str]) -> pd.Series:
    """Calendar-month compound returns, indexed by month (months with no session are left out).

    Grouped by period, not ``resample("ME")``: CI's Python 3.10 job runs pandas 2.1, which has no "ME" alias.
    """
    s = pd.Series(1 + np.asarray(total, dtype=float), index=pd.DatetimeIndex(dates))
    return s.groupby(s.index.to_period("M")).prod() - 1


def tail_of_month(total, dates: Sequence[str]) -> Dict[str, object]:
    m = monthly(total, dates)
    return {
        "monthly_skew": float(m.skew()),
        "worst_month": float(m.min()),
        "worst_month_when": str(m.idxmin()),
    }


# ---------------------------------------------------------------------------
# Diagnostics against a normal model with the book's own mean and volatility
# ---------------------------------------------------------------------------


def _log_drawdown(cum_log) -> np.ndarray:
    """Max drawdown of cumulative log returns along the last axis; the start (0) counts as a peak."""
    return (np.maximum.accumulate(np.maximum(cum_log, 0.0), axis=-1) - cum_log).max(
        axis=-1
    )


def normal_drawdown(
    total, paths: int = NORMAL_PATHS, seed: int = NORMAL_SEED, chunk: int = 500
) -> Dict[str, float]:
    """Where the actual max drawdown falls among drawdowns of normal paths with the book's own vol and Sharpe.

    Daily log returns are drawn i.i.d. normal with the book's mean and standard deviation, same length; the
    percentile is the share of simulated drawdowns smaller than the actual one (the lead's read of 2026-12-04).
    A percentile near 1 means fatter tails or more persistence than a normal book with that Sharpe would show.
    """
    lr = np.log1p(np.asarray(total, dtype=float))
    n, m, s = len(lr), lr.mean(), lr.std(ddof=1)
    actual = float(_log_drawdown(np.cumsum(lr)))
    rng = np.random.default_rng(seed)
    sims = []
    left = paths
    while left > 0:
        size = min(chunk, left)
        sims.append(_log_drawdown(rng.normal(m, s, size=(size, n)).cumsum(axis=1)))
        left -= size
    sim = np.concatenate(sims)
    return {
        "mdd_actual": float(1 - np.exp(-actual)),
        "mdd_normal_p50": float(1 - np.exp(-np.median(sim))),
        "mdd_normal_p95": float(1 - np.exp(-np.quantile(sim, 0.95))),
        "mdd_percentile": float((sim < actual).mean()),
        "normal_paths": int(paths),
    }


def tail_ratios(total) -> Dict[str, float]:
    """Real-to-normal ratios of the 99% one-day VaR and expected shortfall (daily log returns)."""
    lr = np.log1p(np.asarray(total, dtype=float))
    m, s = lr.mean(), lr.std(ddof=1)
    q01 = np.quantile(lr, 0.01)
    var_real, es_real = -q01, -lr[lr <= q01].mean()
    var_norm, es_norm = Z99 * s - m, ES99 * s - m
    return {
        "var99_real": float(var_real),
        "var99_normal": float(var_norm),
        "var99_ratio": float(var_real / var_norm),
        "es99_real": float(es_real),
        "es99_normal": float(es_norm),
        "es99_ratio": float(es_real / es_norm),
    }


# ---------------------------------------------------------------------------
# One table row
# ---------------------------------------------------------------------------


def core_row(total, rf, gross, net) -> Dict[str, float]:
    """The DX69 statistics of one series (G50's columns and formulas)."""
    total = np.asarray(total, dtype=float)
    x = excess_returns(total, rf)
    e, _ = equity(total)
    return {
        "sharpe": sharpe(x),
        "sortino": sortino(x),
        "annual_return": annual_return(total),
        "volatility": volatility(total),
        "max_drawdown": max_drawdown(total)["max_drawdown"],
        "calmar": calmar(total),
        "hit_rate_days": hit_rate(x),
        "avg_gross": float(np.mean(gross)),
        "avg_net": float(np.mean(net)),
        "final_equity": float(e[-1]),
        "total_return": float(e[-1] - 1),
    }


def full_row(
    total,
    rf,
    gross,
    net,
    spy_total,
    closes: Sequence[str],
    dates: Sequence[str],
    events: List[dict],
) -> Dict[str, object]:
    """Core statistics plus the owner's not-Sharpe-only reads (PP-117, PP-118)."""
    row: Dict[str, object] = core_row(total, rf, gross, net)
    row.update(max_drawdown(total, closes))
    row.update(beta_alpha(total, spy_total, rf))
    row["spy_worst5_mean"] = worst_days_mean(total, spy_total)
    row.update(tail_of_month(total, dates))
    row["legs"] = leg_returns(total, closes, events)
    return row


__all__ = [
    "ES99",
    "YEAR",
    "Z99",
    "annual_return",
    "beta_alpha",
    "calmar",
    "core_row",
    "equity",
    "excess_returns",
    "exposure_ratio",
    "full_row",
    "hit_rate",
    "leg_returns",
    "matched_book",
    "max_drawdown",
    "monthly",
    "normal_drawdown",
    "regress",
    "sharpe",
    "sortino",
    "tail_of_month",
    "tail_ratios",
    "volatility",
    "worst_days_mean",
]
