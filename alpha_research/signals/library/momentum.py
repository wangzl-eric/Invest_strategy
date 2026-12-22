"""Momentum signals on the ETF lake's total-return index."""

from __future__ import annotations

from typing import Any, Dict

import numpy as np
import pandas as pd

from alpha_research.signals import trace
from alpha_research.signals.bundle import SignalBundle
from alpha_research.signals.features.price import realized_vol, trailing_return, xs_rank
from alpha_research.signals.registry import signal

_FAST = {"lookback": 60, "skip": 5, "vol_window": 20}


@signal("tsmom_12_1", example_params=_FAST)
def tsmom_12_1(bundle: SignalBundle, params: Dict[str, Any]) -> pd.DataFrame:
    """Time-series momentum: the 12-1 total return over its realised vol.

    Moskowitz, Ooi & Pedersen (2012) trade the sign of the trailing 12-month
    return scaled by inverse volatility; the continuous score keeps the
    magnitude: ``r(t-252, t-21) / sigma_63(t)``. ``kind: direction`` manifests
    can use ``sign_only: true``. Scores are unshifted (known after the close of t).
    """
    tr = bundle.etf("tr_index")
    mom = trailing_return(tr, params.get("lookback", 252), params.get("skip", 21))
    vol = realized_vol(tr, params.get("vol_window", 63))
    score = mom / vol.where(vol > 0)
    trace.record("momentum_12_1", mom)
    trace.record("realized_vol", vol)
    return np.sign(score) if params.get("sign_only", False) else score


@signal("xsmom_12_1", example_params={"lookback": 60, "skip": 5})
def xsmom_12_1(bundle: SignalBundle, params: Dict[str, Any]) -> pd.DataFrame:
    """Cross-sectional 12-1 momentum: the centred rank of the trailing return."""
    tr = bundle.etf("tr_index")
    mom = trailing_return(tr, params.get("lookback", 252), params.get("skip", 21))
    return xs_rank(mom)


def _winners_minus_losers(
    tr: pd.DataFrame, earlier: pd.DataFrame, sessions: int, min_names: int
) -> pd.Series:
    """Top third's minus bottom third's equal-weight total return over ``sessions`` rows to t.

    The thirds are ``earlier`` (the momentum known ``sessions`` rows ago) among the funds
    that also have the return; ties go by column order. NaN with fewer than ``min_names``.
    """
    ret = tr / tr.shift(sessions) - 1.0
    have = earlier.notna() & ret.notna()
    n = have.sum(axis=1)
    k = n // 3
    place = earlier.where(have).rank(axis=1, method="first")  # 1 = weakest
    top = ret.where(place.gt(n - k, axis=0)).mean(axis=1)
    bottom = ret.where(place.le(k, axis=0)).mean(axis=1)
    return (top - bottom).where(n >= min_names)


@signal(
    "xsmom_12_1_after_gain",
    example_params={
        "lookback": 60,
        "skip": 5,
        "spread_sessions": 10,
        "min_names": 3,
    },
)
def xsmom_12_1_after_gain(bundle: SignalBundle, params: Dict[str, Any]) -> pd.DataFrame:
    """12-1 momentum's centred rank, only while last year's winners have just beaten the losers.

    IDEA-070. F(t) is the return over the last 21 sessions of the top third by the
    momentum of t-21, minus the bottom third's (at least 15 funds). F(t) > 0 gives the
    rank; otherwise no fund has a score that day, so the book is flat. With ``first_score``
    (a date) the frame starts there: earlier prices feed the windows but give no row, so
    the screen measures the signal and its baselines over the same days.
    """
    tr = bundle.etf("tr_index")
    mom = trailing_return(tr, params.get("lookback", 252), params.get("skip", 21))
    sessions = params.get("spread_sessions", 21)
    spread = _winners_minus_losers(
        tr, mom.shift(sessions), sessions, params.get("min_names", 15)
    )
    trace.record("momentum_12_1", mom)
    trace.record("winners_minus_losers", spread.to_frame("spread"))
    score = xs_rank(mom)
    score.loc[~(spread > 0)] = np.nan
    if params.get("first_score"):
        score = score.loc[score.index >= pd.Timestamp(params["first_score"])]
    return score
