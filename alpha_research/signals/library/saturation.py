"""Trend-follower capacity saturation (2026-11-06, IDEA-040, research autopilot).

IDEA-040 (*positioning-saturation-one-sided-flow*): when a rule-based trend cohort's
replicated position sits at the extreme of its own trailing range, it has no room left to
add, so its forward flow can only go against the position. The card's "cleaner test" is a
self-built trend proxy per ETF sleeve, not CFTC data.

* ``trend_saturation`` — per ETF, minus the position's location inside its own trailing
  ``range_window``-session high-low range, rescaled to [-1, 1]:
  ``sat = 2·(pos − min)/(max − min) − 1`` and ``score = −sat``. A long replica at the top of
  its range scores −1 (trim), a short replica at the bottom +1. The replicated position is
  Carver's equal-weight EWMAC forecast (``alpha_research.signals.library.trend.ewmac``,
  speeds 8/16/32/64), which is already a vol-scaled risk position, capped at ±2.

Every row t uses rows <= t only (EWMAs, a trailing rolling window); scores are unshifted.
"""

from __future__ import annotations

from typing import Any, Dict

import pandas as pd

from alpha_research.signals import trace
from alpha_research.signals.bundle import SignalBundle
from alpha_research.signals.library.trend import _average, ewmac
from alpha_research.signals.registry import signal

_FAST = {"speeds": [2, 4], "vol_span": 10, "range_window": 40}


def range_location(pos: pd.DataFrame, window: int) -> pd.DataFrame:
    """Location of ``pos`` inside its trailing ``window`` high-low range, in [-1, 1]."""
    roll = pos.rolling(window, min_periods=window)
    hi, lo = roll.max(), roll.min()
    rng = (hi - lo).where(hi > lo)
    return 2.0 * (pos - lo) / rng - 1.0


@signal("trend_saturation", example_params=_FAST)
def trend_saturation(bundle: SignalBundle, params: Dict[str, Any]) -> pd.DataFrame:
    """Minus the replicated trend position's location in its trailing range.

    Params: ``speeds`` (EWMAC fast spans, default 8/16/32/64), ``vol_span`` (36),
    ``range_window`` (sessions in the capacity range, default 252 = the card's one year).
    """
    px = bundle.etf("tr_index")
    speeds = params.get("speeds", [8, 16, 32, 64])
    vol_span = int(params.get("vol_span", 36))
    pos = _average([ewmac(px, int(s), vol_span) for s in speeds])
    trace.record("trend_position", pos)
    return -range_location(pos, int(params.get("range_window", 252)))


__all__ = ["range_location", "trend_saturation"]
