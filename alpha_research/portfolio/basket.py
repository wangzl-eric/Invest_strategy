"""A basket of saved strategies: how they do together, and what one more adds (G278, 2026-12-23; one rule since G293).

The calculation behind the home page's 策略篮子. Pure functions: daily returns in, numbers out; no file is read here.
Every series is a strategy's saved daily return ABOVE CASH (``research_pack/home/curves.py`` knows which runs save it
that way and takes the bill rate off the others). Nothing after :data:`END` is used, and no strategy is run again.

* **Common years.** A basket exists only while every strategy in it does: :func:`align` cuts them to the years they
  share. A day one calendar has and another has not is a return of 0; a longer hole is refused, not filled.
* **One rule, 风险平分.** Each strategy is brought to the same volatility and gets the same share, and the whole is brought
  to 10% a year. From three strategies on, 算上相关性 (equal risk contribution) gives those that move together one place
  between them. :data:`WEIGHTINGS` is the one place a method goes; none of them looks at average returns, since on the
  years a strategy was picked on those mislead most. The correlations are pulled a little towards 0 (Ledoit-Wolf, as
  :mod:`allocator` does), so that one stretch of history is trusted less.
* **Only what was known.** At each month end (:func:`basket`): each strategy's volatility from its own last
  :data:`WINDOW` months, the correlations from all the months before, then the factor that brings the forecast of the
  whole to 10%; held for the next month. So the first month shown is the one after the first :data:`WINDOW` common
  months. No other window is tried. A strategy that held only cash for the whole window has nothing to be sized by and
  is held at 0 that month (``Basket.idle`` counts them). :func:`hindsight` is the same rule told the whole period, shown
  small beside it (事后定大小).
* **Diversifies?** :func:`three_ticks`, a description and not a gate: the newcomer moves unlike the pool, the pool with
  it falls no deeper (nor in either half by more than :data:`SLACK`), and earns no less for each unit of risk.
* **One volatility for comparisons** (DX160, DX162). What the walk really had is reported (target 10%, actual
  ``vol_before``); the basket, the pool and SPY are then each put at exactly 10% over the months shown.
* **Two clocks.** A screen's day runs from open to open, a review's from close to close, so on one date the two share only
  part of a day: IDEA-070's long-only book and SPY correlate 0.30 on the same date, 0.47 with SPY's day before and 0.76
  over months. Added up day by day, two books that move together look calmer than they are, and the basket's Sharpe
  ratio comes out up to 0.05 too high. So correlations are read on calendar months, and a basket whose strategies keep
  different clocks (``clocks``) gets its volatility from each one's own daily volatility and those monthly correlations.
  A basket on one clock is measured day by day, as everywhere else.
* **Worth adding?** :func:`against_pool`. What the newcomer still earns after the part that moves with the pool is taken
  out: a regression of its months on the pool's, a year, with Newey-West errors. :func:`seen` reads it as 看得出有帮助
  (t above :data:`CLEAR`), 看得出有害 (below minus that) or 看不出来. Beside it the simple hurdle: a small position raises
  the pool's Sharpe ratio only if the newcomer's own Sharpe is above (its correlation with the pool) x (the pool's
  Sharpe): Benhamou & Guez 2018, arXiv:1807.09864, proposition 3, for weights that are never short.
* **A closer look** (G293 follow-up, 2026-12-27): the basket without each strategy in turn over the same days
  (:func:`without`, and how sure each gap in Sharpe is, :func:`sharpe_gap_error`), each calendar year (:func:`yearly`), the
  three deepest falls with each strategy's part in points
  that add up to the fall (:func:`deepest_falls` over :func:`parts`), and the months in which shares and bonds lost
  money together (:func:`both_fell`). Descriptions of one basket: nothing is chosen by them.

Everything is computed by formula: nothing is simulated or resampled (DX155, DX156). Everything is in sample.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Dict, List, Mapping, Optional, Sequence, Tuple, Union

import numpy as np
import pandas as pd

from alpha_research.portfolio.allocator import erc_weights, risk_contributions
from knowledge.shared.eda.stats import nw_lags, ols_hac

END = pd.Timestamp("2025-09-30")  # exploratory data stop here (DX42)
TARGET = 0.10  # volatility a year everything is compared at
#: "only a little of it": one part of the newcomer to nine of the pool, each at 10% volatility. Its share of the variance
#: is smaller than a tenth unless the two are the same book: 0.1 (0.1 + 0.9 r) / (0.82 + 0.18 r) at a correlation r
LITTLE = 0.10
LONGEST_HOLE = 10  # calendar days between two saved returns; the longest market closure in the data is 7 (2001-09)
MIN_MONTHS = 12  # below it nothing is computed
SHORT_MONTHS = 60  # below it the page says the months shown are few
WINDOW = 36  # months of its own past a strategy's size is read from (owner's brief, G293); no other window is tried
CLEAR = 1.65  # the t above which the page says it can be seen (owner's brief, G293): a description, not a gate
WORST_SHARE = 0.10  # the market's bad months: its worst tenth
MARKET_MISSING = 0.02  # futures trade on a few days the stock market is shut; more than this is missing data
SLACK = 0.01  # how much deeper the deepest fall with a newcomer may be in one half of the years (owner's brief, G293)
Z95 = 1.959964
YEAR = np.sqrt(252)

Clocks = Optional[
    Mapping[str, str]
]  # strategy -> the hour its day ends at ("open", "close"); None: all the same


class BasketError(ValueError):
    """A basket that cannot be computed; the message is what the page shows, so it is in Chinese."""


# ----------------------------------------------------------------------------- the common years
def align(series: Mapping[str, pd.Series], end: pd.Timestamp = END) -> pd.DataFrame:
    """The strategies side by side over the days they all cover, none after ``end``."""
    if not series:
        raise BasketError("一条策略也没有选")
    clean: Dict[str, pd.Series] = {}
    for key, s in series.items():
        s = s.dropna().sort_index()
        s = s[s.index <= end]
        if s.empty:
            raise BasketError(f"{key}：{end:%Y-%m-%d} 以前没有每日收益")
        clean[key] = s.astype(float)
    start = max(s.index[0] for s in clean.values())
    stop = min(s.index[-1] for s in clean.values())
    months = (stop.year - start.year) * 12 + stop.month - start.month + 1
    if start >= stop or months < MIN_MONTHS:
        spans = "；".join(
            f"{k} {s.index[0]:%Y-%m} 到 {s.index[-1]:%Y-%m}" for k, s in clean.items()
        )
        raise BasketError(f"共同的年份不到 {MIN_MONTHS} 个月，没法放在一起（{spans}）")
    clean = {k: s[start:stop] for k, s in clean.items()}
    for key, s in clean.items():
        days = s.index.union([start, stop])  # a hole can also lie across either end
        hole = days.to_series().diff().dt.days.max()
        if hole > LONGEST_HOLE:
            raise BasketError(f"{key}：中间有 {hole:.0f} 天没有收益，不能当成 0 补上")
    return pd.DataFrame(clean).fillna(0.0)


def monthly(daily: pd.DataFrame) -> pd.DataFrame:
    """Return of each calendar month, compounded; the first and the last may be part of a month."""
    return (1.0 + daily).groupby(daily.index.to_period("M")).prod() - 1.0


# ----------------------------------------------------------------------------- the shares
def _halves(corr: np.ndarray) -> np.ndarray:
    return np.full(len(corr), 1.0 / len(corr))


def _by_risk(corr: np.ndarray) -> np.ndarray:
    return erc_weights(corr)


@dataclass(frozen=True)
class Weighting:
    zh: str
    how: str
    fit: Callable[
        [np.ndarray], np.ndarray
    ]  # correlations of equally sized strategies -> shares, never short, sum 1


#: A new method is one more line here. The order is the menu's.
WEIGHTINGS: Dict[str, Weighting] = {
    "equal_vol": Weighting("风险平分", "每条先调到同样的起伏，再平分；常一起动的几条，风险会叠在一起", _halves),
    "equal_risk": Weighting("算上相关性", "常常一起涨跌的几条，合起来占一份", _by_risk),
}
DEFAULT = "equal_vol"
#: methods no longer offered: an address or a saved basket that still has one is read by the default, marked 旧办法
OLD = {"most_diversified": "最分散", "equal_money": "等本金", "least_vol": "最分散"}
RENAMED = dict.fromkeys(OLD, DEFAULT)


@dataclass(frozen=True)
class Basket:
    daily: pd.Series  # the basket's daily return above cash over the months shown, at exactly 10% volatility a year
    weights: pd.Series  # each one's share at the last month end, sum 1
    risk: pd.Series  # each one's share of the variance forecast then, sum 1
    times: pd.Series  # how many times its saved size each one is held in the last month
    most: pd.Series  # the most of any month
    vol_before: float  # what the volatility really was, before the last step to 10%: the target is 10%
    vol_times: float  # that volatility over the one the days alone show; 1 on one clock
    path: pd.DataFrame  # times, one row a month shown
    idle: pd.Series  # months each one had nothing to be sized by and was held at 0
    sleeves: pd.DataFrame  # each one's daily return times the size held, the days shown; ``daily`` adds them up


def _one_clock(columns: Sequence[str], clocks: Clocks) -> bool:
    return len({(clocks or {}).get(c, "") for c in columns}) <= 1


def _volatility(
    sleeves: pd.DataFrame, clocks: Clocks
) -> Tuple[pd.Series, float, float]:
    """(daily return of the sleeves together, its volatility a year, ``vol_times``).

    On one clock the volatility is the one the days show; else it is put together from each sleeve's own daily volatility
    and the correlations of months."""
    daily = sleeves.sum(axis=1)
    by_days = vol = float(daily.std() * YEAR)
    live = sleeves.loc[:, sleeves.std() > 1e-12]
    if live.shape[1] > 1 and not _one_clock(live.columns, clocks):
        size = live.std().to_numpy() * YEAR
        vol = float(np.sqrt(max(size @ monthly(live).corr().to_numpy() @ size, 0.0)))
    if not min(by_days, vol) > 1e-6:
        raise BasketError("这几条正好互相抵消，合起来没有波动，没法调到 10%")
    return daily, vol, vol / by_days


def _shrunk(x: np.ndarray) -> np.ndarray:
    """Ledoit-Wolf (2004): the covariance of the columns of ``x`` pulled to a scaled identity. The same numbers as
    scikit-learn's ``ledoit_wolf`` (:func:`allocator.ledoit_wolf` before its annual factor), without its checks of the
    input on each call: the walk asks for it once a month."""
    n, p = x.shape
    x = x - x.mean(axis=0)
    own = x.T @ x / n  # the plain covariance
    size = np.trace(own) / p
    x2 = x**2
    noise = (np.sum(x2.T @ x2) / n - np.sum((x.T @ x) ** 2) / n**2) / (p * n)
    spread = (
        np.sum((x.T @ x) ** 2) / n**2 - 2.0 * size * np.trace(own) + p * size**2
    ) / p
    noise = min(noise, spread)
    pull = 0.0 if noise == 0 else noise / spread
    out = (1.0 - pull) * own
    out[np.diag_indices(p)] += pull * size
    return out


def _correlation(months: np.ndarray) -> np.ndarray:
    """Correlations of monthly returns (a row a month), pulled towards 0: Ledoit-Wolf on columns of one size."""
    if months.shape[1] == 1:
        return np.ones((1, 1))
    spread = months.std(axis=0, ddof=1)
    cov = _shrunk(months / np.where(spread > 0, spread, 1.0))
    size = np.sqrt(np.diag(cov))
    return cov / np.outer(size, size)


def _shares(
    corr: np.ndarray, way: Weighting, size: np.ndarray
) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """(shares, their shares of the forecast variance, times each is held) for strategies of volatility ``size``."""
    w = way.fit(corr)
    forecast = float(
        np.sqrt(max(w @ corr @ w, 0.0))
    )  # in units of the 10% each one is brought to
    if not forecast > 1e-6:
        raise BasketError("这几条正好互相抵消，合起来没有波动，没法调到 10%")
    return w, risk_contributions(w, corr), w * TARGET / size / forecast


def _made(
    frame: pd.DataFrame,
    path: pd.DataFrame,
    weights: pd.Series,
    risk: pd.Series,
    idle: pd.Series,
    clocks: Clocks,
) -> Basket:
    """The basket that holds ``path`` (times its saved size, a row a month) over the days of ``frame``."""
    held = path.reindex(frame.index.to_period("M")).set_axis(frame.index)
    sleeves = frame * held
    daily, vol, times = _volatility(sleeves, clocks)
    return Basket(
        daily=daily * (TARGET / vol),
        weights=weights,
        risk=risk,
        times=path.iloc[-1],
        most=path.max(),
        vol_before=vol,
        vol_times=times,
        path=path,
        idle=idle,
        sleeves=sleeves,
    )


def _checked(frame: pd.DataFrame, method: str) -> Weighting:
    if method not in WEIGHTINGS:
        raise BasketError(f"没有这种加权办法：{method}")
    size = frame.std() * YEAR
    if not (size > 1e-6).all():
        raise BasketError(f"{size.idxmin()}：共同的年份里没有动过，没法加权")
    return WEIGHTINGS[method]


def _trailing_volatility(r: np.ndarray, first: np.ndarray) -> np.ndarray:
    """Volatility a year of each column over the :data:`WINDOW` months before month ``WINDOW + i`` (a row a month ``i``),
    from the months' own sums of the days; ``first`` = the first row of each month."""

    def before(x: np.ndarray) -> np.ndarray:
        total = np.vstack([np.zeros((1, x.shape[1])), np.cumsum(x, axis=0)])
        return total[WINDOW : len(first)] - total[: len(first) - WINDOW]

    days = np.diff(np.r_[first, len(r)]).astype(float)[:, None]
    n = before(days)
    s, q = before(np.add.reduceat(r, first, axis=0)), before(
        np.add.reduceat(r * r, first, axis=0)
    )
    return np.sqrt(np.maximum(q - s * s / n, 0.0) / (n - 1)) * YEAR


