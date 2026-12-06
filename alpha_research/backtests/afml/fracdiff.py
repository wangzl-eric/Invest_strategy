# 2026-12-07: created by researcher afml-etf-meta, goal G48 (RF-TEAM build, non-trial; DX67).
"""Fractional differencing with a fixed-width window (AFML 5.5).

G49's ``walk.ffd_weights`` and ``walk.ffd``, carried over unchanged.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

FFD_THRES = 1e-3  # G49: drop weights below this size


def ffd_weights(d: float, thres: float = FFD_THRES) -> np.ndarray:
    """Weights w_k = -w_{k-1} (d - k + 1) / k, lag 0 first, until |w_k| falls below ``thres``.

    Intuition: at d 0.4 the weights are 1, -0.4, -0.12, -0.064, ... and 55 of them stay above 1e-3, so each value
    looks back 54 bars; d 1 gives 1, -1 (the plain first difference).
    """
    w = [1.0]
    k = 1
    while True:
        wk = -w[-1] * (d - k + 1) / k
        if abs(wk) < thres:
            return np.array(w)
        w.append(wk)
        k += 1


def ffd(x: pd.Series, d: float, thres: float = FFD_THRES) -> pd.Series:
    """Fractionally differenced series: sum_k w_k x_{t-k} over the fixed window, NaN until the window is full."""
    w = ffd_weights(d, thres)
    n = len(w)
    out = np.full(len(x), np.nan)
    if len(x) >= n:
        out[n - 1 :] = np.convolve(x.to_numpy(float), w, mode="valid")
    return pd.Series(out, index=x.index)


__all__ = ["ffd", "ffd_weights"]
