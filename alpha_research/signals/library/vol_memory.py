"""Two-speed volatility estimates for sizing (2026-11-07, research autopilot, IDEA-048).

IDEA-048 says volatility mean-reverts at two speeds — a shock fades in days to weeks while the
regime it belongs to lasts about a year — so a single-window estimate is too slow for spikes and
too fast to remember the regime. The standard practitioner fix is Carver's blended ("mixed")
volatility: 70% of a fast EWMA estimate plus 30% of its own long-run (10-year) average.

``vol_blend_ratio`` turns that into a per-instrument conditioner for a book sized on a plain
``window``-day realised vol: ratio = sigma_window / sigma_blend. Multiplying a book's weights by
the ratio re-sizes each position as if it had been sized on the blended estimate instead.
Every row t uses rows <= t only (EWMA, rolling and expanding windows are causal).
"""

from __future__ import annotations

from typing import Any, Dict

import numpy as np
import pandas as pd

from alpha_research.signals.bundle import SignalBundle
from alpha_research.signals.features.price import TRADING_DAYS, realized_vol
from alpha_research.signals.registry import signal


def blended_vol(
    px: pd.DataFrame,
    span: int = 35,
    slow_days: int = 2520,
    slow_weight: float = 0.3,
    min_periods: int = 252,
) -> pd.DataFrame:
    """Carver mixed vol: (1 - w) * EWMA(span) vol + w * trailing mean of that vol over
    ``slow_days`` rows (expanding until ``slow_days`` exist, NaN before ``min_periods``).
    """
    logret = np.log(px).diff()
    fast = logret.ewm(span=span, min_periods=span).std() * np.sqrt(TRADING_DAYS)
    slow = fast.rolling(slow_days, min_periods=min_periods).mean()
    return (1.0 - slow_weight) * fast + slow_weight * slow


@signal(
    "vol_blend_ratio",
    example_params={"window": 21, "span": 10, "slow_days": 120, "min_periods": 30},
)
def vol_blend_ratio(bundle: SignalBundle, params: Dict[str, Any]) -> pd.DataFrame:
    """Per instrument: plain ``window``-day realised vol over the Carver blended vol.

    > 1 means the plain estimate is above the two-speed one, so a book sized on the plain vol
    holds less than the blend would; < 1 the reverse. Columns are the ``panel`` instruments
    (default: every ETF in the bundle).
    """
    px = bundle.etf("tr_index")
    panel = params.get("panel")
    if panel:
        px = px[[c for c in panel if c in px.columns]]
    plain = realized_vol(px, int(params.get("window", 63)))
    blend = blended_vol(
        px,
        span=int(params.get("span", 35)),
        slow_days=int(params.get("slow_days", 2520)),
        slow_weight=float(params.get("slow_weight", 0.3)),
        min_periods=int(params.get("min_periods", 252)),
    )
    ratio = plain / blend.where(blend > 0)
    return ratio.replace([np.inf, -np.inf], np.nan)


__all__ = ["blended_vol", "vol_blend_ratio"]