def basket(frame: pd.DataFrame, method: str = DEFAULT, clocks: Clocks = None) -> Basket:
    """The strategies of an aligned ``frame`` held together, sized month by month from what was known at the month end
    before (see the module docstring). ``frame`` keeps the first :data:`WINDOW` months only to size the month after them.

    Trading between the strategies to keep the sizes is not charged; each strategy's own costs are in its returns.
    """
    way = _checked(frame, method)
    codes, months = pd.factorize(
        frame.index.to_period("M")
    )  # in date order: 0, 1, 2, ...
    count = len(months)
    if count < WINDOW + MIN_MONTHS:
        raise BasketError(
            f"共同的年份只有 {count} 个月：每条放多大，要看它过去 {WINDOW} 个月，至少要有 {WINDOW + MIN_MONTHS} 个月"
        )
    r = frame.to_numpy(float)
    first = np.flatnonzero(
        np.r_[True, codes[1:] != codes[:-1]]
    )  # each month's first row
    whole = (
        np.multiply.reduceat(1.0 + r, first, axis=0) - 1.0
    )  # a row a month, compounded
    size = _trailing_volatility(
        r, first
    )  # row i: what was known before month WINDOW + i
    path = np.zeros_like(size)
    idle = np.zeros(r.shape[1], dtype=int)
    share = part = np.zeros(r.shape[1])
    for i, spread in enumerate(size):
        sized = spread > 1e-6  # nothing to be sized by: it held only cash
        idle += ~sized
        share, part = np.zeros(r.shape[1]), np.zeros(r.shape[1])
        if sized.any():
            share[sized], part[sized], path[i, sized] = _shares(
                _correlation(whole[: WINDOW + i, sized]), way, spread[sized]
            )
    if not path.any():
        raise BasketError(f"这几条过去 {WINDOW} 个月里都只有现金，没法定大小")
    names = frame.columns
    return _made(
        frame.iloc[first[WINDOW] :],
        pd.DataFrame(path, index=months[WINDOW:], columns=names),
        pd.Series(share, index=names),
        pd.Series(part, index=names),
        pd.Series(idle, index=names),
        clocks,
    )


