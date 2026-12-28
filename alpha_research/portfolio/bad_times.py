"""The four kinds of bad times, by rules fixed before any strategy was looked at (G309).

One source of the stretches for the close-up pages and the basket page. Pure functions: every series is handed
in, nothing is read here.

A *stretch* is the ``pd.DatetimeIndex`` of the sessions whose returns make it up. Its first and last date are
``stretch[0]`` and ``stretch[-1]``; "the day before the stretch" is the session before ``stretch[0]``.

``sessions`` is the market's calendar, not one book's own dates. A book that does not cover a stretch then shows
it as missing (:func:`result_in` gives None) instead of being cut to the days it has. A book may have values on days
the market was shut (futures): those inside a stretch are its days too (:func:`days_of`).

A screen's day runs from one open to the next, so what it is compared with must too (:func:`same_clock`).
"""

from __future__ import annotations

from typing import List, Optional, Sequence, Tuple

import numpy as np
import pandas as pd

STORM_LEVEL = 25.0  # a VIX close above this is a stormy session
STORM_PAD = 10  # sessions added before and after each of them
FLAT = 1e-9  # a month's change smaller than this share of the level is rounding, not a fall
FALL = 0.10  # a stock market fall starts this far under the high
# the high is the highest close of this many sessions, the current one included
HIGH_SESSIONS = 252


def _runs(marked: np.ndarray, sessions: pd.DatetimeIndex) -> List[pd.DatetimeIndex]:
    """Each unbroken run of marked sessions as one stretch."""
    edges = np.flatnonzero(np.diff(np.r_[False, marked, False].astype(int)))
    return [sessions[a:b] for a, b in zip(edges[::2], edges[1::2])]


def recessions(usrec: pd.Series, sessions: pd.DatetimeIndex) -> List[pd.DatetimeIndex]:
    """The sessions of the months with USREC = 1; months in a row are one stretch.

    ``usrec`` is dated by the month it describes, not by its release. The months were announced long after they
    happened, so this rule is for looking back only, and a page that shows it says so.
    """
    months = usrec[usrec == 1].index.to_period("M")
    return _runs(np.asarray(sessions.to_period("M").isin(months)), sessions)


def storms(vix: pd.Series, sessions: pd.DatetimeIndex) -> List[pd.DatetimeIndex]:
    """Every session with a VIX close above 25, with the 10 sessions before and after it.

    Windows that overlap, or follow each other with no session between them, are one stretch. A session with no
    VIX close is not itself stormy. The 10 sessions before a storm were not known to be in it at the time, so this
    too is a rule for looking back.
    """
    hot = np.flatnonzero((vix.reindex(sessions) > STORM_LEVEL).to_numpy())
    marked = np.zeros(len(sessions), dtype=bool)
    for i in hot:
        marked[max(0, i - STORM_PAD) : i + STORM_PAD + 1] = True
    return _runs(marked, sessions)


def crashes(level: pd.Series) -> List[pd.DatetimeIndex]:
    """Stock market falls of 10% or more, each from the session after its high to its low.

    ``level`` is a total-return index, one value a session. A fall starts when a close is 10% or more under the
    highest close of the last 252 sessions; its high is that close (the later one of two equal ones). Its low is
    the lowest close from there until a close is again the highest of the last 252 sessions, or until the data
    end. No other fall starts before that new high. Where fewer than 252 sessions exist, the high is over those.
    The high's own day is not in the stretch: its return led up to the high.
    """
    level = level.dropna()
    values = level.to_numpy(dtype=float)
    out: List[pd.DatetimeIndex] = []
    high: Optional[int] = None  # position of the high of the fall under way
    low = 0
    for i, now in enumerate(values):
        start = max(0, i - HIGH_SESSIONS + 1)
        window = values[start : i + 1]
        top = window.max()
        if high is None:
            # the small slack keeps "exactly 10%" in, whatever the rounding
            if now <= top * (1 - FALL) * (1 + 1e-12):
                high = start + int(np.flatnonzero(window == top)[-1])
                low = high + 1 + int(np.argmin(values[high + 1 : i + 1]))
        elif now >= top:
            out.append(level.index[high + 1 : low + 1])
            high = None
        elif now < values[low]:
            low = i
    if high is not None:
        out.append(level.index[high + 1 : low + 1])
    return out


