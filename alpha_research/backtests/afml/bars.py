# 2026-12-07: created by researcher afml-etf-meta, goal G48 (RF-TEAM build, non-trial; DX67).
"""Bars and events (AFML ch. 2-3): past-only EWMA volatility, the symmetric CUSUM filter, dollar-value bars.

The arithmetic is G49's (``walk.daily_vol``, ``walk.cusum_events``) and G46's (``triage_g46.dollar_bar_closes``,
generalised here to any input bars and a fixed or trailing threshold), carried over unchanged. G48's re-run checks
that G46's numbers come out bit for bit (``alpha_research/research/themes/afml-etf-meta/build_g48.md``).
"""

from __future__ import annotations

import numpy as np
import pandas as pd

VOL_SPAN = 100  # G49: EWMA span, in input bars (sessions for daily data)
VOL_MIN = 60  # G49: observations before the first volatility value
CUSUM_MULT = (
    3.0  # G49: CUSUM threshold, in units of the volatility known the bar before
)
DOLLAR_MULT = (
    10.0  # G46: a dollar bar holds 10 x the trailing mean dollar value per input bar
)
DOLLAR_WINDOW = 252  # G46: trailing window of that mean, in input bars


def ewma_vol(
    r: pd.Series, span: int = VOL_SPAN, min_periods: int = VOL_MIN
) -> pd.Series:
    """Past-only EWMA standard deviation of log returns (AFML 3.1).

    The value at t uses returns up to t only. Intuition: with span 100 the weight halves about every 35 bars, so a
    volatility jump shows half its size after roughly a month and a half of sessions.
    """
    return r.ewm(span=span, min_periods=min_periods).std()


def cusum_events(r: np.ndarray, sigma: np.ndarray, mult: float = CUSUM_MULT):
    """Symmetric CUSUM filter on log returns (AFML 2.5.2.1).

    The threshold at t is ``mult`` x ``sigma[t - 1]``, the volatility known the bar before, so it is in units of
    past volatility. A bar with a missing return or threshold is skipped and leaves both sums as they were.
    Intuition: at a daily volatility of 1% and ``mult`` 3, an event fires once the upward running sum (floored at
    zero) passes +3%, or the downward one passes -3%, whether in one day or over many.

    Returns (positions, direction +1 / -1, |S| / threshold at the trigger).
    """
    up = down = 0.0
    pos, direction, size = [], [], []
    for t in range(1, len(r)):
        h = mult * sigma[t - 1]
        if not (np.isfinite(h) and h > 0 and np.isfinite(r[t])):
            continue
        up = max(0.0, up + r[t])
        down = min(0.0, down + r[t])
        if up > h:
            pos.append(t)
            direction.append(1)
            size.append(up / h)
            up = 0.0
        elif down < -h:
            pos.append(t)
            direction.append(-1)
            size.append(-down / h)
            down = 0.0
    return np.array(pos, int), np.array(direction, int), np.array(size, float)


def dollar_bars(
    dollar_value,
    start: int = 0,
    threshold: float | None = None,
    mult: float = DOLLAR_MULT,
    window: int = DOLLAR_WINDOW,
) -> np.ndarray:
    """Dollar-value bars (AFML 2.3.1): the input positions at which a bar closes.

    ``dollar_value`` is price x volume per input bar: daily close x volume, or intraday or single-stock bars, so
    any frequency passes in the same way. A bar closes at t when the dollar value summed since the last close
    reaches the threshold: a fixed ``threshold``, or by default ``mult`` x the trailing mean of ``window`` input
    bars (data <= t; no bar closes before the window is full). Missing values add nothing. Summing starts at
    ``start``. Intuition: with the defaults on daily data a bar holds ten average days of trading, so a busy week
    closes a bar sooner than a quiet month.
    """
    dv = np.asarray(dollar_value, float)
    if threshold is None:
        level = pd.Series(dv).rolling(window, min_periods=window).mean().to_numpy()
        scale = mult
    else:
        level = np.full(len(dv), float(threshold))
        scale = 1.0
    closes, cum = [], 0.0
    for t in range(start, len(dv)):
        cum += dv[t] if np.isfinite(dv[t]) else 0.0
        if np.isfinite(level[t]) and level[t] > 0 and cum >= scale * level[t]:
            closes.append(t)
            cum = 0.0
    return np.array(closes, int)


__all__ = ["cusum_events", "dollar_bars", "ewma_vol"]