def hindsight(
    frame: pd.DataFrame, method: str = DEFAULT, clocks: Clocks = None
) -> Basket:
    """The same rule told everything: one size for each and one set of correlations, both read from the very days they are
    then used on. Only ever shown small beside :func:`basket` (事后定大小), never as the answer.
    """
    way = _checked(frame, method)
    size = (frame.std() * YEAR).to_numpy()
    share, part, times = _shares(_correlation(monthly(frame).to_numpy()), way, size)
    month_of = frame.index.to_period("M").unique()
    path = pd.DataFrame(
        np.tile(times, (len(month_of), 1)), index=month_of, columns=frame.columns
    )
    return _made(
        frame,
        path,
        pd.Series(share, index=frame.columns),
        pd.Series(part, index=frame.columns),
        pd.Series(0, index=frame.columns),
        clocks,
    )


# ----------------------------------------------------------------------------- the numbers
def _market_months(market: pd.Series, index: pd.DatetimeIndex) -> pd.Series:
    """The market's monthly returns over ``index``; refused where its data do not cover those years."""
    m = market.reindex(index)
    if m.isna().mean() > MARKET_MISSING:
        raise BasketError("标普 500 的数据盖不住这些年份")
    return monthly(m.fillna(0.0).to_frame("m"))["m"]


