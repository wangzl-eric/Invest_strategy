"""Price features over a wide ``date x instrument`` frame (total-return index or close).

Each output row *t* uses input rows <= *t* only: rolling windows and positive
shifts, never ``shift(-k)`` or centred windows.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from alpha_research.signals.registry import feature

TRADING_DAYS = 252


@feature("trailing_return", example_params={"lookback": 60, "skip": 5})
def trailing_return(
    px: pd.DataFrame, lookback: int = 252, skip: int = 21
) -> pd.DataFrame:
    """Return from ``lookback`` to ``skip`` rows ago: ``px[t-skip] / px[t-lookback] - 1``.

    With ``lookback=252, skip=21`` this is the classic 12-1 momentum (the most
    recent month is skipped for its short-term reversal).
    """
    if not 0 <= skip < lookback:
        raise ValueError("need 0 <= skip < lookback")
    return px.shift(skip) / px.shift(lookback) - 1.0


@feature("realized_vol", example_params={"window": 20})
def realized_vol(px: pd.DataFrame, window: int = 63) -> pd.DataFrame:
    """Annualised standard deviation of daily log returns over ``window`` rows."""
    logret = np.log(px).diff()
    return logret.rolling(window, min_periods=window).std() * np.sqrt(TRADING_DAYS)


@feature("ts_zscore", example_params={"window": 30})
def ts_zscore(x: pd.DataFrame, window: int = 252) -> pd.DataFrame:
    """Each column standardised by its own trailing mean and std."""
    roll = x.rolling(window, min_periods=window)
    return (x - roll.mean()) / roll.std()


@feature("xs_rank", example_params={})
def xs_rank(x: pd.DataFrame) -> pd.DataFrame:
    """Cross-sectional percentile rank per date, centred on 0 (range -0.5..0.5)."""
    return x.rank(axis=1, pct=True) - 0.5
