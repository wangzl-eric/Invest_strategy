"""Defensive / low-risk signals (family ``defensive_vol``; IDEA-008, 2026-11-03).

* ``betting_against_beta`` — minus the Frazzini & Pedersen (2014) ex-ante beta of each
  instrument to a market proxy. Leverage-constrained investors bid up high-beta assets
  to reach their return targets without borrowing, so a high-beta asset's forward
  return is low for its beta (IDEA-008, leverage-aversion premium).

FP beta estimator (FP 2014 §3.1): ``beta = rho * sigma_i / sigma_m``, with the
volatilities from a 1-year window of daily log returns (at least 120 sessions) and the
correlation from a 5-year window of *overlapping 3-day* log returns (at least 750
sessions; the 3-day returns absorb non-synchronous closes). The time-series estimate is
shrunk toward 1: ``0.6 * beta + 0.4``. Every window is trailing, so row t uses rows <= t
only. Scores are unshifted.
"""

from __future__ import annotations

from typing import Any, Dict

import numpy as np
import pandas as pd

from alpha_research.signals import trace
from alpha_research.signals.bundle import SignalBundle
from alpha_research.signals.registry import signal

_FAST = {
    "market": "SPY",
    "vol_window": 20,
    "vol_min": 10,
    "corr_window": 60,
    "corr_min": 40,
}


def fp_beta(
    tr: pd.DataFrame,
    market: str,
    *,
    vol_window: int = 252,
    vol_min: int = 120,
    corr_window: int = 1260,
    corr_min: int = 750,
    corr_horizon: int = 3,
    shrink: float = 0.6,
) -> pd.DataFrame:
    """Frazzini-Pedersen ex-ante beta of every column of ``tr`` to ``tr[market]``."""
    logp = np.log(tr)
    lr = logp.diff()
    vol = lr.rolling(vol_window, min_periods=vol_min).std()
    r_h = logp.diff(corr_horizon)
    rho = r_h.rolling(corr_window, min_periods=corr_min).corr(r_h[market])
    beta = rho.mul(vol).div(vol[market], axis=0)
    return shrink * beta + (1.0 - shrink)


@signal("betting_against_beta", example_params=_FAST)
def betting_against_beta(bundle: SignalBundle, params: Dict[str, Any]) -> pd.DataFrame:
    """Minus the shrunk FP beta to ``params['market']``, per target ETF.

    ``targets`` (default: every ETF in the bundle) picks the scored instruments; the
    market proxy may be one of them (its beta is 1 by construction).
    """
    tr = bundle.etf("tr_index")
    market = params.get("market", "SPY")
    beta = fp_beta(
        tr,
        market,
        vol_window=params.get("vol_window", 252),
        vol_min=params.get("vol_min", 120),
        corr_window=params.get("corr_window", 1260),
        corr_min=params.get("corr_min", 750),
        corr_horizon=params.get("corr_horizon", 3),
        shrink=params.get("shrink", 0.6),
    )
    trace.record("fp_beta", beta)
    targets = params.get("targets") or list(tr.columns)
    return (-beta[targets]).where(tr[targets].notna())


__all__ = ["betting_against_beta", "fp_beta"]
