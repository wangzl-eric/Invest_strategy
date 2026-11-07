"""Trend-trigger positioning states (2026-11-05, IDEA-036).

IDEA-036 (*threshold-proximity-dispersion*): across a panel of correlated markets, take
each market's distance to its trend trigger in volatility units and the cross-sectional
dispersion of those distances. Low dispersion means the panel's triggers are aligned, so a
common shock fires same-direction trend flow everywhere at once and is amplified; high
dispersion means the market nearest its trigger absorbs the shock alone.

* ``threshold_dispersion`` — one panel-level column ``THRESH_DISP_PCT``: the expanding
  percentile rank (0–1) of the cross-sectional std of the distance to trigger. Meant to be
  broadcast as a gate over a book (``conditioner.broadcast``); a low value is the
  synchronised state.

The trigger is the level at which Carver's breakout forecast flips sign: the midpoint of the
trailing N-day high-low range (``alpha_research.signals.library.trend.breakout``). Distance
for speed N = ``|p − mid_N| / (σ_d · p · √N)``: the move needed to flip the N-day trigger, in
N-day volatility units (σ_d = EWMA std of daily returns, span ``vol_span``), so every speed
is on one scale. A market's distance is the equal-weight mean over the speeds and is NaN
until every speed exists. Every row t uses rows <= t only (rolling windows, EWMAs, an
expanding rank); scores are unshifted.
"""

from __future__ import annotations

from typing import Any, Dict

import numpy as np
import pandas as pd

from alpha_research.signals import trace
from alpha_research.signals.bundle import SignalBundle
from alpha_research.signals.registry import signal

_FAST = {"lookbacks": [10, 20], "vol_span": 10, "min_names": 3, "min_periods": 60}


def trigger_distance(px: pd.DataFrame, lookback: int, vol_span: int) -> pd.DataFrame:
    """Unsigned distance to the N-day breakout trigger (range midpoint), in N-day vols."""
    roll = px.rolling(lookback, min_periods=lookback)
    mid = (roll.max() + roll.min()) / 2.0
    vol = px.pct_change(fill_method=None).ewm(span=vol_span, min_periods=vol_span).std()
    scale = (vol * px * np.sqrt(lookback)).where(vol > 0)
    return (px - mid).abs() / scale


@signal("threshold_dispersion", example_params=_FAST)
def threshold_dispersion(bundle: SignalBundle, params: Dict[str, Any]) -> pd.DataFrame:
    """Expanding percentile of the cross-sectional std of distance-to-trigger.

    Params: ``panel`` (tickers; default every ETF in the bundle), ``lookbacks`` (default the
    Carver breakout speeds 20/40/80/160/320), ``vol_span`` (36), ``min_names`` (markets
    needed for a dispersion, 12), ``min_periods`` (sessions before the rank exists, 252).
    Column ``THRESH_DISP_PCT``.
    """
    px = bundle.etf("tr_index")
    panel = params.get("panel")
    if panel:
        px = px.reindex(columns=[str(t).upper() for t in panel])
    lookbacks = [int(n) for n in params.get("lookbacks", [20, 40, 80, 160, 320])]
    vol_span = int(params.get("vol_span", 36))
    parts = [trigger_distance(px, n, vol_span) for n in lookbacks]
    dist = sum(parts) / len(parts)  # NaN unless every speed exists
    dist = dist.replace([np.inf, -np.inf], np.nan)
    n_live = dist.notna().sum(axis=1)
    disp = dist.std(axis=1, ddof=1).where(n_live >= int(params.get("min_names", 12)))
    trace.record("trigger_distance", dist)
    trace.record("dispersion", disp.rename("dispersion"))
    pct = disp.expanding(min_periods=int(params.get("min_periods", 252))).rank(pct=True)
    # the expanding rank counts NaN rows toward min_periods only once values exist
    return pct.where(disp.notna()).to_frame("THRESH_DISP_PCT")


__all__ = ["threshold_dispersion", "trigger_distance"]