def _bad(market_months: pd.Series) -> pd.Series:
    return market_months <= market_months.quantile(WORST_SHARE)


def numbers(
    daily: pd.DataFrame,
    market: Optional[pd.Series] = None,
    vol_times: Optional[Mapping[str, float]] = None,
) -> pd.DataFrame:
    """One row per column of ``daily`` (returns above cash): the shared chart's own table, and three read on months.

    ``cagr`` is the compound return a year above cash; ``worst_when`` the worst month; ``beta`` the beta to ``market`` and
    ``bad`` the average return of a month in the market's worst tenth of months (both NaN without a market).
    """
    from knowledge.shared.book_chart import stats, to_growth

    out = stats(
        to_growth(daily), excess=list(daily.columns), vol_times=vol_times
    ).astype(float)
    months = monthly(daily)
    out["beta"] = out["bad"] = np.nan
    if market is not None:
        m = _market_months(market, daily.index)
        out["beta"] = months.apply(lambda x: x.cov(m)) / m.var()
        out["bad"] = months[_bad(m)].mean()
    out["worst_when"] = months.idxmin().astype(str)
    return out


def sharpe_by_months(daily: pd.Series) -> float:
    """The Sharpe ratio counted on full calendar months, as some studies do (G281); everything else here counts days.

    It is higher where days take each other back and lower where they run on. The first and the last month can be cut
    short, so both are left out.
    """
    full = monthly(daily.to_frame("it"))["it"].iloc[1:-1]
    return float(full.mean() / full.std() * np.sqrt(12))