def months_all_down(
    levels: Sequence[pd.Series],
    sessions: pd.DatetimeIndex,
    through: Optional[pd.Timestamp] = None,
) -> List[pd.DatetimeIndex]:
    """The calendar months in which every one of ``levels`` fell, one stretch a month.

    Each series is a price or index level, dated by when it could be read (the broad dollar index by its release
    date). A month's change is its last value over the month before's last value; a month is left out where either
    is missing for any series, and no change at all is not a fall (a level compounded from returns may miss the old
    one by rounding only, so a change smaller than :data:`FLAT` of the level is none). A month that ends after
    ``through`` (default: the last session) is unfinished and left out.
    """
    through = pd.Timestamp(sessions[-1] if through is None else through)
    down: Optional[pd.Series] = None
    for level in levels:
        known = level.dropna().sort_index()
        last = known.groupby(known.index.to_period("M")).last()
        # NaN where the month before has no value, and a comparison with NaN is False
        before = last.reindex(last.index - 1).to_numpy()
        fell = pd.Series(last.to_numpy() < before * (1.0 - FLAT), index=last.index)
        down = (
            fell if down is None else down & fell.reindex(down.index, fill_value=False)
        )
    if down is None:
        return []
    months = sessions.to_period("M")
    out = []
    for month in down.index[down.to_numpy()]:
        inside = sessions[months == month]
        if len(inside) and month.end_time.normalize() <= through:
            out.append(inside)
    return out


def days_of(
    index: pd.DatetimeIndex,
    stretch: pd.DatetimeIndex,
    sessions: Optional[pd.DatetimeIndex] = None,
) -> pd.DatetimeIndex:
    """A series' own days of a stretch: after the market session before it, up to its last session.

    A day the market was shut on which the series has a value is one of them. Without ``sessions``, or for a stretch
    that starts on the first session, they run from the stretch's own first session.
    """
    keep = index <= stretch[-1]
    if sessions is not None:
        at = sessions.get_loc(stretch[0])
        if at:
            return index[keep & (index > sessions[at - 1])]
    return index[keep & (index >= stretch[0])]


def result_in(
    returns: pd.Series,
    stretch: pd.DatetimeIndex,
    sessions: Optional[pd.DatetimeIndex] = None,
) -> Optional[float]:
    """The total return over ``stretch``, over the series' own days of it (:func:`days_of`).

    None if a session of the stretch is absent or a day has no value: never a part of a stretch.
    """
    if len(stretch) == 0 or not stretch.isin(returns.index).all():
        return None
    part = returns.loc[days_of(returns.index, stretch, sessions)]
    if part.isna().any():
        return None
    return float((1 + part).prod() - 1)


def inside_outside(
    index: pd.DatetimeIndex,
    stretches: Sequence[pd.DatetimeIndex],
    sessions: Optional[pd.DatetimeIndex] = None,
) -> Tuple[pd.DatetimeIndex, pd.DatetimeIndex, List[int]]:
    """A series' days split by the storms: (inside, outside, covered in part).

    ``inside`` are its days of the stretches it covers in full, ``outside`` its days of no stretch. A stretch it
    covers only in part is not used: its days are in neither, and its position in ``stretches`` is in the third list,
    so that it can be named.
    """
    inside, touched, part = index[:0], index[:0], []
    for n, stretch in enumerate(stretches):
        days = days_of(index, stretch, sessions)
        touched = touched.union(days)
        if stretch.isin(index).all():
            inside = inside.union(days)
        elif len(days):
            part.append(n)
    return inside, index.difference(touched), part


def open_to_open(bars: pd.DataFrame) -> pd.Series:
    """The return from the open of the session before to the open of each session, distributions included.

    ``bars`` has ``open``, ``close`` and ``tr_index``. The day's adjustment applies to its open too, as the screens
    book it (``signals.evaluate.adjusted_open``).
    """
    opening = bars["open"] * bars["tr_index"] / bars["close"]
    return opening / opening.shift(1) - 1.0


def same_clock(
    clock: str,
    asset_class: Optional[str],
    by_close: pd.Series,
    by_open: pd.Series,
) -> pd.Series:
    """Of one market series, the one on the book's clock.

    ``clock`` is the hour the book's day ends at (``open`` for a screen, ``close`` otherwise). A screen of futures is
    booked from one settlement to the next, so it is compared close to close.
    """
    if clock not in ("open", "close"):
        raise ValueError(f"unknown clock {clock!r}")
    return by_open if clock == "open" and asset_class != "futures" else by_close
