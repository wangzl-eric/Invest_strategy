"""VIX futures term structure from per-contract settles, used to verify the VX and VIX ETP data against each other (G117).

A VIX ETP holds a daily-rolling mix of VIX futures that an S&P index defines, so its daily return must match the
return of that mix computed from the exchange's settles. If it does, both datasets are right on the days compared; a
wrong split ratio, a wrong leverage date or a bad settle shows as a gap. This module only computes; the checks and
their thresholds are in :mod:`verify_cboe` and :mod:`verify_vix_etp`. It is not a research signal.

Index rule (S&P 500 VIX Short-Term and Mid-Term Futures indices). The roll runs from the close of the session before
one monthly expiry to the close of the session before the next, ``dt`` sessions; with ``dr`` of them still to come,
the first contract keeps the share ``dr/dt`` of the NUMBER of contracts and the second has the rest: all in the first
at the start, all in the second at the end. The mid-term index holds a third each in the fifth and sixth contract and
moves the last third from the fourth to the seventh. A day's return is the value change of the basket set the day
before. Source for the contract weights, their 1-to-0 path and the mid-term basket: Avellaneda and Papanicolaou,
"Statistics of VIX Futures and Applications to Trading Volatility Exchange-Traded Products" (2017), sections 3.2 and
3.3 (S&P's own methodology page refuses automated access, so it was not read). The interest the indices earn on the
cash is left out (about 0.02% a day at 5%).
"""

from __future__ import annotations

from typing import Optional

import numpy as np
import pandas as pd

SHORT_TERM = "short"
MID_TERM = "mid"


def cfe_sessions(start: pd.Timestamp, end: pd.Timestamp) -> pd.DatetimeIndex:
    """Trading sessions of the Cboe Futures Exchange (exchange_calendars' XCBF), naive dates."""
    import exchange_calendars as xcals

    start, end = pd.Timestamp(start), pd.Timestamp(end)
    cal = xcals.get_calendar(
        "XCBF",
        start=str((start - pd.Timedelta(days=10)).date()),
        end=str((end + pd.Timedelta(days=10)).date()),
    )
    return cal.sessions_in_range(str(start.date()), str(end.date())).tz_localize(None)


def monthly_settles(
    vx: pd.DataFrame, sessions: Optional[pd.DatetimeIndex] = None
) -> pd.DataFrame:
    """Settles of the monthly contracts: one row per session, one column per expiry.

    With ``sessions`` every session is a row, so a missing one stays a gap and no return is ever taken across it.
    """
    monthly = vx[vx["duration_type"] == "M"]
    wide = monthly.pivot(
        index="trade_date", columns="expiry", values="settle"
    ).sort_index()
    wide.columns = pd.DatetimeIndex(wide.columns)
    wide = wide[sorted(wide.columns)]
    return wide if sessions is None else wide.reindex(sessions)


def nth_contract(wide: pd.DataFrame, n: int) -> pd.Series:
    """Settle of the n-th monthly contract, counting expiries after each session (``n=1`` is the front, VX1)."""
    values = wide.to_numpy(dtype="float64")
    first = wide.columns.searchsorted(wide.index, side="right")
    column = first + n - 1
    out = np.full(len(wide), np.nan)
    inside = column < values.shape[1]
    out[inside] = values[np.flatnonzero(inside), column[inside]]
    return pd.Series(out, index=wide.index, name=f"VX{n}")


def index_returns(wide: pd.DataFrame, kind: str) -> pd.Series:
    """Daily returns of the S&P 500 VIX Short-Term (``short``) or Mid-Term (``mid``) Futures index from settles.

    ``wide`` must have one row per session (:func:`monthly_settles` with ``sessions``). A day is missing when a
    settle it needs is missing.
    """
    expiries = wide.columns
    calendar = cfe_sessions(wide.index[0], expiries[-1])
    roll = (
        calendar.searchsorted(expiries, side="left") - 1
    )  # last session before each expiry
    day = calendar.get_indexer(wide.index)
    # period k runs [roll[k-1], roll[k]); the contract expiring at k is the first one held in it
    k = np.searchsorted(roll, day, side="right")
    ok = (k >= 1) & (k < len(roll))
    this, last = np.minimum(k, len(roll) - 1), np.maximum(k - 1, 0)
    dt = np.where(ok, roll[this] - roll[last], np.nan)
    dr = np.where(ok, roll[this] - day, np.nan)
    share = dr / dt
    third = np.full_like(share, 1 / 3)
    legs = (
        ((0, share), (1, 1 - share))
        if kind == SHORT_TERM
        else ((3, share / 3), (4, third), (5, third), (6, (1 - share) / 3))
    )
    # number of contracts x settle, for the basket set at t-1: its value at t-1 and at t
    values = wide.to_numpy(dtype="float64")
    before, after = np.zeros(len(wide) - 1), np.zeros(len(wide) - 1)
    for step, weight in legs:
        held = weight[:-1]
        col = k[:-1] + step
        row = np.flatnonzero(ok[:-1] & (col < values.shape[1]))
        for total, shift in ((before, 0), (after, 1)):
            price = np.full(len(held), np.nan)
            price[row] = values[row + shift, col[row]]
            total += np.where(held == 0, 0.0, held * price)
    ret = np.full(len(wide), np.nan)
    ret[1:] = after / before - 1
    return pd.Series(ret, index=wide.index, name=f"sp500_vix_{kind}_term_index")
