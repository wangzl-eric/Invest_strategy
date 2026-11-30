"""Placebo control for a quick screen (UP-23, DX43 §3.1).

Does the real gate IC beat noise that keeps the score's own structure?

* ``cross_sectional`` — the names' scores are reassigned at random, with one
  permutation per block of ``h`` consecutive dates (the label horizon). Within a
  block every date uses the same reassignment, so the overlap of the ``h``-day labels
  keeps the placebo IC series as autocorrelated as the real one. A fresh permutation
  per date would make the placebo far too tight: with h = 21 it put IDEA-056 (NW t
  0.85) at the 99.5th percentile. The score and label panels are unchanged; only the
  link between a name's score and its own forward return is broken.
* ``time_series`` — the whole score panel is rotated in time by a random offset
  ``k`` with ``m <= k <= T - m`` and ``m = max(252, h)`` days (a circular block
  shift). Each instrument keeps its own score path, its autocorrelation and its
  average sign, so drift a signal earns by being long on average stays in the
  placebo; only the timing is broken.

The statistic is the mean of the screen's gate column (``rank_ic`` for
cross-sectional, ``ic`` for time series) at the primary horizon, the same number the
screen tests. It is a diagnostic: it never changes a verdict and is not a trial.
"""

from __future__ import annotations

from typing import Any, Dict

import numpy as np
import pandas as pd

from alpha_research.signals.evaluate import MIN_XS_NAMES, daily_ic

N_REPS = 200
MIN_ROTATION_DAYS = 252


def _row_corr(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """Pearson correlation per row over the cells where both are present."""
    valid = ~np.isnan(a) & ~np.isnan(b)
    n = valid.sum(axis=1)
    with np.errstate(invalid="ignore", divide="ignore"):
        ma = np.where(valid, a, 0.0).sum(axis=1) / n
        mb = np.where(valid, b, 0.0).sum(axis=1) / n
        da = np.where(valid, a - ma[:, None], 0.0)
        db = np.where(valid, b - mb[:, None], 0.0)
        r = (da * db).sum(axis=1) / np.sqrt(
            (da * da).sum(axis=1) * (db * db).sum(axis=1)
        )
    r[n < MIN_XS_NAMES] = np.nan
    return r


def permute_columns_in_blocks(
    a: np.ndarray, block: int, rng: np.random.Generator
) -> np.ndarray:
    """Reassign columns at random, one permutation per block of ``block`` rows."""
    block = max(int(block), 1)
    out = np.empty_like(a)
    n_cols = a.shape[1]
    for start in range(0, a.shape[0], block):
        rows = slice(start, start + block)
        out[rows] = a[rows][:, rng.permutation(n_cols)]
    return out


def xs_rank_ic_mean(s: np.ndarray, f: np.ndarray) -> float:
    """Mean daily rank IC as ``daily_ic`` computes it, on aligned arrays."""
    both = ~np.isnan(s) & ~np.isnan(f)
    enough = both.sum(axis=1) >= MIN_XS_NAMES
    rs = pd.DataFrame(np.where(both, s, np.nan)[enough]).rank(axis=1).to_numpy(float)
    rf_ = pd.DataFrame(np.where(both, f, np.nan)[enough]).rank(axis=1).to_numpy(float)
    return float(np.nanmean(_row_corr(rs, rf_)))


def screen_placebo(
    scores: pd.DataFrame,
    fwd: pd.DataFrame,
    scope: str,
    horizon: int,
    *,
    n_reps: int = N_REPS,
    seed: int = 0,
) -> Dict[str, Any]:
    """Placebo distribution of the gate IC; see the module docstring."""
    rng = np.random.default_rng(seed)
    h = int(horizon)
    gate_col = "rank_ic" if scope == "cross_sectional" else "ic"
    if scope == "cross_sectional":
        sa, fa = scores.align(fwd, join="inner")
        s_arr, f_arr = sa.to_numpy(float), fa.to_numpy(float)
        real = xs_rank_ic_mean(s_arr, f_arr)
        draws = [
            xs_rank_ic_mean(permute_columns_in_blocks(s_arr, h, rng), f_arr)
            for _ in range(n_reps)
        ]
        method = (
            f"random reassignment of scores across names, one permutation per block of "
            f"{h} dates (keeps the label-overlap autocorrelation)"
        )
    else:
        real = float(daily_ic(scores, fwd, scope)[gate_col].mean())
        s = scores.reindex(fwd.index)
        T = len(s)
        m = max(MIN_ROTATION_DAYS, h)
        if T < 2 * m + 1:
            return {
                "available": False,
                "reason": f"history of {T} days is too short for a rotation of at least {m} days",
            }
        values = s.to_numpy(float)
        draws = []
        for _ in range(n_reps):
            k = int(rng.integers(m, T - m + 1))
            rolled = pd.DataFrame(
                np.roll(values, k, axis=0), index=s.index, columns=s.columns
            )
            draws.append(float(daily_ic(rolled, fwd, scope)[gate_col].mean()))
        method = (
            f"circular time shift of the whole score panel by k days, {m} <= k <= T - {m} "
            "(keeps each series' own path and average sign; breaks timing)"
        )
    d = np.asarray(draws, dtype=float)
    d = d[np.isfinite(d)]
    if not len(d):
        return {"available": False, "reason": "no finite placebo draw"}
    p95 = float(np.quantile(d, 0.95))
    return {
        "available": True,
        "method": method,
        "statistic": f"mean daily {gate_col} at h={h}",
        "n_reps": int(n_reps),
        "seed": int(seed),
        "real": real,
        "placebo_mean": float(d.mean()),
        "placebo_std": float(d.std(ddof=1)) if len(d) > 1 else None,
        "placebo_p95": p95,
        "real_percentile": float((d < real).mean() * 100.0),
        "beats_p95": bool(real > p95),
    }


__all__ = ["N_REPS", "permute_columns_in_blocks", "screen_placebo", "xs_rank_ic_mean"]
