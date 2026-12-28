"""IDEA-118: the four parts as pure functions (eda_plan.md section 3). No data is read here and nothing earns anything.

Written 2026-12-28 (goal G315), before stage 1 ran. Months are rows, markets are columns.
"""

from __future__ import annotations

from typing import Mapping, Sequence

import numpy as np
import pandas as pd

RISK, MIN_MARKETS = 0.10, 12
LATE = pd.Timedelta(days=28)


# ------------------------------------------------------------------------------- scores
def trend_score(ret: pd.DataFrame) -> pd.DataFrame:
    """Sign of the sum of the last 12 monthly returns."""
    return np.sign(ret.rolling(12, min_periods=12).sum())


def roll_yield(near, following, months_apart):
    """ln(near/next) a year."""
    return np.log(near / following) * 12 / months_apart


def curve_score(yields: pd.DataFrame) -> pd.DataFrame:
    """Mean of the last 12 month-end roll yields, at least 10."""
    return yields.rolling(12, min_periods=10).mean()


def lean(short, long):
    """(short - long)/(short + long): above zero is net short."""
    return (short - long) / (short + long)


def usable(counted: pd.DatetimeIndex, month_end: pd.Timestamp) -> np.ndarray:
    """Reports counted 28 days or more before the month-end."""
    return np.asarray(counted <= month_end - LATE)


def hedger_score(weekly_lean: pd.DataFrame, month_ends) -> pd.DataFrame:
    """Mean lean of the last 52 weekly reports that may be used, at least 46."""
    rows = {}
    for t in month_ends:
        last = weekly_lean[usable(weekly_lean.index, t)].iloc[-52:]
        rows[t.to_period("M")] = last.mean().where(last.notna().sum() >= 46)
    return pd.DataFrame(rows).T[weekly_lean.columns]


def skew_score(weekly_ret: pd.DataFrame) -> pd.DataFrame:
    """Minus the skewness of the last 52 weekly returns, at least 46."""
    return -weekly_ret.rolling(52, min_periods=46).skew()


def volatility(ret: pd.DataFrame) -> pd.DataFrame:
    """Exponentially weighted volatility a year of monthly returns, span 12, at least 12 returns."""
    return ret.ewm(span=12, min_periods=12).std() * np.sqrt(12)


def join_codes(rows: pd.DataFrame) -> pd.Series:
    """One lean a counting day for one market from several codes: the code with the larger open interest counts."""
    r = rows.sort_values(["day", "open_interest"]).groupby("day").last()
    return lean(r["short"], r["long"])


# ---------------------------------------------------------------------------- positions
def weights(score: pd.DataFrame, sigma: pd.DataFrame, ranked: bool) -> pd.DataFrame:
    """Score to position: the sign, or the rank less the mean rank, over volatility. Under 12 markets: none."""
    s = score.where(sigma.reindex_like(score) > 0)
    x = s.rank(axis=1) if ranked else s
    if ranked:
        x = x.sub(x.mean(axis=1), axis=0)
    return (x / sigma.reindex_like(score)).where(
        s.notna().sum(axis=1) >= MIN_MARKETS, np.nan
    )


def net(parts: Sequence[pd.DataFrame]) -> pd.DataFrame:
    """The mean of the parts per market, added before anything is traded: opposite positions cancel."""
    return sum(p.fillna(0.0) for p in parts) / len(parts)


def gross(w: pd.DataFrame) -> pd.Series:
    return w.abs().sum(axis=1)


def to_risk(w: pd.Series, cov: pd.DataFrame) -> pd.Series:
    """Scale one month's positions to 10% volatility with a covariance a year of the markets' returns."""
    w = w[w.fillna(0) != 0]
    var = float(w @ cov.loc[w.index, w.index] @ w)
    if not var > 0:
        raise ValueError("no positive variance")
    return w * RISK / np.sqrt(var)


# --------------------------------------------------------------------- reads of the orders
def rank_agreement(a: pd.DataFrame, b: pd.DataFrame) -> pd.Series:
    """Rank correlation across markets per month, months with at least 12 markets in both and two unequal scores."""
    out = {}
    for m in a.index.intersection(b.index):
        x = pd.concat([a.loc[m], b.loc[m]], axis=1).dropna().astype(float)
        if len(x) >= MIN_MARKETS and (x.nunique() > 1).all():
            out[m] = x.iloc[:, 0].rank().corr(x.iloc[:, 1].rank())
    return pd.Series(out, dtype=float)


def fixed_share(score: pd.DataFrame) -> float:
    """Share of the variance of the monthly ranks that is each market's own average rank."""
    s = score[score.notna().sum(axis=1) >= MIN_MARKETS]
    n = s.notna().sum(axis=1)
    x = s.rank(axis=1).sub((n + 1) / 2, axis=0).div(n - 1, axis=0)
    grand = np.nanmean(x.to_numpy(float))
    between = (x.count() * (x.mean() - grand) ** 2).sum()
    return float(between / np.nansum((x.to_numpy(float) - grand) ** 2))


def whole(
    target: pd.Series, price: pd.Series, size: Mapping[str, float], capital: float
) -> pd.Series:
    """Target positions as shares of capital, rounded to whole contracts and given back as shares of capital."""
    one = price[target.index] * pd.Series(size)[target.index] / capital
    if not (one > 0).all():
        raise ValueError("a held market without a price")
    return (target / one).round() * one