# ----------------------------------------------------------------------------- correlations
@dataclass(frozen=True)
class Corr:
    value: float
    low: float  # 95%, by formula
    high: float
    n: int  # months (days for the daily one)


def interval(r: float, n: int, controls: int = 0) -> Tuple[float, float]:
    """95% interval of a correlation by Fisher's z; ``controls`` = variables taken out of both first."""
    free = n - 3 - controls
    if free < 1 or not abs(r) < 1:
        return float("nan"), float("nan")
    half = Z95 / np.sqrt(free)
    return float(np.tanh(np.arctanh(r) - half)), float(np.tanh(np.arctanh(r) + half))


KINDS: Dict[str, str] = {
    "month": "每月",
    "worst": "标普最差的月份",
    "beyond_market": "去掉大盘以后",
    "day": "每日",
}


@dataclass(frozen=True)
class CorrTable:
    values: pd.DataFrame
    n: int
    controls: int = 0

    def of(self, a: str, b: str) -> Corr:
        r = float(self.values.at[a, b])
        return Corr(r, *interval(r, self.n, self.controls), self.n)


def correlations(
    frame: pd.DataFrame, market: Optional[pd.Series] = None
) -> Dict[str, CorrTable]:
    """Every pair of columns, four ways (:data:`KINDS`); the two that need a market are left out without one.

    ``worst``: only the market's worst tenth of months. ``beyond_market``: what is left of each month after the part that
    moves with the market is taken out of both.
    """
    months = monthly(frame)
    out = {"month": CorrTable(months.corr(), len(months))}
    if market is not None:
        m = _market_months(market, frame.index)
        bad = _bad(m)
        out["worst"] = CorrTable(months[bad].corr(), int(bad.sum()))
        away = m - m.mean()
        rest = months.apply(
            lambda x: x - x.mean() - away * (x.cov(m) / m.var())
        )  # least squares with an intercept
        out["beyond_market"] = CorrTable(rest.corr(), len(months), controls=1)
    out["day"] = CorrTable(frame.corr(), len(frame))
    return out


def down_together(
    frame: pd.DataFrame, market: pd.Series
) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """Every pair: in how many of the market's bad months both lost money, and in what share of the other months.

    The correlation inside the bad months does not say it: it is taken around each one's own average there, so two books
    that lose in every one of them can still show a negative number.
    """
    lost = (monthly(frame) < 0).astype(float)
    bad = _bad(_market_months(market, frame.index))
    return lost[bad].T @ lost[bad], lost[~bad].T @ lost[~bad] / (~bad).sum()


# ----------------------------------------------------------------------------- is one more worth it?
def _a_little(
    pair: pd.DataFrame, hours: Mapping[str, str]
) -> Tuple[pd.Series, float, float]:
    """(nine parts of ``before`` and one of ``own``, its volatility a year, ``vol_times``), both books being at 10%.

    On two clocks the volatility comes from the correlation of months. Each book's is then taken as the 10% it has, not
    as its days show: a pool whose members end their day at different hours shows too little of it day by day.
    """
    part = np.array([1 - LITTLE, LITTLE])
    daily = pair[["before", "own"]].dot(part)
    by_days = vol = float(daily.std() * YEAR)
    if not _one_clock(["before", "own"], hours):
        r = monthly(pair[["before", "own"]]).corr().to_numpy()
        vol = TARGET * float(np.sqrt(max(part @ r @ part, 0.0)))
    if not min(by_days, vol) > 1e-6:
        raise BasketError("这几条正好互相抵消，合起来没有波动，没法调到 10%")
    return daily, vol, vol / by_days


