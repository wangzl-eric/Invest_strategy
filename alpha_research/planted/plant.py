"""Planting a known edge in a simulated market (UP-8).

The planted signal **causes** returns, it is not read off them: a latent score ``m[t]``,
known at the close of *t*, moves the expected return of the next day,

    E[r(t+1) | close t] = rf + drift + k * sigma(t+1) * m[t],

where ``sigma(t+1)`` is the GARCH volatility of day *t+1* (known at *t*). So the score
contains no look-ahead and the screen sees an ordinary point-in-time signal.

* ``m`` is an AR(1) per instrument with unit variance and a chosen half-life — the signal's
  **decay**: its information about returns fades as it ages, and the screen's IC half-life
  check sees it. Optionally the strength ``k`` itself fades over calendar time
  (``calendar_decay``: from ``k`` at the start to ``k * (1 - calendar_decay)`` at the end).
* ``time_series``: ``m`` independent across instruments; the score is ``m``.
* ``cross_sectional``: ``m`` demeaned across the listed instruments each day (a relative
  edge, no market timing); the score is the demeaned ``m``.
* ``conditional``: the edge is right in one regime and wrong in the other —
  ``k * sigma * m * (2g - 1)`` with ``g`` a persistent 0/1 regime known at *t*. A gate on
  ``g`` turns the book off when the score is wrong, so the gated-minus-ungated IC is about
  half the in-regime IC.
* ``k = 0`` is the **null**: the same score process, no edge.

``k`` is chosen so that the screen's own gate statistic (``rank_ic`` cross-sectional,
``ic`` time-series, at horizon 21 from the t+1 open) equals the target IC on a long pilot
path (:func:`calibrate`). Achieved IC is measured again in every run and reported.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Optional

import numpy as np
import pandas as pd

from alpha_research.planted.market import BasePath, MarketModel, sim_dates

H_PRIMARY = 21


def ar1(T: int, n: int, half_life: float, rng: np.random.Generator) -> np.ndarray:
    """Unit-variance AR(1) paths (T x n) with the given half-life in sessions."""
    phi = 0.5 ** (1.0 / half_life)
    shocks = rng.standard_normal((T, n)) * np.sqrt(1 - phi**2)
    out = np.empty((T, n))
    out[0] = rng.standard_normal(n)
    for t in range(1, T):
        out[t] = phi * out[t - 1] + shocks[t]
    return out


def regime(
    T: int, rng: np.random.Generator, mean_duration: float = 126.0
) -> np.ndarray:
    """A symmetric two-state Markov regime (0/1) with the given mean spell length."""
    p = 1.0 / mean_duration
    flips = rng.random(T) < p
    g = np.empty(T)
    g[0] = rng.random() < 0.5
    for t in range(1, T):
        g[t] = 1 - g[t - 1] if flips[t] else g[t - 1]
    return g


@dataclass
class Plant:
    """One planted signal on one base path: the score, the regime and the return push."""

    scope: str  # time_series | cross_sectional
    k: float
    score: pd.DataFrame  # what signal_fn returns (NaN where not listed)
    push: np.ndarray  # T x n extra expected return of each day (0 on day 0)
    regime: Optional[pd.Series] = None  # conditional plants only
    conditional: bool = False


def latent(path: BasePath, scope: str, half_life: float, seed: int) -> np.ndarray:
    """The latent score for ``path`` (independent of the path's noise)."""
    rng = np.random.default_rng([seed, 7919])
    m = ar1(len(path.dates), len(path.tickers), half_life, rng)
    m = np.where(path.listed, m, np.nan)
    if scope == "cross_sectional":
        m = m - np.nanmean(m, axis=1, keepdims=True)
        m = m / np.nanstd(m)  # unit dispersion overall
    return m


def plant(
    path: BasePath,
    scope: str,
    k: float,
    *,
    half_life: float = 63.0,
    seed: int = 0,
    conditional: bool = False,
    regime_duration: float = 126.0,
    calendar_decay: float = 0.0,
    m: Optional[np.ndarray] = None,
) -> Plant:
    """Plant strength ``k`` (from :func:`calibrate`) on ``path``."""
    if m is None:
        m = latent(path, scope, half_life, seed)
    T = len(path.dates)
    strength = k * (1 - calendar_decay * np.linspace(0.0, 1.0, T))[:, None]
    g = None
    sign = np.ones((T, 1))
    if conditional:
        g = regime(T, np.random.default_rng([seed, 104729]), regime_duration)
        sign = (2 * g - 1)[:, None]
    push = np.zeros_like(path.sigma)
    # the score of day t moves day t+1, scaled by day t+1's vol (known at t)
    push[1:] = (strength * sign)[:-1] * path.sigma[1:] * np.nan_to_num(m[:-1])
    score = pd.DataFrame(m, index=path.dates, columns=path.tickers)
    reg = None if g is None else pd.Series(g, index=path.dates, name="regime")
    return Plant(scope, k, score, push, reg, conditional)


# ---------------------------------------------------------------------------
# Calibration: k for a target IC, measured the way the screen measures it
# ---------------------------------------------------------------------------


def gate_ic(path: BasePath, p: Plant, h: int = H_PRIMARY) -> float:
    """Mean daily gate IC of ``p.score`` vs forward excess returns from the t+1 open."""
    from alpha_research.signals.evaluate import daily_ic, forward_excess_returns

    bars = path.bars(p.push)
    adj = bars["open"]  # tr_index = close, so the adjusted open is the open
    rf = pd.Series(path.rf_daily, index=path.dates)  # the screen's per-session rf (G6)
    fwd = forward_excess_returns(adj, rf, h)
    ic = daily_ic(p.score, fwd, p.scope)
    col = "rank_ic" if p.scope == "cross_sectional" else "ic"
    return float(ic[col].mean())


def calibrate(
    model: MarketModel,
    scope: str,
    target: float,
    *,
    half_life: float = 63.0,
    years: int = 120,
    seed: int = 20261116,
    tol: float = 0.0015,
    n_pilots: int = 3,
) -> Dict[str, float]:
    """``k`` whose planted score has gate IC ``target`` on one long pilot path.

    The pilot lists every instrument from day one, so the IC is a property of the plant,
    not of the sample. The pilot's chance IC at ``k = 0`` is subtracted (same score, same
    noise), then bisection on ``k`` (the IC rises with ``k``).
    """
    if n_pilots > 1:  # average k over independent pilots (each one is noisy)
        runs = [
            calibrate(
                model,
                scope,
                target,
                half_life=half_life,
                years=years,
                seed=seed + i,
                tol=tol,
                n_pilots=1,
            )
            for i in range(n_pilots)
        ]
        return {
            "k": float(np.mean([r["k"] for r in runs])),
            "k_spread": float(np.std([r["k"] for r in runs])),
            "pilot_ic": float(np.mean([r["pilot_ic"] for r in runs])),
            "pilot_ic_null": float(np.mean([r["pilot_ic_null"] for r in runs])),
            "target": target,
            "years": years,
            "n_pilots": n_pilots,
        }
    dates = pilot_dates(years)
    path = model.simulate(dates, seed, listed_all=True)
    m = latent(path, scope, half_life, seed)

    def raw_ic(k: float) -> float:
        return gate_ic(path, plant(path, scope, k, half_life=half_life, m=m))

    # Common random numbers: the pilot's chance correlation of the score with the noise
    # is the same at every k, so measuring IC(k) - IC(0) removes most of it.
    ic_null = raw_ic(0.0)

    def ic_at(k: float) -> float:
        return raw_ic(k) - ic_null

    lo, hi = 0.0, 0.05
    ic_hi = ic_at(hi)
    while ic_hi < target and hi < 5.0:
        lo, hi = hi, hi * 2
        ic_hi = ic_at(hi)
    ic_mid = ic_hi
    for _ in range(30):
        mid = (lo + hi) / 2
        ic_mid = ic_at(mid)
        if abs(ic_mid - target) <= tol:
            break
        lo, hi = (mid, hi) if ic_mid < target else (lo, mid)
    return {
        "k": mid,
        "pilot_ic": ic_mid,
        "pilot_ic_null": ic_null,
        "target": target,
        "years": years,
    }


def pilot_dates(years: int) -> pd.DatetimeIndex:
    return pd.bdate_range("1900-01-01", periods=years * 252)


__all__ = [
    "Plant",
    "ar1",
    "calibrate",
    "gate_ic",
    "latent",
    "plant",
    "regime",
    "sim_dates",
]
