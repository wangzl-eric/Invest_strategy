"""MADE-UP prices to test the two programs of looks 1 and 2 on each other (goal G317, 2026-12-28).

No price here is real and no result made from it says anything about markets. Only the dates are real: the calendar and
the falls of falls.csv, on which these prices are pushed down so that every branch of the programs is used.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

FIRST = {
    "SPY": "2002-01-02",
    "IEF": "2002-07-30",
    "GLD": "2004-11-18",
    "GSG": "2006-07-21",
    "HYG": "2007-04-11",
}


def sessions(start: str, end: str) -> pd.DatetimeIndex:
    from exchange_calendars import get_calendar

    return pd.DatetimeIndex(get_calendar("XNYS", start=start, end=end).sessions)


def prices(falls: pd.DataFrame, seed: int = 11, push: float = 1.0) -> dict:
    """What ``load()`` of either program returns: days, ret, close, open (total-return scale), cash.

    ``push``: how hard the falls are pushed down; 0 leaves noise with a drift, on which the lines should fail.
    """
    rng, days = np.random.default_rng(seed), sessions("2002-01-02", "2021-12-31")
    n = len(days)
    drift = pd.DataFrame(0.0008, days, list(FIRST))
    for i, x in enumerate(falls.itertuples()):
        here = (days > x.start) & (days <= x.low)
        both = {"SPY": -0.005, "HYG": -0.003, "GSG": -0.004 if i % 4 else 0.004}
        bonds = {"IEF": -0.002, "GLD": -0.003 if i % 3 else 0.003}
        for name, move in (both if x.book == "60/40" else bonds).items():
            drift.loc[here, name] = push * move
    size = pd.Series(
        {"SPY": 0.009, "IEF": 0.004, "GLD": 0.009, "GSG": 0.011, "HYG": 0.005}
    )
    calm = 1 + 0.6 * np.sin(np.arange(n) / 90)[:, None]
    ret = drift + rng.standard_normal((n, 5)) * size.to_numpy() * calm
    gap = pd.DataFrame(1 + 0.002 * rng.standard_normal((n, 5)), days, list(FIRST))
    for name, first in FIRST.items():
        ret.loc[ret.index <= first, name] = np.nan
    close = (1 + ret.fillna(0)).cumprod()
    for name, first in FIRST.items():
        close.loc[close.index < first, name] = np.nan
    cash = pd.Series(0.00008 * (1 + np.sin(np.arange(n) / 700)), days)
    return {"days": days, "ret": ret, "close": close, "open": close * gap, "cash": cash}


def saved_run(seed: int = 12) -> dict:
    """What ``saved_gate.read()`` returns, made up; ``saved`` is left out, because a program has to make it."""
    rng, days = np.random.default_rng(seed), sessions("2003-01-02", "2021-12-31")
    n, names = len(days), ["BIL", "IEF", "SGOV", "SPY"]
    move = rng.standard_normal((n, 4)) * [0.0001, 0.004, 0.0001, 0.010] + 0.0002
    tr = pd.DataFrame(100 * np.cumprod(1 + move, axis=0), days, names)
    raw = tr * 0.7
    opens = raw * (1 + 0.002 * rng.standard_normal((n, 4)) * [0.01, 1, 0.01, 1])
    for frame in (tr, raw, opens):  # the bill funds begin later
        frame.loc[frame.index < "2007-05-30", "BIL"] = np.nan
        frame.loc[frame.index < "2020-05-28", "SGOV"] = np.nan
    last = pd.Series(days, days).groupby(days.to_period("M")).last()
    last = pd.DatetimeIndex(last[last >= "2003-04-30"])
    target = pd.DataFrame(np.nan, days, ["SPY", "IEF", "SGOV", "BIL"])
    spy = 0.3 + 0.28 * np.sin(np.arange(len(last)) / 3)
    freed = 0.6 - spy
    fund = np.where(
        last >= "2020-05-28", "SGOV", np.where(last >= "2007-05-30", "BIL", "")
    )
    target.loc[last] = np.column_stack(
        [
            spy,
            np.full(len(last), 0.4),
            freed * (fund == "SGOV"),
            freed * (fund == "BIL"),
        ]
    )
    bill = pd.DataFrame({"DTB3": 1.5 + np.sin(np.arange(n - 1) / 600)}, days[1:])
    gate = pd.DataFrame({"SPY": np.nan, "IEF": 1.0}, days)
    gate.loc[last, "SPY"] = spy / 0.6
    return {
        "targets": target,
        "gate": gate.ffill(),
        "tr": tr,
        "close": raw,
        "open": opens,
        "bill": bill,
    }