def hurdle(
    own: float, pool: float, corr: float, years: float
) -> Tuple[float, float, float]:
    """(the Sharpe ratio a newcomer must beat, how far it is above it, the t of that gap).

    The gap over sqrt(1 - corr^2) is the return a year the newcomer makes beyond the pool per unit of the risk it does
    not share with it, so its t is that times sqrt(years): the t of the intercept when the newcomer is regressed on the pool.
    """
    line = corr * pool
    gap = own - line
    with np.errstate(divide="ignore", invalid="ignore"):  # two books that are one
        t = np.float64(gap) / np.sqrt(1.0 - corr**2) * np.sqrt(years)
    return line, gap, float(t)


def seen(t: float) -> int:
    """1 看得出有帮助, -1 看得出有害, 0 看不出来: the t of what a newcomer earns beyond the pool, against :data:`CLEAR`."""
    return int(t > CLEAR) - int(t < -CLEAR)


def beyond_pool(own: pd.Series, pool: pd.Series) -> Tuple[float, float, int]:
    """(what ``own`` earns a year after the part that moves with ``pool`` is taken out, one error of it, lags used).

    Both daily returns are turned into calendar months and ``own`` is regressed on ``pool``; the intercept and its
    Newey-West error, times 12. The error is 0 where ``own`` is the pool itself over again: there is nothing left to tell
    from luck, and a ratio of two rounding errors would say otherwise.
    """
    months = monthly(pd.DataFrame({"own": own, "pool": pool}))
    x = np.column_stack([np.ones(len(months)), months["pool"].to_numpy()])
    fit = ols_hac(months["own"].to_numpy(), x, nw_lags(len(months)))
    same = not np.abs(fit["resid"]).max() > 1e-10
    error = 0.0 if same else float(fit["se"][0]) * 12
    return float(fit["beta"][0]) * 12, error, int(fit["lags"])


@dataclass(frozen=True)
class Added:
    """One strategy against the pool as a whole, over the months both are sized in."""

    first: str
    last: str
    months: int
    corr: Dict[str, Corr]  # by KINDS
    line: float  # the Sharpe ratio it must beat
    gap: float
    extra: float  # what it earns a year beyond the part that moves with the pool, both at 10% volatility,
    error: float  # one Newey-West error of that,
    t: float  # and their ratio: seen(t) reads it
    money: float  # its share of `after`'s money in the last month, every strategy counted at its own saved size,
    risk: float  # and of the risk forecast then: half the money can be nearly all the risk
    little_money: float  # its share of `little`'s money: one part in ten can be a fiftieth of the money,
    little_risk: float  # and of its risk: under a tenth (LITTLE), and below 0 where it takes risk off the pool
    both_lost: float  # in how many of the market's bad months it and the pool both lost; NaN without a market
    #: the deepest fall in each half of the days, (pool, pool with the newcomer), each half at 10% volatility on its own
    halves: Tuple[Tuple[float, float], Tuple[float, float]]
    #: its monthly correlation, over every common year, with the member of the pool it moves most with (the largest in size),
    #: both as saved: what the pool's own limit is read against
    moves: float
    idle: int  # months the newcomer had nothing to be sized by and was held at 0 in `after`
    own: pd.Series  # rows of `numbers`, all at 10% volatility: the newcomer,
    before: pd.Series  # the pool,
    little: pd.Series  # nine parts of the pool and one of the newcomer (LITTLE),
    after: pd.Series  # the pool and the newcomer, weighted by the method


def _deepest(held: Basket, days: slice, clocks: Clocks) -> float:
    """The deepest fall of a basket over a stretch of its days, that stretch put at 10% volatility on its own."""
    from knowledge.shared.book_chart import drawdown, to_growth

    daily, vol, _ = _volatility(held.sleeves.iloc[days], clocks)
    return float(drawdown(to_growth((daily * (TARGET / vol)).to_frame("x")))["x"].min())


