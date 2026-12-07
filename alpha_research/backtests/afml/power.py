# 2026-12-07: created by researcher afml-etf-meta, goal G48 (RF-TEAM build, non-trial; DX67).
"""Power reads on planted worlds: the centred bar, Wilson intervals, a binomial check and a probit for the
smallest effect (G46).

G46's ``triage_g46.wilson``, ``above_nominal``, ``centred`` and ``probit_min_effect``, carried over unchanged.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats
from scipy.optimize import minimize


def wilson(k: int, n: int, z: float = 1.96) -> list:
    """Wilson score interval for k passes in n. Intuition: 3 passes in 40 gives 0.026 to 0.199."""
    if n == 0:
        return [float("nan"), float("nan")]
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return [float(c - h), float(c + h)]


def above_nominal(k: int, n: int, p: float) -> float:
    """One-sided binomial p-value that the pass rate exceeds ``p``."""
    return (
        float(stats.binomtest(k, n, p, alternative="greater").pvalue)
        if n
        else float("nan")
    )


def probit_min_effect(x: np.ndarray, y: np.ndarray, level: float = 0.20) -> dict:
    """The effect (AUC - 0.5 in ``x``) at which a probit of the pass indicator ``y`` on ``x`` crosses ``level``."""
    if len(np.unique(y)) < 2:
        return {"auc_at_level": None, "note": "no variation in the pass indicator"}

    def nll(b):
        q = np.clip(stats.norm.cdf(b[0] + b[1] * x), 1e-12, 1 - 1e-12)
        return -np.sum(y * np.log(q) + (1 - y) * np.log(1 - q))

    res = minimize(
        nll, [stats.norm.ppf(np.clip(y.mean(), 0.01, 0.99)), 10.0], method="Nelder-Mead"
    )
    a, b = res.x
    if b <= 0:
        return {
            "auc_at_level": None,
            "note": "fitted slope is not positive",
            "a": float(a),
            "b": float(b),
        }
    x_l = (stats.norm.ppf(level) - a) / b
    return {
        "auc_at_level": float(0.5 + x_l),
        "extrapolated": bool(x_l > x.max()),
        "a": float(a),
        "b": float(b),
    }


def centred_power(df: pd.DataFrame, z_star: float, k_steps: list, n0: int, n) -> dict:
    """Power per planted strength against the centred bar.

    ``df`` holds one row per world with columns ``k`` (strength step), ``w`` (world) and ``Z`` (the test's
    z-score against its null). The bar is mean + ``z_star`` x sd of Z over the first ``n0`` strength-0 worlds, so
    a test whose null is off-centre is judged against its own noise. Power at step k is the share of the first
    ``n`` worlds (or ``n[k]``) with Z above the bar, with a Wilson interval and the normal approximation.
    Intuition: with strength-0 Z of mean 0.3 and sd 1.1 and ``z_star`` 1.832, the bar is 2.32.
    """
    z0 = df[(df["k"] == 0) & (df["w"] < n0)]["Z"].dropna().to_numpy()
    if len(z0) < 3:
        return {}
    bar = float(z0.mean() + z_star * z0.std(ddof=1))
    out = {
        "n0": int(len(z0)),
        "bar": bar,
        "z0_mean": float(z0.mean()),
        "z0_sd": float(z0.std(ddof=1)),
        "z0_skew": float(stats.skew(z0)),
        "z0_exkurt": float(stats.kurtosis(z0)),
        "strength0_pass_rate": float((z0 > bar).mean()),
        "power": {},
    }
    for k in k_steps:
        if k == 0:
            continue
        nk = n[int(k)] if isinstance(n, dict) else n
        zk = df[(df["k"] == k) & (df["w"] < nk)]["Z"].dropna().to_numpy()
        if not len(zk):
            continue
        hits = int((zk > bar).sum())
        out["power"][int(k)] = {
            "n": int(len(zk)),
            "passes": hits,
            "power": hits / len(zk),
            "wilson95": wilson(hits, len(zk)),
            "normal_approx": float(stats.norm.cdf((zk.mean() - bar) / zk.std(ddof=1)))
            if len(zk) > 2
            else None,
            "z_mean": float(zk.mean()),
        }
    return out


__all__ = ["above_nominal", "centred_power", "probit_min_effect", "wilson"]
