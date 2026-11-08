"""Broadcast macro-state scores: dollar trend and volatility spikes (2026-11-08, research autopilot).

Two single-series signals, each broadcast as the same score on every target ETF:

* ``dollar_trend`` (IDEA-051, *dollar-tightens-the-rest-of-the-world*) — minus the
  ``window``-session log change of the broad trade-weighted dollar (FRED DTWEXBGS). Positive =
  the dollar has been falling, which loosens dollar funding for non-US borrowers; the card
  predicts higher forward returns on non-US equity and EM debt ETFs.
* ``vol_spike`` (IDEA-052, *vol-spike-sellers-overshoot*) — log of VIX (FRED VIXCLS) over its
  own trailing ``window``-session median. Positive = implied vol above its normal level, when
  rule-based de-leveraging has sold equities regardless of value; the card predicts higher
  forward equity returns as the overshoot recovers.

* ``oil_shock`` (IDEA-054, *oil-shocks-reach-equities-slowly*, added later the same day) —
  minus the ``window``-session log change of an oil ETF (USO). Positive = oil has fallen; the
  card predicts higher forward returns on the equity markets of oil consumers.

Each FRED series is forward-filled on its own availability dates (the PIT layer has already
moved it to the date it was published), so every row t uses only values published by t.
Scores are unshifted.
"""

from __future__ import annotations

from typing import Any, Dict, List

import numpy as np
import pandas as pd

from alpha_research.signals import trace
from alpha_research.signals.bundle import SignalBundle
from alpha_research.signals.registry import signal


def _series_on_calendar(bundle: SignalBundle, series_id: str) -> pd.Series:
    """One FRED series forward-filled onto the trading calendar (causal)."""
    macro = bundle.macro()[[series_id]]
    cal = bundle.calendar
    return macro.reindex(cal.union(macro.index)).ffill().reindex(cal)[series_id]


def _broadcast(
    bundle: SignalBundle, score: pd.Series, params: Dict[str, Any]
) -> pd.DataFrame:
    targets: List[str] = [
        str(t).upper() for t in params.get("targets", bundle.etf().columns)
    ]
    return pd.DataFrame({t: score for t in targets}, index=score.index)


@signal("dollar_trend", example_params={"series": "DTB3", "window": 21})
def dollar_trend(bundle: SignalBundle, params: Dict[str, Any]) -> pd.DataFrame:
    """Minus the ``window``-session log change of ``series`` (default DTWEXBGS, window 63)."""
    level = _series_on_calendar(bundle, str(params.get("series", "DTWEXBGS")))
    level = level.where(level > 0)
    score = -(np.log(level) - np.log(level.shift(int(params.get("window", 63)))))
    trace.record("dollar_level", level.rename("dollar_level"))
    return _broadcast(bundle, score.replace([np.inf, -np.inf], np.nan), params)


@signal("vol_spike", example_params={"series": "DTB3", "window": 21})
def vol_spike(bundle: SignalBundle, params: Dict[str, Any]) -> pd.DataFrame:
    """log(VIX / its trailing ``window``-session median) (default VIXCLS, window 252).

    The median uses rows <= t (including t), with a full window required.
    """
    level = _series_on_calendar(bundle, str(params.get("series", "VIXCLS")))
    level = level.where(level > 0)
    window = int(params.get("window", 252))
    median = level.rolling(window, min_periods=window).median()
    score = np.log(level / median)
    trace.record("vix_level", level.rename("vix_level"))
    return _broadcast(bundle, score.replace([np.inf, -np.inf], np.nan), params)


@signal(
    "oil_shock",
    example_params={"source": "GLD", "window": 21, "targets": ["SPY", "EEM"]},
)
def oil_shock(bundle: SignalBundle, params: Dict[str, Any]) -> pd.DataFrame:
    """Minus the ``window``-session log change of an oil ETF's price (default USO, 21).

    IDEA-054 (2026-11-08): positive = oil has fallen. Uses the ETF's total-return index, so
    rows <= t only; broadcast as the same score on every target.
    """
    src = str(params.get("source", "USO")).upper()
    level = bundle.etf("tr_index")[src].reindex(bundle.calendar)
    level = level.where(level > 0)
    score = -(np.log(level) - np.log(level.shift(int(params.get("window", 21)))))
    trace.record("oil_level", level.rename("oil_level"))
    return _broadcast(bundle, score.replace([np.inf, -np.inf], np.nan), params)


__all__ = ["dollar_trend", "oil_shock", "vol_spike"]
