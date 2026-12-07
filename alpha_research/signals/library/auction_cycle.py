"""Treasury auction cycle in Treasury ETFs (IDEA-074; spec G65, EDA G62, 2026-12-07).

The card (treasury-auction-supply-pays-the-liquidity-provider): the Treasury sells a fixed
amount of each note and bond on a date it announces a few sessions ahead, whatever the price.
Primary dealers carry what end investors do not take at once and ask a concession for it: the
auctioned maturity cheapens over the sessions before the auction and recovers over the sessions
after it. The score is a calendar, the one the EDA's P7 looks read
(``knowledge/studies/2026-12-07_eda_idea074_treasury_auction_cycle/eda_plan.md``):

* ``-1`` on the ``window`` sessions before an auction of the ETF's bucket, once the auction is
  announced (when the announcement comes late, the first sessions of the window stay 0);
* ``+1`` on the auction session and the ``window - 1`` sessions after it;
* summed over the bucket's auctions and clipped to [-1, 1] (two tenors' cycles overlap).

Controls, fixed in the spec before any new data read (G65): the score is NaN (not read by the
screen, and flat in its book) on the sessions whose label overlaps another calendar flow.

* Month-end (``month_end_last`` / ``month_end_first``): the next weekday after ``t`` is one of
  the last 3 or first 2 weekdays of its month. Bond index funds extend duration at month-end,
  and the 2-, 5- and 7-year auctions sit in the last week (EDA P8).
* Payrolls (``payroll``): ``t`` is one or two weekdays before the release day D. The screen's
  label for ``t`` runs from the t+1 open to the t+2 open, so the 08:30 release falls in the
  label of D - 2 and the release-day session in that of D - 1 (EDA P8: payroll days sit in the
  pre-auction window of the second-week auctions).

Point in time: the auction calendar is the ``treasury_auction_calendar`` input, keyed by the
announcement date. The pre-auction window is counted in weekdays from ``t`` to the auction
(Monday to Friday; a market holiday inside it shortens it by one session), so the score at
``t`` uses no session after ``t``; the post-auction window counts the bundle's sessions from
the auction to ``t``. The payroll date is a calendar rule, never the release itself: BLS
publishes on the third Friday after the week (Sunday to Saturday) holding the 12th of the
previous month; a January date on the 1st to 3rd moves a week later, and a date on
Independence Day (or the Friday it is observed) moves to the weekday before. Scores are
unshifted.
"""

from __future__ import annotations

from typing import Any, Dict, List

import numpy as np
import pandas as pd

from alpha_research.signals import trace
from alpha_research.signals.bundle import SignalBundle
from alpha_research.signals.registry import signal

CALENDAR = "treasury_auction_calendar"
_EPOCH = pd.Timestamp("1970-01-01")


def announced_auctions(
    bundle: SignalBundle, tenors: List[str], min_offering: float
) -> pd.DataFrame:
    """``announced, auction`` per auction of ``tenors`` known to the bundle (sorted)."""
    day = bundle.get(CALENDAR, "auction_day")
    amt = bundle.get(CALENDAR, "offering_amt")
    rows = []
    for tenor in tenors:
        if tenor not in day.columns:
            continue
        held = day[tenor].dropna()
        size = amt[tenor].reindex(held.index) if tenor in amt.columns else held * np.nan
        held = held[size > min_offering]
        rows.append(
            pd.DataFrame(
                {
                    "announced": held.index,
                    "auction": _EPOCH
                    + pd.to_timedelta(held.to_numpy().astype(float), unit="D"),
                }
            )
        )
    if not rows:
        return pd.DataFrame(columns=["announced", "auction"])
    out = pd.concat(rows, ignore_index=True).drop_duplicates()
    return out.sort_values(["auction", "announced"]).reset_index(drop=True)


def cycle_column(
    sessions: pd.DatetimeIndex, auctions: pd.DataFrame, window: int
) -> np.ndarray:
    """-1 / 0 / +1 per session for one bucket (see the module docstring)."""
    days = sessions.to_numpy().astype("datetime64[D]")
    col = np.zeros(len(days))
    for ann, held in zip(auctions["announced"], auctions["auction"]):
        a = np.datetime64(pd.Timestamp(held).date(), "D")
        lo = np.searchsorted(days, np.datetime64(pd.Timestamp(ann).date(), "D"))
        hi = np.searchsorted(days, a)  # first session on or after the auction
        if hi > lo:  # announced sessions before the auction: weekdays left <= window
            left = np.busday_count(days[lo:hi] + 1, a + 1)
            col[lo:hi][left <= window] -= 1.0
        col[hi : hi + window] += 1.0
    return np.clip(col, -1.0, 1.0)