def against_pool(
    new: str,
    series: Mapping[str, pd.Series],
    market: Optional[pd.Series] = None,
    method: str = DEFAULT,
    clocks: Clocks = None,
) -> Added:
    """What the strategy ``new`` adds to the others in ``series``: its correlation with them as one book, the hurdle, and
    the pool before, with a little of it, and after."""
    frame = align(series)
    rest = [c for c in frame.columns if c != new]
    if not rest:
        raise BasketError("池子是空的，没有可以比的")
    before = basket(frame[rest], method, clocks)
    after = basket(frame, method, clocks)
    alone = basket(frame[[new]], DEFAULT, clocks)
    # the pool and the newcomer as two books of 10% volatility each
    pair = pd.DataFrame({"before": before.daily, "own": alone.daily})
    told = clocks or {}
    hours = {"own": told.get(new, "")}
    hours["before"] = (
        told.get(rest[0], "") if _one_clock(rest, clocks) else "more than one"
    )
    little, vol, times = _a_little(pair, hours)
    books = pair.assign(little=little * (TARGET / vol), after=after.daily)
    table = numbers(
        books,
        market,
        {"before": before.vol_times, "little": times, "after": after.vol_times},
    )
    corr = {k: t.of("own", "before") for k, t in correlations(pair, market).items()}
    both_lost = float("nan")
    if market is not None:
        both_lost = float(down_together(pair, market)[0].at["own", "before"])
    years = (pair.index[-1] - pair.index[0]).days / 365.25
    # money: the times a walk held, taken on to the exactly 10% each book has in ``little``
    tenth = LITTLE * alone.times[new] * (TARGET / alone.vol_before)
    others = (1 - LITTLE) * before.times.sum() * (TARGET / before.vol_before)
    r = corr["month"].value
    step = risk_contributions(
        np.array([1 - LITTLE, LITTLE]), np.array([[1, r], [r, 1]])
    )
    line, gap, _ = hurdle(
        float(table.at["own", "sharpe"]),
        float(table.at["before", "sharpe"]),
        r,
        years,
    )
    extra, error, _ = beyond_pool(pair["own"], pair["before"])
    held = after.times.sum()
    saved = monthly(
        frame
    )  # every common year, the ones the first sizes are read from too
    each = saved[rest].corrwith(saved[new])
    half = len(after.daily) // 2
    halves = tuple(
        (_deepest(before, days, clocks), _deepest(after, days, clocks))
        for days in (slice(0, half), slice(half, None))
    )
    return Added(
        first=f"{pair.index[0]:%Y-%m-%d}",
        last=f"{pair.index[-1]:%Y-%m-%d}",
        months=corr["month"].n,
        corr=corr,
        line=line,
        gap=gap,
        extra=extra,
        error=error,
        t=extra / error if error > 0 else float("nan"),
        money=float(after.times[new] / held) if held > 0 else 0.0,
        risk=float(after.risk[new]),
        little_money=float(tenth / (tenth + others)) if tenth + others > 0 else 0.0,
        little_risk=float(step[1]),
        both_lost=both_lost,
        halves=halves,
        moves=float(each.iloc[int(np.argmax(np.abs(each.to_numpy())))]),
        idle=int(after.idle[new]),
        **{k: table.loc[k] for k in ("own", "before", "little", "after")},
    )


def three_ticks(a: Added, limit: float) -> Tuple[bool, bool, bool]:
    """(动得不一样, 回撤不加深, 收益不拖累) for the newcomer of ``a`` against the pool (G293 section F).

    A description and not a gate: nothing enters the pool by it. ``limit`` is the pool's own limit on the correlation
    with a member (``max_abs_correlation``), read by the caller from the factory config and never typed here.
    """
    without, with_ = float(a.before["max_dd"]), float(a.after["max_dd"])
    return (
        abs(a.moves) < limit,
        with_ >= without and all(new >= old - SLACK for old, new in a.halves),
        float(a.after["sharpe"]) >= float(a.before["sharpe"]),
    )


# ----------------------------------------------------------------------------- a closer look at one basket
def parts(held: Basket) -> pd.DataFrame:
    """Each strategy's part of the basket's return above cash, day by day, at the basket's target volatility: a row's
    columns add up to the basket's return that day (``held.daily``)."""
    return held.sleeves * (TARGET / held.vol_before)


def sharpe_gap_error(a: pd.Series, b: pd.Series) -> float:
    """One error of the gap between the Sharpe ratios of two books held over the same days.

    Each month's return is set against its book's own volatility, the two are subtracted month by month, and the
    Newey-West error of the mean of that difference is taken, times sqrt(12): the page's own way of saying how sure it is
    (two of these errors either way). NaN where a book never moves.
    """
    months = monthly(pd.DataFrame({"a": a, "b": b}))
    with np.errstate(divide="ignore", invalid="ignore"):
        gap = (
            months["a"] / months["a"].std() - months["b"] / months["b"].std()
        ).to_numpy()
    if not np.isfinite(gap).all():
        return float("nan")
    fit = ols_hac(gap, np.ones((len(gap), 1)), nw_lags(len(gap)))
    return float(fit["se"][0] * np.sqrt(12))


def without(
    frame: pd.DataFrame, method: str, clocks: Clocks = None
) -> Dict[str, Union[Basket, BasketError]]:
    """The basket of the other strategies, for each column of ``frame`` in turn, sized by the same rule over the same
    days as the basket of all of them; where the others cannot be held together, why. Nothing for one column alone.
    """
    out: Dict[str, Union[Basket, BasketError]] = {}
    for name in frame.columns:
        if len(frame.columns) < 2:
            break
        try:
            out[name] = basket(frame.drop(columns=name), method, clocks)
        except BasketError as exc:
            out[name] = exc
    return out


