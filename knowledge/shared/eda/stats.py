"""Small statistical helpers shared by the EDA panels (no look at forward returns here)."""

from __future__ import annotations

import math
from typing import Dict, Optional

import numpy as np
import pandas as pd


def nw_lags(n: int) -> int:
    """Newey-West rule-of-thumb bandwidth, floor(4 (n/100)^(2/9))."""
    return max(1, int(math.floor(4 * (max(n, 1) / 100.0) ** (2.0 / 9.0))))


def ols_hac(
    y: np.ndarray, X: np.ndarray, lags: Optional[int] = None
) -> Dict[str, np.ndarray]:
    """OLS with Newey-West (Bartlett) standard errors. ``X`` includes any constant."""
    y = np.asarray(y, float)
    X = np.asarray(X, float)
    n, k = X.shape
    XtX_inv = np.linalg.pinv(X.T @ X)
    beta = XtX_inv @ X.T @ y
    resid = y - X @ beta
    L = nw_lags(n) if lags is None else int(lags)
    u = X * resid[:, None]
    S = u.T @ u
    for lag in range(1, min(L, n - 1) + 1):
        w = 1.0 - lag / (L + 1.0)
        G = u[lag:].T @ u[:-lag]
        S += w * (G + G.T)
    cov = XtX_inv @ S @ XtX_inv
    se = np.sqrt(np.clip(np.diag(cov), 0, None))
    tss = float(((y - y.mean()) ** 2).sum())
    r2 = 1.0 - float((resid**2).sum()) / tss if tss > 0 else float("nan")
    return {"beta": beta, "se": se, "resid": resid, "r2": r2, "n": n, "lags": L}


def mean_nw(x: pd.Series, lags: Optional[int] = None) -> Dict[str, float]:
    """Mean of a series with its Newey-West t-statistic."""
    x = pd.Series(x).dropna()
    if len(x) < 3:
        return {
            "mean": float("nan"),
            "se": float("nan"),
            "t": float("nan"),
            "n": len(x),
        }
    fit = ols_hac(x.to_numpy(), np.ones((len(x), 1)), lags)
    m, se = float(fit["beta"][0]), float(fit["se"][0])
    return {"mean": m, "se": se, "t": m / se if se > 0 else float("nan"), "n": len(x)}


def norm_sf(z: float) -> float:
    """One-sided upper tail of the standard normal."""
    return 0.5 * math.erfc(z / math.sqrt(2.0))


def two_sided_p(z: float) -> float:
    return 2.0 * norm_sf(abs(z)) if np.isfinite(z) else float("nan")


def xs_rank(frame: pd.DataFrame) -> pd.DataFrame:
    """Cross-sectional percentile ranks per date (NaNs stay NaN)."""
    return frame.rank(axis=1, pct=True)


def row_spearman(a: pd.DataFrame, b: pd.DataFrame, min_names: int = 5) -> pd.Series:
    """Per-date cross-sectional Spearman correlation of two date × asset frames."""
    a, b = a.align(b, join="inner")
    ra, rb = xs_rank(a), xs_rank(b)
    mask = ra.notna() & rb.notna()
    ra, rb = ra.where(mask), rb.where(mask)
    n = mask.sum(axis=1)
    da = ra.sub(ra.mean(axis=1), axis=0)
    db = rb.sub(rb.mean(axis=1), axis=0)
    num = (da * db).sum(axis=1)
    den = np.sqrt((da**2).sum(axis=1) * (db**2).sum(axis=1))
    out = num / den.replace(0, np.nan)
    return out.where(n >= min_names)


__all__ = [
    "mean_nw",
    "norm_sf",
    "nw_lags",
    "ols_hac",
    "row_spearman",
    "two_sided_p",
    "xs_rank",
]
