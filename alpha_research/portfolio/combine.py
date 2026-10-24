"""Combine several signal scores into one forecast (EXECUTION_PLAN v2, WP-2.3, 2026-10-24).

* ``ew_z`` — each signal divided by its own expanding mean absolute value (pooled across
  instruments, rows <= t, after ``min_periods``), averaged with equal weights and clipped to
  ``[-cap, cap]``. Scale-free, so signals in different units combine sensibly.
* ``ic_weighted(lookback, shrink, horizon)`` — the same normalised signals, weighted by their
  trailing information coefficient: at date t the IC of signal k is the pooled correlation of
  its normalised score at t−h with the realised return over (t−h, t], averaged over
  ``lookback`` dates — realised data only, nothing after t. Negative ICs get zero weight,
  then the weights are shrunk toward equal: ``(1 − shrink)·IC/ΣIC + shrink/K``.

The combination is part of the strategy spec: the composite manifest counts it toward
``n_trials`` (see ``StrategyManifest``).
"""

from __future__ import annotations

from typing import Dict, Mapping

import numpy as np
import pandas as pd


def normalise(score: pd.DataFrame, min_periods: int = 63) -> pd.DataFrame:
    """Score / expanding mean |score| (pooled across instruments), rows <= t."""
    abs_mean = score.abs().mean(axis=1).expanding(min_periods=min_periods).mean()
    return score.div(abs_mean.where(abs_mean > 0), axis=0)


def ew_z(scores: Mapping[str, pd.DataFrame], cap: float = 2.0) -> pd.DataFrame:
    norm = [normalise(s) for s in scores.values()]
    stacked = pd.concat(norm, keys=range(len(norm)))
    return stacked.groupby(level=1).mean().reindex(norm[0].index).clip(-cap, cap)


def trailing_ic(
    score: pd.DataFrame, prices: pd.DataFrame, horizon: int = 21, lookback: int = 252
) -> pd.Series:
    """Pooled IC of score(t−h) with the realised return over (t−h, t], averaged over lookback."""
    fwd_realised = prices / prices.shift(horizon) - 1.0
    lagged = score.shift(horizon).reindex_like(fwd_realised)
    x, y = lagged.stack(), fwd_realised.stack()
    joined = pd.concat([x, y], axis=1, keys=["s", "r"]).dropna()
    daily = joined.groupby(level=0).apply(
        lambda g: g["s"].corr(g["r"]) if len(g) > 2 else np.nan
    )
    return (
        daily.reindex(prices.index).rolling(lookback, min_periods=lookback // 2).mean()
    )


def ic_weighted(
    scores: Mapping[str, pd.DataFrame],
    prices: pd.DataFrame,
    lookback: int = 252,
    shrink: float = 0.5,
    horizon: int = 21,
    cap: float = 2.0,
) -> pd.DataFrame:
    if not 0.0 <= shrink <= 1.0:
        raise ValueError("shrink must be in [0, 1]")
    names = list(scores)
    norm: Dict[str, pd.DataFrame] = {k: normalise(scores[k]) for k in names}
    ics = pd.DataFrame(
        {k: trailing_ic(norm[k], prices, horizon, lookback) for k in names}
    ).clip(lower=0.0)
    total = ics.sum(axis=1)
    eq = 1.0 / len(names)
    w = ics.div(total.where(total > 0), axis=0).fillna(eq) * (1 - shrink) + shrink * eq
    # weighted average over the signals available in each cell (as ew_z averages them)
    num = sum(norm[k].mul(w[k], axis=0).fillna(0.0) for k in names)
    den = sum(norm[k].notna().mul(w[k], axis=0) for k in names)
    return (num / den.where(den > 0)).clip(-cap, cap)


__all__ = ["ew_z", "ic_weighted", "normalise", "trailing_ic"]
