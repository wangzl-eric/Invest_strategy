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
the first scheduled session after it, whose opening gap carries it. The score is 1 on a window
and 0 otherwise, the same for every ETF (one calendar); NaN where the ETF has no bar.

Control, fixed in the spec before any return was read for it (G69): the score is NaN (not
read by the screen, flat in its book) on the sessions ``t`` whose label starts in the
month-end window, where the next weekday after ``t`` is one of the last ``month_end_last``
or first ``month_end_first`` weekdays of its month. This is the rule of the IDEA-074 spec
(``auction_cycle.month_end_sessions``, G65), so the theme's two specs drop the same days.
Bond and balanced funds rebalance there, and 35% of the FOMC sessions fall inside it (EDA
P8).

Point in time: the calendar is the ``macro_calendar`` input, every scheduled release dated
five weekdays before it (``quant_data.research``). Which days after ``t`` are sessions comes
from the exchange's schedule as published ahead (``forward_calendar: nyse_scheduled``, the
only value): weekdays less the NYSE's regular holidays, from the ``exchange_calendars`` XNYS
rules. The bars after ``t`` never place a window: the G69 pre-check held the first spec,
whose windows were found among the ETF bar dates, so a score changed when later bars were
removed (29 of 6,475 rows to 2025-09-30). Unscheduled closures (11 to 14 September 2001,
the days of mourning in 2004, 2007, 2018 and 2025, Hurricane Sandy in 2012) were not known
ahead: a window the schedule puts on one has no bar and is lost, and a release after one is
placed as the schedule placed it. Two scheduled sessions span at most three weekdays and a
release is known five weekdays ahead, so every release that places a window at ``t`` is
already in the bundle at ``t``. Scores are unshifted.
"""

from __future__ import annotations

import functools
from typing import Any, Dict, List

import numpy as np
import pandas as pd

from alpha_research.signals import trace
from alpha_research.signals.bundle import SignalBundle
from alpha_research.signals.library.auction_cycle import month_end_sessions
from alpha_research.signals.registry import signal

CALENDAR = "macro_calendar"
_EPOCH = pd.Timestamp("1970-01-01")
#: Sessions from the score's date ``t`` to the release session, by release clock.
SESSIONS_AHEAD = {"before_open": 2, "during_session": 1}
#: ``forward_calendar`` values: the exchange whose published schedule places the windows.
FORWARD_CALENDARS = {"nyse_scheduled": "XNYS"}
#: Days of schedule kept either side of the bars and releases (a window sits at most three
#: weekdays before its release).
_PAD_DAYS = 14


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


def scheduled_sessions(
    start: str | pd.Timestamp, end: str | pd.Timestamp, exchange: str = "XNYS"
) -> pd.DatetimeIndex:
    """Sessions as the exchange schedules them ahead: weekdays less its regular holidays.

    Unscheduled closures (``exchange_calendars``' ad hoc holidays, such as 11 September 2001
    or a national day of mourning) are left in: nobody could know them ahead.
    """
    start, end = pd.Timestamp(start).normalize(), pd.Timestamp(end).normalize()
    holidays = _regular_holidays(exchange, start.year, end.year)
    return pd.bdate_range(start, end).difference(holidays)


@functools.lru_cache(maxsize=16)
def _regular_holidays(
    exchange: str, first_year: int, last_year: int
) -> pd.DatetimeIndex:
    import exchange_calendars as xcals

    rules = xcals.get_calendar(exchange).regular_holidays
    days = rules.holidays(f"{first_year}-01-01", f"{last_year}-12-31")
    return pd.DatetimeIndex(days).normalize()


def window_flags(
    sessions: pd.DatetimeIndex,
    days: pd.DatetimeIndex,
    ahead: int,
    schedule: pd.DatetimeIndex,
) -> np.ndarray:
    """1.0 on each session ``t`` that the schedule puts ``ahead`` sessions before a release.

    ``schedule`` (scheduled sessions, covering every release) places the windows; ``sessions``
    (the bar dates) only says where a score is written. A release on a day off belongs to
    the first scheduled session after it; a window on a scheduled day without a bar is lost.
    """
    flag = np.zeros(len(sessions))
    if len(sessions) == 0 or len(days) == 0:
        return flag
    pos = schedule.searchsorted(
        days.normalize()
    )  # the first scheduled session on or after
    t = pos[pos < len(schedule)] - ahead
    flag[sessions.normalize().isin(schedule[t[t >= 0]])] = 1.0
    return flag


_EXAMPLE = {
    "before_open": ["CPI", "NFP"],
    "during_session": ["FOMC"],
    "forward_calendar": "nyse_scheduled",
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
    by release clock; either may be empty), ``forward_calendar`` (``nyse_scheduled``: the
    schedule that says which days after ``t`` are sessions), ``month_end_last`` /
    ``month_end_first`` (weekdays of the month-end control; 0 and 0 turn it off).
    """
    forward = params.get("forward_calendar")
    if forward not in FORWARD_CALENDARS:
        raise ValueError(
            f"forward_calendar must be one of {sorted(FORWARD_CALENDARS)}, got {forward!r}: "
            "the sessions after t come from the published schedule, never from the bars "
            "after t"
        )
    sessions = bundle.calendar
    by_clock = {
        clock: release_days(bundle, [str(k).upper() for k in params.get(clock) or []])
        for clock in SESSIONS_AHEAD
    }
    flag = np.zeros(len(sessions))
    every = pd.DatetimeIndex(np.concatenate([d.to_numpy() for d in by_clock.values()]))
    if len(sessions) and len(every):
        pad = pd.Timedelta(days=_PAD_DAYS)
        schedule = scheduled_sessions(
            min(sessions[0], every.min()) - pad,
            max(sessions[-1], every.max()) + pad,
            FORWARD_CALENDARS[forward],
        )
        for clock, ahead in SESSIONS_AHEAD.items():
            flag = np.maximum(
                flag, window_flags(sessions, by_clock[clock], ahead, schedule)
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
