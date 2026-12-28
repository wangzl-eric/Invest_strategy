"""IDEA-117: from daily prices to one row per report week that ends on its positions day.

Written 2026-12-27 (goal G304) before any data run. The price table of a market has one row per
session (its own date, oldest first) with the columns ``ret, settle, contract, carry``; a row is
there when *any* contract of that market has a settle in the files that session. Every function
that takes such a table first drops the rows after the last positions day it was handed, by date
and without looking at a value. The value of week w uses rows up to the positions day of w only.
"""

from __future__ import annotations

from functools import lru_cache
from typing import List, Mapping, Tuple

import numpy as np
import pandas as pd

from alpha_research.quant_data.futures.spec import BDAY, MONTH_CODES, get_spec

PAST, PAST_MIN = 52, 46  # weekly returns behind a price move's usual size
YEAR, YEAR_MIN = 252, 230  # sessions of the yearly volatility (IDEA-067, IDEA-061)
MOMENTUM, MOMENTUM_MIN, SKIP = (
    231,
    210,
    21,
)  # sessions 252 to 21 before the positions day
MONTH_ENDS, MONTH_ENDS_MIN, MONTH_DAYS_MIN = 12, 10, 15  # carry, as in IDEA-061
WEEK_COLUMNS = ["R", "settle", "contract", "hole", "below_zero"]


def cut(table: pd.DataFrame, days: pd.DatetimeIndex) -> pd.DataFrame:
    """The rows up to the last positions day, chosen by their date alone."""
    return table.loc[table.index <= days.max()]


def held_rows(table: pd.DataFrame) -> pd.DataFrame:
    """The sessions in which the held contract itself has a settle."""
    return table.loc[table["settle"].notna(), ["ret", "settle", "contract"]]


# ------------------------------------------------------------- the weekly price move


def week_rows(
    table: pd.DataFrame, days: pd.DatetimeIndex, sessions: pd.DatetimeIndex
) -> pd.DataFrame:
    """One market, one row per positions day.

    ``R`` compounds the daily returns of the held contract from the session after the last
    positions day to this one; without a settle on the positions day the last one before it
    closes the week. ``settle`` and ``contract`` belong to that closing session. ``R`` is missing
    when a session of the calendar inside the week has no settle of this market in the files
    (``hole``), when the held contract stands at or below zero inside the week or at its start
    (``below_zero``), and when the week has no return at all.
    """
    table = cut(table, days)
    held = held_rows(table)
    rows: List[tuple] = [
        (np.nan, np.nan, None, False, False)
    ]  # no week before the first day
    for before, day in zip(days[:-1], days[1:]):
        inside = sessions[(sessions > before) & (sessions < day)]
        hole = bool((~inside.isin(table.index)).any())
        week = held.loc[(held.index > before) & (held.index <= day)]
        start = held.loc[held.index <= before].iloc[-1:]
        if week.empty:
            rows.append((np.nan, np.nan, None, hole, False))
            continue
        settles = week["settle"].astype(float)
        ret = week["ret"].astype(float)
        # a return of -100% or less: the contract we rolled out of stood at or below zero
        below = bool((settles <= 0).any() or (ret <= -1).any())
        below = below or bool((start["settle"].astype(float) <= 0).any())
        r = np.nan if hole or below else float(np.prod(1.0 + ret.to_numpy()) - 1.0)
        closing = float(settles.iloc[-1])
        rows.append((r, closing, week["contract"].iloc[-1], hole, below))
    return pd.DataFrame(rows, index=days, columns=WEEK_COLUMNS)


def usual_move(weekly_returns: pd.DataFrame) -> pd.DataFrame:
    """$\\sigma_w$: standard deviation (n - 1) of the 52 weekly returns *before* w, at least 46."""
    return weekly_returns.shift(1).rolling(PAST, min_periods=PAST_MIN).std(ddof=1)


def price_move(weekly_returns: pd.DataFrame) -> pd.DataFrame:
    """$\\rho_w = R_w / \\sigma_w$: the week's return in units of the market's own usual week."""
    usual = usual_move(weekly_returns)
    return weekly_returns / usual.where(usual > 0)


def holes(table: pd.DataFrame, sessions: pd.DatetimeIndex, days) -> List[pd.Timestamp]:
    """Sessions the calendar has and the files lack, from the market's first settle to its last
    before the last positions day. Listed apart; never counted as days lost to the CFTC.
    """
    have = cut(table, days).index
    span = sessions[(sessions >= have.min()) & (sessions <= have.max())]
    return list(span[~span.isin(have)])


# ---------------------------------------------- carry and momentum of the positions day


def clean_returns(table: pd.DataFrame) -> pd.Series:
    """Daily returns without those that start or end at or below zero (crude, April 2020)."""
    settle = table["settle"].astype(float)
    before = settle.ffill().shift(1)
    ret = table["ret"].astype(float)
    return ret.where((settle > 0) & (before > 0) & (ret > -1))


