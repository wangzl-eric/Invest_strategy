"""A basket of saved strategies: how they do together, and what one more adds (G278, 2026-12-23).

The calculation behind the home page's 策略篮子. Pure functions: daily returns in, numbers out; no file is read here.
Every series is a strategy's saved daily return ABOVE CASH (``research_pack/home/curves.py`` knows which runs save it
that way and takes the bill rate off the others). Nothing after :data:`END` is used, and no strategy is run again.

* **Common years.** A basket exists only while every strategy in it does: :func:`align` cuts them to the years they
  share. A day one calendar has and another has not is a return of 0; a longer hole is refused, not filled.
* **Same size first.** Each strategy is brought to 10% volatility a year (DX160, DX162), then weighted, then the whole
  basket is brought to 10% again, so a basket, the pool and SPY are read at the same risk. :data:`WEIGHTINGS` is the one
  place a new method goes. None of them looks at average returns: on the years a strategy was picked on, those mislead most.
  The fitted ones see correlations pulled a little towards 0 (Ledoit-Wolf, as :mod:`allocator` does), so that one stretch
  of history is trusted less; everything read off a basket afterwards uses the plain ones.
* **Two clocks.** A screen's day runs from open to open, a review's from close to close, so on one date the two share only
  part of a day: IDEA-070's long-only book and SPY correlate 0.30 on the same date, 0.47 with SPY's day before and 0.76
  over months. Added up day by day, two books that move together look calmer than they are, and the basket's Sharpe
  ratio comes out up to 0.05 too high. So correlations are read on calendar months, and a basket whose strategies keep
  different clocks (``clocks``) gets its volatility from their own daily volatilities and those monthly correlations. A
  basket on one clock is measured day by day, as everywhere else.
* **Worth adding?** :func:`against_pool`. A small position raises the pool's Sharpe ratio only if the newcomer's own Sharpe
  is above (its correlation with the pool) x (the pool's Sharpe): Benhamou & Guez 2018, arXiv:1807.09864, proposition 3,
  for weights that are never short.

Intervals and t are by formula: nothing is simulated or resampled (DX155, DX156). Everything is in sample.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Dict, Mapping, Optional, Sequence, Tuple

import numpy as np
import pandas as pd

from alpha_research.portfolio.allocator import (
    erc_weights,
    ledoit_wolf,
    risk_contributions,
)

END = pd.Timestamp("2025-09-30")  # exploratory data stop here (DX42)
TARGET = 0.10  # volatility a year everything is compared at
#: "only a little of it": one part of the newcomer to nine of the pool, each at 10% volatility. Its share of the variance
#: is smaller than a tenth unless the two are the same book: 0.1 (0.1 + 0.9 r) / (0.82 + 0.18 r) at a correlation r
LITTLE = 0.10
LONGEST_HOLE = 10  # calendar days between two saved returns; the longest market closure in the data is 7 (2001-09)
MIN_MONTHS = 12  # below it nothing is computed
SHORT_MONTHS = 60  # below it the page says the common years are few
WORST_SHARE = 0.10  # the market's bad months: its worst tenth
MARKET_MISSING = 0.02  # futures trade on a few days the stock market is shut; more than this is missing data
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


# ----------------------------------------------------------------------------- the weights
def _equal(unit: pd.DataFrame) -> np.ndarray:
    return np.full(unit.shape[1], 1.0 / unit.shape[1])


def _equal_risk(unit: pd.DataFrame) -> np.ndarray:
    return erc_weights(ledoit_wolf(unit.to_numpy()))


def _most_diversified(unit: pd.DataFrame) -> np.ndarray:
    """The mix that moves least. With every strategy at one volatility, that is the mix whose parts offset the most: the
    highest ratio of their average volatility to the basket's (maximum diversification, Choueifaty & Coignard 2008).
    """
    from alpha_research.portfolio.optimizer import (
        OptimizationConfig,
        mean_variance_optimize,
    )

    names = unit.columns
    w = mean_variance_optimize(
        expected_returns=pd.Series(0.0, index=names),
        cov=pd.DataFrame(ledoit_wolf(unit.to_numpy()), index=names, columns=names),
        cfg=OptimizationConfig(max_weight=1.0, min_weight=0.0),
    ).clip(lower=0.0)
    return (w / w.sum()).to_numpy()


@dataclass(frozen=True)
class Weighting:
    zh: str
    how: str
    same_vol: bool  # each strategy is brought to 10% volatility before it is weighted
    fit: Callable[[pd.DataFrame], np.ndarray]  # returns at one volatility -> weights
    shrunk: bool = False  # fitted on correlations pulled towards 0, so it meets its aim only nearly


#: A new method is one more line here: it gets the strategies' returns (a row a day, or a month when they keep different
#: clocks), all at the same volatility, and gives weights that are never negative and sum to 1. The order is the menu's.
WEIGHTINGS: Dict[str, Weighting] = {
    "equal_vol": Weighting("同样波动", "每条先调到一年 10% 波动，再每条 1/N", True, _equal),
    "equal_risk": Weighting(
        "每个策略贡献一样多的风险", "每条先调到 10% 波动，再让每条对总波动的贡献一样大", True, _equal_risk, True
    ),
    "most_diversified": Weighting(
        "最分散", "哪几个最不同步，就多放哪几个；不看谁赚得多", True, _most_diversified, True
    ),
    "equal_money": Weighting("等本金", "每条按原来的大小，各拿 1/N 的钱", False, _equal),
}
DEFAULT = "equal_vol"
#: keys that got a better name: a saved basket or an address that still has the old one is read as the new one
RENAMED = {"least_vol": "most_diversified"}


@dataclass(frozen=True)
class Basket:
    daily: pd.Series  # the basket's daily return above cash, at 10% volatility a year
    weights: pd.Series  # sum to 1
    risk: pd.Series  # each strategy's share of the basket's variance, sum to 1
    times: pd.Series  # how many times its own saved size each strategy is held
    vol_before: float  # volatility a year before the last step to 10%: the lower, the more the strategies offset
    vol_times: float  # that volatility over the one the days alone show; 1 on one clock


def _one_clock(columns: Sequence[str], clocks: Clocks) -> bool:
    return len({(clocks or {}).get(c, "") for c in columns}) <= 1


def _together(
    own: pd.DataFrame, part: pd.Series, clocks: Clocks
) -> Tuple[pd.Series, float, float]:
    """Strategies of 10% volatility, ``part`` of each: (daily return, volatility a year, `vol_times`).

    On one clock the volatility is the one the days show; else it is put together from the monthly correlations.
    """
    daily = own @ part
    seen = vol = float(daily.std() * YEAR)
    if not _one_clock(own.columns, clocks):
        vol = TARGET * float(np.sqrt(max(part @ monthly(own).corr() @ part, 0.0)))
    if not min(seen, vol) > 1e-6:
        raise BasketError("这几条正好互相抵消，合起来没有波动，没法调到 10%")
    return daily, vol, vol / seen


def basket(frame: pd.DataFrame, method: str = DEFAULT, clocks: Clocks = None) -> Basket:
    """The strategies of an aligned ``frame`` held together at fixed weights, set back to them every day.

    Trading between the strategies to keep the weights is not charged; each strategy's own costs are in its returns.
    """
    if method not in WEIGHTINGS:
        raise BasketError(f"没有这种加权办法：{method}")
    way = WEIGHTINGS[method]
    size = frame.std() * YEAR
    if not (size > 1e-6).all():
        raise BasketError(f"{size.idxmin()}：共同的年份里没有动过，没法加权")
    own = frame * (TARGET / size)
    rows = own if _one_clock(frame.columns, clocks) else monthly(own)
    unit = rows / rows.std()
    w = pd.Series(way.fit(unit), index=frame.columns)
    part = w if way.same_vol else w * size / TARGET  # in units of 10% volatility
    daily, vol, times = _together(own, part, clocks)
    risk = risk_contributions(part.to_numpy(), unit.corr().to_numpy())
    return Basket(
        daily=daily * (TARGET / vol),
        weights=w,
        risk=pd.Series(risk, index=frame.columns),
        times=part * (TARGET / size) * (TARGET / vol),
        vol_before=vol,
        vol_times=times,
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
def hurdle(
    own: float, pool: float, corr: float, years: float
) -> Tuple[float, float, float]:
    """(the Sharpe ratio a newcomer must beat, how far it is above it, the t of that gap).

    The gap over sqrt(1 - corr^2) is the return a year the newcomer makes beyond the pool per unit of the risk it does
    not share with it, so its t is that times sqrt(years): the t of the intercept when the newcomer is regressed on the pool.
    """
    line = corr * pool
    gap = own - line
    return line, gap, float(gap / np.sqrt(1.0 - corr**2) * np.sqrt(years))


@dataclass(frozen=True)
class Added:
    """One strategy against the pool as a whole, over the years they share."""

    first: str
    last: str
    months: int
    corr: Dict[str, Corr]  # by KINDS
    line: float  # the Sharpe ratio it must beat
    gap: float
    t: float
    money: float  # its share of `after`'s money, every strategy counted at its own saved size,
    risk: float  # and of its risk: half the money can be nearly all the risk
    little_money: float  # its share of `little`'s money: one part in ten can be a fiftieth of the money,
    little_risk: float  # and of its risk: under a tenth (LITTLE), and below 0 where it takes risk off the pool
    both_lost: float  # in how many of the market's bad months it and the pool both lost; NaN without a market
    own: pd.Series  # rows of `numbers`, all at 10% volatility: the newcomer,
    before: pd.Series  # the pool,
    little: pd.Series  # nine parts of the pool and one of the newcomer (LITTLE),
    after: pd.Series  # the pool and the newcomer, weighted by the method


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
    little, vol, times = _together(
        pair, pd.Series({"before": 1 - LITTLE, "own": LITTLE}), hours
    )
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
    years = (frame.index[-1] - frame.index[0]).days / 365.25
    tenth = LITTLE * alone.times[new]
    r = corr["month"].value
    step = risk_contributions(
        np.array([1 - LITTLE, LITTLE]), np.array([[1, r], [r, 1]])
    )
    line, gap, t = hurdle(
        float(table.at["own", "sharpe"]),
        float(table.at["before", "sharpe"]),
        r,
        years,
    )
    return Added(
        first=f"{frame.index[0]:%Y-%m-%d}",
        last=f"{frame.index[-1]:%Y-%m-%d}",
        months=corr["month"].n,
        corr=corr,
        line=line,
        gap=gap,
        t=t,
        money=float(after.times[new] / after.times.sum()),
        risk=float(after.risk[new]),
        little_money=float(tenth / (tenth + (1 - LITTLE) * before.times.sum())),
        little_risk=float(step[1]),
        both_lost=both_lost,
        **{k: table.loc[k] for k in ("own", "before", "little", "after")},
    )