def yearly(daily: pd.DataFrame) -> pd.DataFrame:
    """Return of each calendar year, compounded; the first and the last may be part of a year."""
    return (1.0 + daily).groupby(daily.index.year).prod() - 1.0


@dataclass
class Fall:
    """One stretch below the old high: from the high to the low and back."""

    start: pd.Timestamp  # the last day at the high it fell from
    first: pd.Timestamp  # the first day below it
    bottom: pd.Timestamp
    back: Optional[pd.Timestamp]  # the first day back at the high; None: not yet
    depth: float  # negative
    shares: pd.Series  # each column's part of ``depth``; they add up to it
    from_the_first_day: bool = False  # already falling on the first day: the high before it, if any, is not in these days


def money_weighted(daily: pd.DataFrame) -> pd.Series:
    """Each column's part of the compound return of the columns' sum over these days: a day's part is weighed by the
    money held that day, so the parts add up to that return exactly."""
    held = np.cumprod(np.r_[1.0, 1.0 + daily.sum(axis=1).to_numpy(float)])[:-1]
    return pd.Series(
        (daily.to_numpy(float) * held[:, None]).sum(axis=0), index=daily.columns
    )


def deepest_falls(daily: pd.DataFrame, most: int = 3) -> List[Fall]:
    """The ``most`` deepest falls of the sum of the columns of ``daily``, deepest first.

    A fall runs from a high to the first day back at it, so two falls never share a day; the money before the first day
    counts as a high. A day's part of the fall is weighed by the money held that day, so the columns' shares add up to
    the fall exactly.
    """
    total = daily.sum(axis=1).to_numpy(float)
    worth = np.r_[1.0, np.cumprod(1.0 + total)]  # worth[k]: after k days
    high = np.maximum.accumulate(worth)
    under = worth < high * (1.0 - 1e-12)
    begins = np.flatnonzero(under & ~np.r_[False, under[:-1]])  # the first day under
    ends = np.flatnonzero(under & ~np.r_[under[1:], False])  # the last day under
    found = []
    for a, b in zip(begins, ends):
        low = a + int(np.argmin(worth[a : b + 1] / high[a : b + 1]))
        found.append(
            (
                worth[low] / high[low] - 1.0,
                a - 1,
                low,
                b + 1 if b + 1 < len(worth) else None,
            )
        )
    out = []
    for depth, peak, low, back in sorted(found, key=lambda x: x[0])[:most]:
        out.append(
            Fall(
                start=daily.index[max(peak - 1, 0)],
                first=daily.index[peak],
                bottom=daily.index[low - 1],
                back=None if back is None else daily.index[back - 1],
                depth=float(depth),
                shares=money_weighted(daily.iloc[peak:low]),
                from_the_first_day=bool(peak == 0),
            )
        )
    return out


def whole_months(days: pd.DatetimeIndex, sessions: pd.DatetimeIndex) -> pd.PeriodIndex:
    """The calendar months that ``days`` (a run without holes) hold from their first session to their last.

    ``sessions`` is the trading calendar: a month is whole where ``days`` start no later than its first session and end
    no earlier than its last. The calendar's own last month is over only once the calendar reaches its last weekday.
    """
    by_month = pd.Series(sessions, index=sessions.to_period("M")).groupby(level=0)
    first, last = by_month.min(), by_month.max()
    months = days.to_period("M").unique()
    months = months[months.isin(first.index)]
    if sessions[-1] < sessions[-1] + pd.offsets.BMonthEnd(0):  # it stops mid month
        months = months[months != sessions[-1].to_period("M")]
    return months[
        (first.loc[months].to_numpy() >= days[0])
        & (last.loc[months].to_numpy() <= days[-1])
    ]


def both_fell(
    days: pd.DatetimeIndex, stocks: pd.Series, bonds: pd.Series
) -> pd.PeriodIndex:
    """The whole calendar months of ``days`` in which shares and bonds both lost money (total returns, compounded).

    A month that ``days`` hold only in part does not count: what fell in that part may have risen over the month.
    """
    taken = pd.DataFrame(
        {"stocks": stocks.reindex(days), "bonds": bonds.reindex(days)}
    ).fillna(0.0)
    months = monthly(taken).loc[whole_months(days, stocks.index)]
    return months.index[(months["stocks"] < 0) & (months["bonds"] < 0)]
