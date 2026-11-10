"""Calendar return seasonality signals (2026-11-10, IDEA-056).

An asset's return over a stretch of the calendar tends to repeat in the same stretch of later
years (Heston & Sadka 2008 for stocks; Keloharju, Linnainmaa & Nyberg 2016 across countries,
commodities and asset classes). Read as seasonal variation in a priced risk, the same window a
year earlier, two years earlier, ... carries information about the coming window.

* ``same_window_seasonality`` — for each asset, the mean log return over the ``window``
  sessions that followed date t in each of the previous years (lags of ``year`` sessions,
  up to ``max_years``, at least ``min_years`` required), minus the asset's average
  ``window``-session log return over the same span of years. Subtracting the all-window
  average removes each asset's own drift, so the score is the seasonal part only.

Only closes up to t are read: the latest lagged window ends at t - year + window <= t. The
score is known after the close of t and is never pre-shifted.
"""

from __future__ import annotations

from typing import Any, Dict

import numpy as np
import pandas as pd

from alpha_research.signals import trace
from alpha_research.signals.bundle import SignalBundle
from alpha_research.signals.registry import signal


@signal(
    "same_window_seasonality",
    example_params={
        "year": 63,
        "window": 21,
        "max_years": 6,
        "min_years": 2,
        "targets": ["SPY", "EEM", "TLT"],
    },
)
def same_window_seasonality(
    bundle: SignalBundle, params: Dict[str, Any]
) -> pd.DataFrame:
    """Same-calendar-window mean return in earlier years, net of the asset's own average.

    IDEA-056: s_i,t = (1/K) sum_k [L_i(t - k*Y + W) - L_i(t - k*Y)]
                      - W * [L_i(t) - L_i(t - K*Y)] / (K*Y),
    with L the log total-return index, Y = ``year`` sessions, W = ``window`` sessions and K
    the number of lags k = 1..``max_years`` whose window is fully observed (K >= ``min_years``,
    else NaN). The second term is the average W-session log return over the K years, so the
    score is the seasonal excess, not the drift.
    """
    year = int(params.get("year", 252))
    win = int(params.get("window", 21))
    kmax = int(params.get("max_years", 20))
    kmin = int(params.get("min_years", 5))
    if win >= year:
        raise ValueError("window must be shorter than year")
    tr = bundle.etf("tr_index").reindex(bundle.calendar)
    tr = tr.where(tr > 0)
    targets = [str(x).upper() for x in params.get("targets", tr.columns)]
    logp = np.log(tr[targets])

    seas_sum = pd.DataFrame(0.0, index=logp.index, columns=targets)
    count = pd.DataFrame(0, index=logp.index, columns=targets)
    span_start = pd.DataFrame(np.nan, index=logp.index, columns=targets)
    for k in range(1, kmax + 1):
        lagged = logp.shift(k * year - win) - logp.shift(k * year)
        ok = lagged.notna()
        seas_sum = seas_sum + lagged.fillna(0.0)
        count = count + ok.astype(int)
        # the drift span reaches back to the oldest lag in use; lags are consecutive because
        # an instrument's history only starts once, so k counts are contiguous from 1
        span_start = span_start.where(~ok, logp.shift(k * year))
    seasonal = seas_sum / count.where(count > 0)
    drift = win * (logp - span_start) / (count * year).where(count > 0)
    score = (seasonal - drift).where(count >= kmin)
    trace.record("n_years", count.mean(axis=1).rename("n_years"))
    return score.replace([np.inf, -np.inf], np.nan)


__all__ = ["same_window_seasonality"]
