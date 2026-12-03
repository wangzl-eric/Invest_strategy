"""Multi-speed trend signals for Track A (EXECUTION_PLAN v2 Phase 4, 2026-10-24).

Both follow Carver, *Systematic Trading* (2015) ch. 7 and its appendix B, with the book's
published speeds and forecast scalars, so no parameter is fitted to this platform's data:
each speed's raw forecast is multiplied by its scalar (target mean |forecast| ≈ 10), capped
at ±20, the speeds are averaged with equal weights, and the result is divided by 10 —
a continuous forecast in [−2, 2] per ETF. Inputs are the total-return index; every row t
uses rows <= t only (EWMAs, rolling windows). Scores are unshifted.
"""

from __future__ import annotations

from typing import Any, Dict, Sequence

import pandas as pd

from alpha_research.signals import trace
from alpha_research.signals.bundle import SignalBundle
from alpha_research.signals.registry import signal

FORECAST_CAP = 20.0
# Systematic Trading, appendix B: forecast scalars for EWMAC(fast, 4×fast) and breakout(N)
EWMAC_SCALARS = {2: 20.0, 4: 15.0, 8: 10.6, 16: 7.5, 32: 5.3, 64: 3.75}
BREAKOUT_SCALARS = {10: 0.60, 20: 0.67, 40: 0.70, 80: 0.73, 160: 0.74, 320: 0.74}


def _price_vol(px: pd.DataFrame, span: int) -> pd.DataFrame:
    """Daily volatility in price units: EWMA std of returns × price (rows <= t)."""
    return (
        px.ffill().pct_change(fill_method=None).ewm(span=span, min_periods=span).std()
        * px
    )


def _average(parts: Sequence[pd.DataFrame]) -> pd.DataFrame:
    stacked = pd.concat(parts, keys=range(len(parts)))
    return stacked.groupby(level=1).mean().reindex(parts[0].index) / 10.0


def ewmac(px: pd.DataFrame, fast: int, vol_span: int = 36) -> pd.DataFrame:
    """One EWMAC speed: (EMA_fast − EMA_4fast) / price vol × scalar, capped at ±20."""
    raw = (
        px.ewm(span=fast, min_periods=fast).mean()
        - px.ewm(span=4 * fast, min_periods=4 * fast).mean()
    )
    vol = _price_vol(px, vol_span)
    f = raw / vol.where(vol > 0) * EWMAC_SCALARS[fast]
    return f.clip(-FORECAST_CAP, FORECAST_CAP)


def breakout(px: pd.DataFrame, lookback: int) -> pd.DataFrame:
    """One breakout speed: 40·(p − mid)/(max − min), smoothed (span N/4), × scalar, capped."""
    roll = px.rolling(lookback, min_periods=lookback)
    hi, lo = roll.max(), roll.min()
    rng = (hi - lo).where(hi > lo)
    raw = 40.0 * (px - (hi + lo) / 2.0) / rng
    smooth = raw.ewm(span=max(lookback // 4, 1), min_periods=1).mean()
    smooth = smooth.where(raw.notna())
    return (smooth * BREAKOUT_SCALARS[lookback]).clip(-FORECAST_CAP, FORECAST_CAP)


@signal("ewmac_multi", example_params={"speeds": [2, 4], "vol_span": 10})
def ewmac_multi(bundle: SignalBundle, params: Dict[str, Any]) -> pd.DataFrame:
    """Equal-weight EWMAC over ``speeds`` (default 8, 16, 32, 64 → slow EMAs 32…256)."""
    px = bundle.etf("tr_index")
    speeds = params.get("speeds", [8, 16, 32, 64])
    parts = [ewmac(px, int(s), int(params.get("vol_span", 36))) for s in speeds]
    for s, part in zip(speeds, parts):
        trace.record(f"ewmac_{int(s)}", part)
    return _average(parts)


@signal("breakout_multi", example_params={"lookbacks": [10, 20]})
def breakout_multi(bundle: SignalBundle, params: Dict[str, Any]) -> pd.DataFrame:
    """Equal-weight breakout over ``lookbacks`` (default 20, 40, 80, 160, 320 sessions)."""
    px = bundle.etf("tr_index")
    lookbacks = params.get("lookbacks", [20, 40, 80, 160, 320])
    parts = [breakout(px, int(n)) for n in lookbacks]
    for n, part in zip(lookbacks, parts):
        trace.record(f"breakout_{int(n)}", part)
    return _average(parts)


__all__ = ["breakout", "breakout_multi", "ewmac", "ewmac_multi"]
