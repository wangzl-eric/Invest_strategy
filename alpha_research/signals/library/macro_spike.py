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


@signal(
    "oil_beta_diffusion",
    example_params={
        "source": "GLD",
        "market": "SPY",
        "beta_window": 63,
        "window": 21,
        "targets": ["SPY", "EEM", "TLT"],
    },
)
def oil_beta_diffusion(bundle: SignalBundle, params: Dict[str, Any]) -> pd.DataFrame:
    """Each target's partial oil beta (controlling for the market) times the oil move.

    IDEA-055 (2026-11-10): score_i,t = b_oil,i,t x (log oil_t - log oil_{t-window}), where
    b_oil is the coefficient on oil in a rolling ``beta_window``-session OLS of the target's
    daily log return on the market's and the oil ETF's daily log returns (rows <= t only,
    full window required). Positive = oil's recent move should lift this market relative to
    the others once the market finishes pricing its own oil exposure. The market ETF's own
    partial oil beta is 0 by construction.
    """
    src = str(params.get("source", "USO")).upper()
    mkt = str(params.get("market", "SPY")).upper()
    win = int(params.get("beta_window", 252))
    tr = bundle.etf("tr_index").reindex(bundle.calendar)
    tr = tr.where(tr > 0)
    rets = np.log(tr).diff()
    o, m = rets[src], rets[mkt]
    kw = {"window": win, "min_periods": win}
    var_m = m.rolling(**kw).var()
    var_o = o.rolling(**kw).var()
    cov_mo = m.rolling(**kw).cov(o)
    det = var_m * var_o - cov_mo**2
    move = np.log(tr[src]) - np.log(tr[src].shift(int(params.get("window", 21))))
    out = {}
    for t in [str(x).upper() for x in params.get("targets", tr.columns)]:
        z = rets[t]
        b_oil = (var_m * o.rolling(**kw).cov(z) - cov_mo * m.rolling(**kw).cov(z)) / det
        out[t] = b_oil * move
    trace.record("oil_move", move.rename("oil_move"))
    score = pd.DataFrame(out, index=tr.index)
    return score.replace([np.inf, -np.inf], np.nan)


__all__ = ["dollar_trend", "oil_beta_diffusion", "oil_shock", "vol_spike"]