def momentum(table: pd.DataFrame, days: pd.DatetimeIndex) -> pd.Series:
    """Return over sessions 252 to 21 before each positions day (IDEA-061's formula)."""
    table = cut(table, days)
    logs = np.log1p(clean_returns(table))
    value = logs.rolling(MOMENTUM, min_periods=MOMENTUM_MIN).sum().shift(SKIP)
    return _last_known(np.expm1(value), days)


def _last_known(daily: pd.Series, days: pd.DatetimeIndex) -> pd.Series:
    """The value of the last session on or before each positions day, at most a week old."""
    at = daily.index.searchsorted(days, side="right") - 1
    out = np.full(len(days), np.nan)
    for i, k in enumerate(at):
        if k >= 0 and (days[i] - daily.index[k]).days < 7:
            out[i] = daily.iloc[k]
    return pd.Series(out, index=days)


def finished_month(day: pd.Timestamp, sessions: pd.DatetimeIndex) -> pd.Period:
    """The last month whose last session is not after ``day``."""
    month = pd.Timestamp(day).to_period("M")
    after = sessions[sessions > day]
    last_of_month = len(after) > 0 and after[0].to_period("M") != month
    return month if last_of_month else month - 1


def carry_score(
    table: pd.DataFrame, days: pd.DatetimeIndex, sessions: pd.DatetimeIndex
) -> pd.Series:
    """IDEA-067's carry: mean carry of the last 12 month-ends (at least 10; a month needs 15
    sessions) over the 252-session volatility, taken at the last *finished* month-end before the
    positions day."""
    table = cut(table, days)
    if table.empty:
        return pd.Series(np.nan, index=days)
    month = table.index.to_period("M")
    months = pd.period_range(month.min(), month.max(), freq="M")
    carry = table["carry"].astype(float)
    ends = (
        carry.groupby(month)
        .last()
        .where(carry.groupby(month).count() >= MONTH_DAYS_MIN)
    )
    mean = ends.reindex(months).rolling(MONTH_ENDS, min_periods=MONTH_ENDS_MIN).mean()
    vol = clean_returns(table).rolling(YEAR, min_periods=YEAR_MIN).std() * np.sqrt(YEAR)
    vol = vol.groupby(month).last().reindex(months)
    score = mean / vol.where(vol > 0)
    return pd.Series(
        [score.get(finished_month(d, sessions), np.nan) for d in days], index=days
    )


# --------------------------------------- does a leg have to change its contract (5.7)


@lru_cache(maxsize=None)
def deadline(root: str, year: int, month: int) -> pd.Timestamp:
    """The day this contract has to be left, from the contract calendar alone: the repo's
    deadline rule, and never the last trading day itself. No open interest, no volume.
    """
    spec = get_spec(root)
    last = spec.last_trade_date(year, month)
    return min(spec.roll_deadline(year, month, last_trade=last), last - BDAY)


def _contract_month(contract: str) -> Tuple[int, int]:
    """``CLK2019`` -> (2019, 5)."""
    return int(contract[-4:]), MONTH_CODES.index(contract[-5]) + 1


def _next_active(root: str, year: int, month: int) -> Tuple[int, int]:
    active = set(get_spec(root).active_months)
    while True:
        year, month = (year, month + 1) if month < 12 else (year + 1, 1)
        if MONTH_CODES[month - 1] in active:
            return year, month


def must_change(
    root: str, contract: str, entry: pd.Timestamp, exit_: pd.Timestamp
) -> int:
    """1 when the contract we would be holding has its deadline after the entry and before day
    10, else 0. We enter the contract held on the positions day, or the next active month if that
    one's deadline is not after the entry day. A deadline on day 10 costs nothing more: we leave
    at that settle anyway."""
    year, month = _contract_month(contract)
    while deadline(root, year, month) <= entry:
        year, month = _next_active(root, year, month)
    return int(deadline(root, year, month) < exit_)


# ------------------------------------------------------------------ all markets together


def week_tables(
    tables: Mapping[str, pd.DataFrame],
    days: pd.DatetimeIndex,
    sessions: pd.DatetimeIndex,
) -> dict:
    """The weekly tables, positions day x market: ``R, settle, contract, hole, below_zero``, then
    ``sigma``, ``rho``, ``carry`` and ``momentum``. This is all that leaves the price side.
    """
    rows = {m: week_rows(t, days, sessions) for m, t in tables.items()}
    out = {c: pd.DataFrame({m: r[c] for m, r in rows.items()}) for c in WEEK_COLUMNS}
    out["sigma"] = usual_move(out["R"])
    out["rho"] = price_move(out["R"])
    out["carry"] = pd.DataFrame(
        {m: carry_score(t, days, sessions) for m, t in tables.items()}
    )
    out["momentum"] = pd.DataFrame({m: momentum(t, days) for m, t in tables.items()})
    return out
