"""Scheduled macro-announcement windows in ETFs (IDEA-075; spec G69, EDA G67, 2026-12-07).

The card (macro-announcement-days-pay-the-risk-bearer): a scheduled FOMC decision, CPI release
or payroll release resolves macro risk that every risky asset carries, at a time known in
advance, and whoever holds the asset through the release is paid for bearing it (Savor &
Wilson 2013; Lucca & Moench 2015). The score marks the sessions ``t`` whose screen label, the
open-to-open return from the t+1 open to the t+2 open, holds a release. The release clock
places each window:

* released **before the open** (``before_open``; CPI and payrolls, 08:30 New York): the
  reaction lands in the overnight gap into the release day D, so the window is the return
  from the open of the session before D to D's open. That is the label of ``t`` two sessions
  before D.
* released **during the session** (``during_session``; FOMC decisions, 14:00 or 14:15 New
  York): the window is the return from D's open to the next open, the label of ``t`` one
  session before D.

A release on a day without a session (a payroll Friday that is a market holiday) belongs to
the first session after it, whose opening gap carries it. The score is 1 on a window and 0
otherwise, the same for every ETF (one calendar); NaN where the ETF has no bar.

Control, fixed in the spec before any return was read for it (G69): the score is NaN (not
read by the screen, flat in its book) on the sessions ``t`` whose label starts in the
month-end window, where the next weekday after ``t`` is one of the last ``month_end_last``
or first ``month_end_first`` weekdays of its month. This is the rule of the IDEA-074 spec
(``auction_cycle.month_end_sessions``, G65), so the theme's two specs drop the same days.
Bond and balanced funds rebalance there, and 35% of the FOMC sessions fall inside it (EDA
P8).

Point in time: the calendar is the ``macro_calendar`` input, every scheduled release dated
five weekdays before it (``quant_data.research``). The score at ``t`` reads only releases one
or two sessions after ``t``. Which weekdays are sessions comes from the bundle's bar dates,
standing in for the exchange holiday calendar, which is published years ahead. After the
last bar the next weekdays are used: a holiday there is not in the bundle, and the scores
that reach past the last bar have no label yet. Scores are unshifted.
"""

from __future__ import annotations

from typing import Any, Dict, List

import numpy as np
import pandas as pd

from alpha_research.signals import trace
from alpha_research.signals.bundle import SignalBundle
from alpha_research.signals.registry import signal

CALENDAR = "macro_calendar"
_EPOCH = pd.Timestamp("1970-01-01")
#: Sessions from the score's date ``t`` to the release session, by release clock.
SESSIONS_AHEAD = {"before_open": 2, "during_session": 1}
#: Weekdays appended after the bundle's last bar (the windows reach two sessions ahead).
_TAIL_WEEKDAYS = 10


def release_days(bundle: SignalBundle, kinds: List[str]) -> pd.DatetimeIndex:
    """Release days of ``kinds`` known to the bundle (sorted, unique)."""
    if not kinds:
        return pd.DatetimeIndex([])
    day = bundle.get(CALENDAR, "event_day")
    missing = [k for k in kinds if k not in day.columns]
    if missing:
        raise KeyError(
            f"{CALENDAR} has no {missing}; the spec's input must list every kind its "
            f"params name (have {sorted(day.columns)})"
        )
    values = np.concatenate([day[k].dropna().to_numpy(dtype=float) for k in kinds])
    days = _EPOCH + pd.to_timedelta(np.unique(values), unit="D")
    return pd.DatetimeIndex(days).sort_values()


def window_flags(
    sessions: pd.DatetimeIndex, days: pd.DatetimeIndex, ahead: int
) -> np.ndarray:
    """1.0 on each session ``t`` that sits ``ahead`` sessions before a release's session."""
    flag = np.zeros(len(sessions))
    if len(sessions) == 0 or len(days) == 0:
        return flag
    tail = pd.bdate_range(
        sessions[-1] + pd.offsets.BDay(1), periods=_TAIL_WEEKDAYS
    ).normalize()
    ext = sessions.normalize().append(tail)
    pos = ext.searchsorted(days.normalize())  # the first session on or after each day
    t = pos[pos < len(ext)] - ahead
    t = t[(t >= 0) & (t < len(sessions))]
    flag[np.unique(t)] = 1.0
    return flag


def month_end_sessions(sessions: pd.DatetimeIndex, last: int, first: int) -> np.ndarray:
    """True where the next weekday after ``t`` is one of the last ``last`` or first
    ``first`` weekdays of its month (the IDEA-074 spec's control, G65)."""
    if last <= 0 and first <= 0:
        return np.zeros(len(sessions), dtype=bool)
    nxt = (sessions + pd.offsets.BDay(1)).normalize()
    d = nxt.to_numpy().astype("datetime64[D]")
    month_start = nxt.to_period("M").to_timestamp().to_numpy().astype("datetime64[D]")
    month_end = (nxt + pd.offsets.MonthEnd(0)).to_numpy().astype("datetime64[D]")
    after = np.busday_count(
        d + np.timedelta64(1, "D"), month_end + np.timedelta64(1, "D")
    )  # weekdays left in the month after it
    before = np.busday_count(month_start, d)  # weekdays of the month before it
    return (after <= last - 1) | (before <= first - 1)


_EXAMPLE = {
    "before_open": ["CPI", "NFP"],
    "during_session": ["FOMC"],
    "month_end_last": 3,
    "month_end_first": 2,
}


@signal(
    "macro_announcement_window",
    inputs=("etf_bars", CALENDAR),
    example_params=_EXAMPLE,
)
def macro_announcement_window(
    bundle: SignalBundle, params: Dict[str, Any]
) -> pd.DataFrame:
    """1 on the sessions whose next-open label holds a scheduled macro release, else 0.

    Params: ``before_open`` and ``during_session`` (kinds of the ``macro_calendar`` input
    by release clock; either may be empty), ``month_end_last`` / ``month_end_first``
    (weekdays of the month-end control; 0 and 0 turn it off).
    """
    sessions = bundle.calendar
    flag = np.zeros(len(sessions))
    for clock, ahead in SESSIONS_AHEAD.items():
        kinds = [str(k).upper() for k in params.get(clock) or []]
        flag = np.maximum(
            flag, window_flags(sessions, release_days(bundle, kinds), ahead)
        )
    window = pd.Series(flag, index=sessions)
    trace.record("window", window.copy())

    last = int(params.get("month_end_last", 0))
    first = int(params.get("month_end_first", 0))
    blocked = month_end_sessions(sessions, last, first)
    trace.record("blocked_by_month_end", pd.Series(blocked, index=sessions))
    window[blocked] = np.nan

    traded = bundle.etf("tr_index").reindex(index=sessions)
    scores = pd.DataFrame(
        np.repeat(window.to_numpy()[:, None], traded.shape[1], axis=1),
        index=sessions,
        columns=traded.columns,
    )
    return scores.where(traded.notna())