def month_end_sessions(sessions: pd.DatetimeIndex, last: int, first: int) -> np.ndarray:
    """True where the next weekday after ``t`` is one of the last ``last`` or first
    ``first`` weekdays of its month."""
    if last <= 0 and first <= 0:
        return np.zeros(len(sessions), dtype=bool)
    nxt = (sessions + pd.offsets.BDay(1)).normalize()
    d = nxt.to_numpy().astype("datetime64[D]")
    month_start = nxt.to_period("M").to_timestamp().to_numpy().astype("datetime64[D]")
    month_end = (nxt + pd.offsets.MonthEnd(0)).to_numpy().astype("datetime64[D]")
    one = np.timedelta64(1, "D")
    after = np.busday_count(
        d + one, month_end + one
    )  # weekdays left in the month after it
    before = np.busday_count(month_start, d)  # weekdays of the month before it
    return (after <= last - 1) | (before <= first - 1)


def payroll_days(start: pd.Timestamp, end: pd.Timestamp) -> pd.DatetimeIndex:
    """Employment Situation release days from the BLS calendar rule (no release data)."""
    out = []
    for m in pd.period_range(start, end, freq="M"):
        prev = (m - 1).to_timestamp()
        twelfth = pd.Timestamp(prev.year, prev.month, 12)
        saturday = twelfth + pd.Timedelta(days=(5 - twelfth.weekday()) % 7)
        day = saturday + pd.Timedelta(days=20)  # the third Friday after the week
        if day.month == 1 and day.day <= 3:
            day += pd.Timedelta(days=7)
        elif day.month == 7 and (day.day == 4 or (day.day == 3 and day.weekday() == 4)):
            day -= pd.Timedelta(days=1)
        out.append(day)
    return pd.DatetimeIndex(out)


def payroll_sessions(sessions: pd.DatetimeIndex) -> np.ndarray:
    """True where ``t`` is one or two weekdays before a payroll release."""
    if len(sessions) == 0:
        return np.zeros(0, dtype=bool)
    releases = payroll_days(sessions[0], sessions[-1] + pd.Timedelta(days=40))
    marked = releases - pd.offsets.BDay(1)
    marked = marked.union(releases - pd.offsets.BDay(2))
    return np.asarray(sessions.normalize().isin(marked))


_EXAMPLE = {
    "buckets": {"TLT": ["30Y"], "SPY": ["5Y", "10Y"]},
    "window": 5,
    "min_offering": 1.0e8,
    "month_end_last": 3,
    "month_end_first": 2,
    "payroll": True,
}


@signal(
    "treasury_auction_cycle",
    inputs=("etf_bars", CALENDAR),
    example_params=_EXAMPLE,
)
def treasury_auction_cycle(
    bundle: SignalBundle, params: Dict[str, Any]
) -> pd.DataFrame:
    """Auction-cycle score per Treasury ETF: -1 before its bucket's auctions, +1 after.

    Params: ``buckets`` ({ETF: [tenor ids of treasury_auction_calendar]}), ``window``
    (sessions on each side, 5), ``min_offering`` (dollars; smaller offerings are skipped),
    ``month_end_last`` / ``month_end_first`` (weekdays of the month-end control; 0 and 0 turn
    it off) and ``payroll`` (the payroll control).
    """
    buckets: Dict[str, List[str]] = {
        str(k).upper(): [str(t).upper() for t in v]
        for k, v in params["buckets"].items()
    }
    window = int(params.get("window", 5))
    min_offering = float(params.get("min_offering", 1.0e8))
    sessions = bundle.calendar
    scores = pd.DataFrame(index=sessions, columns=list(buckets), dtype=float)
    for etf, tenors in buckets.items():
        auctions = announced_auctions(bundle, tenors, min_offering)
        scores[etf] = cycle_column(sessions, auctions, window)
    trace.record("cycle_score", scores.copy())

    blocked = np.zeros(len(sessions), dtype=bool)
    last, first = int(params.get("month_end_last", 0)), int(
        params.get("month_end_first", 0)
    )
    if last > 0 or first > 0:
        blocked |= month_end_sessions(sessions, last, first)
    if bool(params.get("payroll", False)):
        blocked |= payroll_sessions(sessions)
    trace.record("blocked_by_controls", pd.Series(blocked, index=sessions))
    scores.loc[blocked] = np.nan
    traded = bundle.etf("tr_index").reindex(index=sessions, columns=scores.columns)
    return scores.where(traded.notna())
