"""The shape of a strategy's returns, and how sure its average is (G306, 2026-12-27).

The calculation behind the home page's 收益分布. Pure functions: one saved daily return ABOVE CASH (after costs as
recorded) in, numbers and the Chinese sentences under the pictures out. No file is read here. Display only: no gate, no
verdict and no card's result hangs on a number here. Nothing is simulated or resampled (DX155, DX156); the bell curves
are formulas.

A t value does not ask the daily returns to be a t distribution, or a bell curve. It asks that the AVERAGE of many days
is close to a bell curve, which needs enough days, not too tied together. The pictures show both: how far the days are
from a bell curve, and how much closer the whole months are.

* **Size.** The series is multiplied by one constant, so that the standard deviation of all its days (ddof 1) times
  sqrt(252) is 10%. The basket page reads volatility on months, so the two can differ; neither is changed.
* **Held something.** Where the saved weights are given they decide: a day is aside when no weight is held over it, even
  if a cost of getting out was booked on it. Without them (or for a day they do not cover) a day is aside when its return
  is 0 within :data:`TOL` (:func:`days_held`). The picture of the days, its bell curve, tails, skewness and kurtosis are
  of the held days. The size, the average, its error, every t and the months are of all days, so such a cost counts
  there.
* **Missing days** (NaN or infinite) are dropped and counted. Nothing is filled.
* **Whole months.** A month is whole unless it is the first or the last and more than one of its weekdays lies outside
  the series (one is allowed for a holiday). Months are summed, not compounded.
* **The average.** 252 times the mean day; Newey-West (Bartlett) standard error at ``spanning.newey_west_lags``; the two-
  sided p and the 90% range from the normal distribution. The red line is 1.645 standard errors from zero.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional, Sequence, Tuple, Union

import numpy as np
import pandas as pd

from alpha_research.backtests.stats.spanning import (
    MIN_OBS,
    newey_west_lags,
    spanning_alpha,
)
from knowledge.shared.eda.stats import norm_sf, ols_hac, two_sided_p

YEAR = 252  # days
TARGET = 0.10  # volatility a year every series is drawn at
TOL = 1e-9  # a return this small is 0 (as research_pack/home/curves.held reads it)
MIN_DAYS = MIN_OBS  # fewer saved days than this: nothing is computed
MIN_HELD = 4  # a sample kurtosis needs four
MIN_MONTHS = 12  # fewer whole months: no month picture and no t of months
Z = 1.645  # the red line, in standard errors: two-sided 10%
RIGHT_BY_LUCK = 0.05  # the share of books with nothing that lands right of it
DAY_STEP, DAY_EDGE = 0.0025, 0.04  # bars of 0.25 points out to 4%, open beyond
MONTH_STEP, MONTH_EDGE = 0.01, 0.10  # bars of 1 point out to 10%, open beyond
TAILS = (-0.02, -0.03)  # "below": strictly under
TAIL_FROM = -0.015  # the picture of the big losses shows the bars under this

#: beside the pictures: what the size is
SIZE_NOTE = "每条策略都乘上同一个数，让它按天算的一年波动正好是 10%。"
#: beside the t after the market: which day of the S&P 500 was taken out
SAME_CLOCK = "大盘用和这条策略同样的时间算：开盘到开盘，或收盘到收盘"
#: near the top of the page: what t asks of the daily returns, and what it does not
T_NOTE = "t 是平均收益除以它的误差。它不要求每天的收益是 t 分布或钟形，靠的是很多天的平均；" "单日两头很长时要多看一眼，所以每条都画了分布。"
#: near the top of the page: what the red line is not
NOT_A_PASS = (
    "红线（10% 显著性，两边一起算，在 1.645 个误差处；只看一边的话会在 1.28）只是画出来帮着看的，"
    "在它右边不等于通过；没到红线也不等于没通过，通过看的是整套检验。"
    "常年拿着股票的策略，有一部分收益是跟着股市涨来的，所以 t 旁边还放着扣掉 S&P 500 以后的 t。"
)


class ShapeError(ValueError):
    """A series that cannot be read; the message is what the page shows, so it is in Chinese."""


# ----------------------------------------------------------------------------- what comes out
@dataclass(frozen=True)
class Bar:
    """One bar: the days (or months) from ``low`` up to, not at, ``high``. A missing end is an open bar."""

    low: Optional[float]
    high: Optional[float]
    count: int
    bell: float  # what the bell curve of the same mean and sd expects here

    @property
    def open(self) -> bool:
        return self.low is None or self.high is None


@dataclass(frozen=True)
class Tail:
    level: float  # -0.02: a day that lost more than 2%
    count: int
    bell: float


@dataclass(frozen=True)
class Spread:
    """One picture of many returns: the held days, or the whole months."""

    n: int
    mean: float
    sd: float
    bars: Tuple[Bar, ...]
    skew: float
    excess_kurtosis: float
    worst: float
    worst_when: str  # a day or a month
    best: float
    best_when: str
    tails: Tuple[Tail, ...]  # in the order of TAILS
    near: int  # within half a sd of the mean
    near_bell: float
    far: int  # more than three sd from it
    far_bell: float


@dataclass(frozen=True)
class Average:
    """The average a year, how sure it is, and on which side of the red line each t falls (1, 0 or -1)."""

    yearly: float
    se: float  # Newey-West, a year
    t: float
    p: float  # two-sided
    low: float  # the 90% range
    high: float
    red: float  # Z standard errors: where the red line stands, in return a year
    lags: int
    plain_t: float
    month_t: Optional[float]  # of the whole months, summed
    side: int
    plain_side: int
    month_side: Optional[int]

    @property
    def disagree(self) -> bool:
        return any(
            s is not None and s != self.side for s in (self.plain_side, self.month_side)
        )


@dataclass(frozen=True)
class AfterMarket:
    """What is left after the part that moves with the market is taken out (``spanning.spanning_alpha``)."""

    t: float
    yearly: float
    beta: float  # of the series at its drawn size
    days: int  # the days both have
    lags: int


@dataclass(frozen=True)
class Shape:
    scale: float  # what every day was multiplied by
    days: int  # with a saved return
    aside: int  # of them, held nothing
    missing: int
    first: pd.Timestamp
    last: pd.Timestamp
    daily: Spread  # the held days
    months: Optional[Spread]  # None below MIN_MONTHS
    cut_months: int  # unfinished months left out
    average: Average
    market: Optional[AfterMarket]
    by_weights: bool = False  # saved weights said which days held something


# ----------------------------------------------------------------------------- the parts
def side_of(t: Optional[float]) -> Optional[int]:
    """Right of the red line (1), left of its mirror (-1), or between (0)."""
    if t is None:
        return None
    return int(t > Z) - int(t < -Z)


def days_held(
    daily: pd.Series, weights: Union[pd.Series, pd.DataFrame, None] = None
) -> pd.Series:
    """True on the days the strategy held something.

    ``weights`` (one column per holding, or one series) must be dated as ``daily`` is: a row is what was held over the
    return of that date. Lining the two up is the caller's work, since runs date their weights differently. On a day
    the weights cover they decide alone; on any other day a return that is not 0 counts as held.
    """
    held = daily.abs() > TOL
    if weights is not None:
        table = weights.to_frame() if isinstance(weights, pd.Series) else weights
        size = table.abs().max(axis=1).reindex(daily.index)
        held = held.where(size.isna(), size > TOL)
    return held.astype(bool)


def _bars(
    x: np.ndarray, mean: float, sd: float, step: float, edge: float
) -> Tuple[Bar, ...]:
    half = int(round(edge / step))
    edges = [round(i * step, 10) for i in range(-half, half + 1)]
    counts = np.bincount(
        np.searchsorted(edges, x, side="right"), minlength=len(edges) + 1
    )
    under = [0.0] + [norm_sf(-(e - mean) / sd) for e in edges] + [1.0]
    ends = [None] + edges + [None]
    return tuple(
        Bar(ends[i], ends[i + 1], int(c), len(x) * (under[i + 1] - under[i]))
        for i, c in enumerate(counts)
    )


def _when(label) -> str:
    return f"{label:%Y-%m-%d}" if isinstance(label, pd.Timestamp) else str(label)


def spread_of(
    values: pd.Series, step: float = DAY_STEP, edge: float = DAY_EDGE
) -> Spread:
    """The picture of ``values`` as they are (no sizing): bars, bell curve, tails, skewness, kurtosis."""
    if len(values) < MIN_HELD:
        raise ShapeError(f"只有 {len(values)} 个数，画不出分布")
    x = values.to_numpy(float)
    n, mean, sd = len(x), float(x.mean()), float(x.std(ddof=1))
    if not sd > TOL:
        raise ShapeError("这些收益都一样，画不出分布")

    def under(level: float) -> float:
        return norm_sf(-(level - mean) / sd)

    off = np.abs(x - mean)
    return Spread(
        n=n,
        mean=mean,
        sd=sd,
        bars=_bars(x, mean, sd, step, edge),
        skew=float(values.skew()),
        excess_kurtosis=float(values.kurt()),
        worst=float(x.min()),
        worst_when=_when(values.index[int(x.argmin())]),
        best=float(x.max()),
        best_when=_when(values.index[int(x.argmax())]),
        tails=tuple(
            Tail(level, int((x < level).sum()), n * under(level)) for level in TAILS
        ),
        near=int((off < 0.5 * sd).sum()),
        near_bell=n * (1.0 - 2.0 * norm_sf(0.5)),
        far=int((off > 3.0 * sd).sum()),
        far_bell=n * 2.0 * norm_sf(3.0),
    )


def tail_bars(spread: Spread) -> Tuple[Bar, ...]:
    """The bars of the big losses: all that end at or below :data:`TAIL_FROM`, the open one first."""
    return tuple(b for b in spread.bars if b.high is not None and b.high <= TAIL_FROM)


def month_sums(daily: pd.Series) -> Tuple[pd.Series, int]:
    """The sum of each whole calendar month, and the number of unfinished months left out."""
    if daily.empty:
        return pd.Series(dtype=float), 0
    sums = daily.groupby(daily.index.to_period("M")).sum()
    first, last = daily.index[0].normalize(), daily.index[-1].normalize()
    day = pd.Timedelta(days=1)

    def weekdays(start: pd.Timestamp, stop: pd.Timestamp) -> int:  # stop not counted
        return int(np.busday_count(start.date(), stop.date()))

    cut = set()
    if weekdays(first.replace(day=1), first) > 1:
        cut.add(first.to_period("M"))
    after = last.to_period("M").end_time.normalize() + day
    if weekdays(last + day, after) > 1:
        cut.add(last.to_period("M"))
    return sums[~sums.index.isin(list(cut))], len(cut)


def average_of(daily: pd.Series, months: Optional[pd.Series] = None) -> Average:
    """The average of all ``daily`` (no sizing) and how sure it is; ``months`` are the whole months' sums."""
    x = daily.to_numpy(float)
    n = len(x)
    if n < 2 or not x.std(ddof=1) > TOL:
        raise ShapeError("收益每天都一样，算不出误差")
    lags = newey_west_lags(n)
    fit = ols_hac(x, np.ones((n, 1)), lags)
    mean, se = float(x.mean()), float(fit["se"][0])
    t = mean / se
    plain = mean / (float(x.std(ddof=1)) / n**0.5)
    month_t = None
    if months is not None and len(months) >= 2 and months.std() > TOL:
        month_t = float(months.mean() / (months.std() / len(months) ** 0.5))
    yearly, se_year = YEAR * mean, YEAR * se
    return Average(
        yearly=yearly,
        se=se_year,
        t=t,
        p=two_sided_p(t),
        low=yearly - Z * se_year,
        high=yearly + Z * se_year,
        red=Z * se_year,
        lags=lags,
        plain_t=plain,
        month_t=month_t,
        side=side_of(t),
        plain_side=side_of(plain),
        month_side=side_of(month_t),
    )


def red_lines(average: Average) -> Tuple[float, ...]:
    """Where to draw the red line, in return a year; a negative average gets the mirror line too."""
    return (average.red,) if average.yearly >= 0 else (average.red, -average.red)


def after_market(
    daily: pd.Series, market: Optional[pd.Series]
) -> Optional[AfterMarket]:
    """The t of what is left of ``daily`` after ``market``. None without a market, with too few common days, or when
    nothing is left (the market itself)."""
    if market is None:
        return None
    fit = spanning_alpha(daily, {"market": market})
    if not fit["available"] or not fit["r2"] < 1 - 1e-9:
        return None
    if not np.isfinite(fit["alpha_tstat"]):
        return None
    return AfterMarket(
        t=fit["alpha_tstat"],
        yearly=fit["alpha_annual"],
        beta=fit["betas"]["market"],
        days=fit["n_obs"],
        lags=fit["nw_lags"],
    )


# ----------------------------------------------------------------------------- the whole
def return_shape(
    daily: pd.Series,
    weights: Union[pd.Series, pd.DataFrame, None] = None,
    market: Optional[pd.Series] = None,
) -> Shape:
    """Everything the page draws of one series. ``daily``: its return above cash, a date index, the whole saved window;
    ``weights``: see :func:`days_held`; ``market``: the S&P 500 above cash. Raises :class:`ShapeError`.
    """
    given = daily.astype(float).replace([np.inf, -np.inf], np.nan).sort_index()
    clean = given.dropna()
    if clean.index.has_duplicates:
        raise ShapeError("收益里同一天出现了两次")
    if clean.empty:
        raise ShapeError("没有每日收益")
    if len(clean) < MIN_DAYS:
        raise ShapeError(f"只有 {len(clean)} 天，少于 {MIN_DAYS} 天，不算")
    sd = float(clean.std(ddof=1))
    if not sd > TOL:
        raise ShapeError("收益每天都一样，算不出波动")
    held = days_held(clean, weights)
    if held.sum() < MIN_HELD:
        raise ShapeError(f"只有 {int(held.sum())} 天有持仓，画不出分布")
    if not clean[held].std(ddof=1) > TOL:
        raise ShapeError("持仓的日子收益都一样，画不出分布")
    scale = TARGET / (sd * YEAR**0.5)
    y = clean * scale
    sums, cut = month_sums(y)
    months = None
    if len(sums) >= MIN_MONTHS and sums.std() > TOL:
        months = spread_of(sums, MONTH_STEP, MONTH_EDGE)
    return Shape(
        scale=scale,
        days=len(y),
        aside=int((~held).sum()),
        missing=int(len(given) - len(clean)),
        first=y.index[0],
        last=y.index[-1],
        daily=spread_of(y[held]),
        months=months,
        cut_months=cut,
        average=average_of(y, sums if months is not None else None),
        market=after_market(y, market),
        by_weights=weights is not None,
    )


# ----------------------------------------------------------------------------- beside the base book
def sharpe(daily: pd.Series) -> Optional[float]:
    """The mean day over the sd of the days (ddof 1), times sqrt(252), of a return above cash; None where it has none."""
    x = daily.dropna()
    if len(x) < 2 or not x.std(ddof=1) > TOL:
        return None
    return float(x.mean() / x.std(ddof=1) * YEAR**0.5)


@dataclass(frozen=True)
class Beside:
    """A strategy beside the old base book, both cut to the days between which both have data."""

    sharpe: Optional[float]  # of the strategy, on those days
    base_sharpe: Optional[float]  # of the base book, on the same days
    corr: Optional[float]  # of their calendar months; None below MIN_MONTHS months
    months: int
    first: pd.Timestamp
    last: pd.Timestamp


def month_correlation(a: pd.Series, b: pd.Series) -> Tuple[Optional[float], int]:
    """The correlation of two daily series read on calendar months, and the number of months. Each is cut to the days
    both series span, and a month is its days compounded. Months, because a screen's day runs from open to open and a
    review's from close to close (``alpha_research.portfolio.basket``, two clocks). None below :data:`MIN_MONTHS`.
    """
    a, b = a.dropna(), b.dropna()
    if a.empty or b.empty:
        return None, 0
    lo, hi = max(a.index[0], b.index[0]), min(a.index[-1], b.index[-1])

    def months(x: pd.Series) -> pd.Series:
        x = x.loc[lo:hi]
        return (1 + x).groupby(x.index.to_period("M")).prod() - 1

    left, right = months(a).align(months(b), join="inner")
    if len(left) < MIN_MONTHS or not (left.std() > TOL and right.std() > TOL):
        return None, len(left)
    return float(np.corrcoef(left, right)[0, 1]), len(left)


def beside(daily: pd.Series, base: pd.Series) -> Optional[Beside]:
    """Sharpe and correlation of ``daily`` with the old base book ``base``, on the days both span; None without any."""
    daily, base = daily.dropna(), base.dropna()
    if daily.empty or base.empty:
        return None
    lo, hi = max(daily.index[0], base.index[0]), min(daily.index[-1], base.index[-1])
    mine, its = daily.loc[lo:hi], base.loc[lo:hi]
    if mine.empty or its.empty:
        return None
    corr, months = month_correlation(mine, its)
    return Beside(sharpe(mine), sharpe(its), corr, months, lo, hi)


def above_line(own: float, corr: float, base: float) -> float:
    """By how much a Sharpe ratio is above the line ``corr x base``. Above 0, a small helping of the strategy raises
    the Sharpe ratio of the mix with the base book; below 0 it does not. The derivative of the mix's Sharpe ratio at a
    share of 0 is (sd of the strategy / sd of the base) x (own - corr x base): exact where all three are read on the
    same returns.
    """
    return own - corr * base


def sharpe_error(first: pd.Timestamp, last: pd.Timestamp) -> float:
    """About how far a Sharpe ratio of the past is off: 1 / sqrt(years)."""
    return 1.0 / (max((last - first).days, 1) / 365.25) ** 0.5


def common_window(
    spans: Sequence[Tuple[pd.Timestamp, pd.Timestamp]],
    first: pd.Timestamp,
    last: pd.Timestamp,
    slack: int = 5,
) -> Optional[Tuple[pd.Timestamp, pd.Timestamp]]:
    """One stretch of days for many series: it ends at ``last``, starts at one of their first days (never before
    ``first``), and is the one with the most series x days inside. ``spans``: each series' first and last day. A series
    is inside when it lacks at most ``slack`` calendar days at either end. None where no series reaches ``last``.
    """
    late = pd.Timedelta(days=slack)
    alive = [max(a, first) for a, b in spans if b >= last - late]
    if not alive:
        return None

    def worth(start: pd.Timestamp) -> Tuple[int, int]:
        inside = sum(a <= start + late for a in alive)
        days = (last - start).days
        return inside * days, days

    return max(sorted(set(alive)), key=worth), last


def covers(
    span: Tuple[pd.Timestamp, pd.Timestamp],
    window: Tuple[pd.Timestamp, pd.Timestamp],
    slack: int = 5,
) -> bool:
    """Whether a series with this first and last day has the whole of ``window``, to ``slack`` calendar days."""
    late = pd.Timedelta(days=slack)
    return span[0] <= window[0] + late and span[1] >= window[1] - late


# ----------------------------------------------------------------------------- the sentences
def percent(x: float, digits: int = 1) -> str:
    """0.052 -> '5.2%'. A loss too small to show is 0.0%, not -0.0%."""
    said = f"{x:.{digits}%}"
    return said.lstrip("-") if float(said[:-1]) == 0 else said


def _expected(days: float) -> str:
    """'该有 3.3 天': a count the bell curve expects, in words."""
    if days < 0.5:
        return "该有不到 1 天"
    return f"该有 {days:.1f} 天" if days < 10 else f"该有 {days:.0f} 天"


def days_how(shape: Shape) -> str:
    said = (
        "怎么看：柱子比橙色线高的地方，这样的日子比钟形曲线说的多。"
        "横轴是一天赚或亏多少（扣掉现金利息，按一年波动 10% 折算），蓝色柱子是真实的天数，"
        "橙色线是平均和波动都一样的钟形曲线该有的天数。最两头的柱子是开口的，装着亏超过 4% 和赚超过 4% 的全部日子。"
    )
    if shape.aside and shape.by_weights:
        said += f"手里什么都没拿的 {shape.aside} 天没有画进来（平均和 t 用全部日子）。"
    elif shape.aside:
        said += f"收益正好是 0 的 {shape.aside} 天没有画进来（这条读不到持仓，不等于确切的空仓天数；平均和 t 用全部日子）。"
    return said


def days_says(shape: Shape) -> str:
    d = shape.daily
    fat = d.far >= max(2 * d.far_bell, d.far_bell + 3)
    sharp = d.near > 1.1 * d.near_bell
    counts = f"离平均超过 3 倍波动的有 {d.far} 天，钟形曲线说只{_expected(d.far_bell)}"
    if fat and sharp:
        said = f"中间更尖、两头更长：平常的日子比钟形曲线说的更平静，很大的涨跌却多得多（{counts}）。"
    elif fat:
        said = f"两头比钟形曲线长：很大的涨跌多得多（{counts}）。"
    elif sharp:
        said = "中间比钟形曲线尖：平静的日子更多，两头没有长出很多。"
    else:
        said = "每天的赚亏和钟形曲线差得不远。"
    if d.skew <= -0.3:
        side = "亏的一边拖得更长。"
    elif d.skew >= 0.3:
        side = "赚的一边拖得更长。"
    else:
        side = "两边大致对称。"
    return "说明什么：" + said + side


def tail_how() -> str:
    return (
        "怎么看：左边的柱子比橙色线高，就是大跌比钟形曲线说的多。"
        "这张只放大亏得多的日子，蓝色柱子是真实的天数；最左边的柱子是开口的，装着亏超过 4% 的全部日子。"
    )


def _far_more(tail: Tail) -> bool:
    """At least twice the bell curve's days, and at least 3 days more: "far more" in the words below."""
    return tail.count >= 2 * tail.bell and tail.count - tail.bell >= 3


def many_big_losses(daily: Spread) -> bool:
    """:func:`_far_more` below -2%."""
    return _far_more(daily.tails[0])


def _deeper_far_more(daily: Spread) -> Optional[Tail]:
    """The deepest of -3% and -4% where the days are far more than the bell curve's (:func:`_far_more`, its days taken
    as at least 1 here), or None. The days below -4% are what the open bar at the left holds.
    """
    open_bar = daily.bars[0]
    deeper = (daily.tails[1], Tail(-DAY_EDGE, open_bar.count, open_bar.bell))
    found = [t for t in deeper if _far_more(Tail(t.level, t.count, max(t.bell, 1.0)))]
    return found[-1] if found else None


def _beside_the_bell(tail: Tail) -> str:
    """The days of a depth beside the bell curve's, in words, where they are not :func:`_far_more`. "About as many" is
    fewer than 3 days apart, or within a quarter: 64 days against 40 are more, not about as many.
    """
    more = tail.count - tail.bell
    if more >= 3 and tail.count >= 1.25 * tail.bell:
        return "比钟形曲线说的多一些"
    if more <= -3 and tail.count <= tail.bell / 2:
        return "比钟形曲线说的少得多"
    if more <= -3 and tail.count <= tail.bell / 1.25:
        return "比钟形曲线说的少一些"
    return "和钟形曲线说的差不多"


def tail_says(daily: Spread) -> str:
    two, three = daily.tails
    deep = _deeper_far_more(daily)
    worst = (
        f"最差一天亏 {-daily.worst:.1%}（{daily.worst_when}）。"
        if daily.worst < 0
        else "没有亏钱的日子。"
    )
    both = (
        f"亏超过 2% 的有 {two.count} 天，钟形曲线说{_expected(two.bell)}；"
        f"亏超过 3% 的有 {three.count} 天，钟形曲线说{_expected(three.bell)}。"
    )
    if deep and deep.level < three.level:
        both = (
            both[:-1]
            + f"；亏超过 {-deep.level:.0%} 的有 {deep.count} 天，钟形曲线说{_expected(deep.bell)}。"
        )
    if two.count == 0:
        said = f"一天亏超过 2% 的日子一天也没有（钟形曲线说{_expected(two.bell)}）。"
    elif many_big_losses(daily):
        said = f"大跌的日子比钟形曲线说的多得多：{both}拿钟形曲线估大跌，会估得太少。"
    elif deep:  # not far more below -2%, far more deeper down
        said = f"亏超过 2% 的日子{_beside_the_bell(two)}，亏超过 {-deep.level:.0%} 的却多得多：{both}拿钟形曲线估最深的大跌，会估得太少。"
    else:
        said = f"大跌的日子{_beside_the_bell(two)}：{both}"
    return "说明什么：" + said + worst


def months_how(shape: Shape) -> str:
    said = "怎么看：和每天那张一样的画法，换成按月加起来，看柱子是不是更贴着橙色线。" "只算完整的月份，蓝色柱子是月数；最两头的柱子是开口的。"
    if shape.cut_months:
        said += f"{shape.cut_months} 个没走完的月份没有画进来。"
    return said


def months_says(shape: Shape) -> str:
    if shape.months is None:
        return f"说明什么：完整的月份不到 {MIN_MONTHS} 个，这张图不画。"
    day, month = shape.daily.excess_kurtosis, shape.months.excess_kurtosis
    if month <= 1 and day > 1:
        said = "一天天看两头很长，按月加起来就接近钟形曲线了。t 值看的是很多天的平均，所以仍然可以读。"
    elif month <= 1:
        said = "按天和按月看都接近钟形曲线，t 值可以照常读。"
    elif month < day:
        said = "按月加起来比按天更接近钟形曲线，但两头还是偏长。t 值可以参考，不要读得太死。"
    else:
        said = "按月加起来并没有更接近钟形曲线，t 值要打折看。"
    return "说明什么：" + said


def average_title(average: Average) -> str:
    """The title of the picture of the average; the page puts the strategy's name before it."""
    if average.side > 0:
        return "平均收益在红线右边，不太像运气"
    if average.side < 0:
        return "平均收益在左边的红线以外，平均在亏"
    return "平均收益没有到红线，分不出是不是运气"


def average_how() -> str:
    return (
        "怎么看：蓝色钟形和灰色钟形分得越开，越不像光靠运气。"
        "横轴是平均每年比现金多赚多少。灰色钟形以零为中心：如果真实本事是零，光靠运气，平均会落在哪里。"
        "蓝色钟形以算出来的平均（虚线）为中心：真正的平均大概在哪里，涂色的是九成的范围。"
        "红线是 10% 显著性的位置（两边一起算），平均是负的时候左边再画一条对称的。"
    )


def average_says(average: Average) -> str:
    a = average
    t = f"t = {a.t:.2f}"
    width = f"九成的范围是每年 {percent(a.low)} 到 {percent(a.high)}"
    if a.side > 0:
        said = f"实际在红线右边（{t}），只靠运气一般做不到这么高。但具体是多少还不准，{width}。"
    elif a.side < 0:
        said = f"亏到了左边的红线以外（{t}），只是运气差的话一般亏不到这么多。{width}。"
    elif a.yearly > 0:
        said = f"实际是正的，但还没到红线（{t}），这么长的数据里运气也能做出这样的平均。{width}。"
    else:
        said = f"平均下来没有比现金多赚（{t}），也分不出是不是运气。{width}。"
    return "说明什么：" + said


def t_sentence(average: Average) -> str:
    """What t is, with the strategy's own numbers."""
    a = average
    if a.p < 0.001:
        chance = "不到 0.1%"
    else:  # one decimal where a whole number would read as the red line's own 10%
        fine = a.p < 0.01 or 0.09 <= a.p < 0.11
        chance = f"大约是 {a.p:.1%}" if fine else f"大约是 {a.p:.0%}"
    below = "在零下面，" if a.t < 0 else ""
    return (
        f"t = {a.t:.2f} 是平均每年多赚的 {percent(a.yearly)} 除以这个平均的误差 {percent(a.se)}，"
        f"也就是平均{below}离零有 {abs(a.t):.2f} 个误差远；"
        f"如果真实本事是零，光靠运气偏得这么远（两边一起算）的机会{chance}。"
    )


def disagreement(average: Average) -> str:
    """Said only when the plain t or the t of months falls on another side of the red line."""
    a = average
    if not a.disagree:
        return ""
    said = f"注意：几种算法不在红线的同一边。考虑了前后日子牵连的 t 是 {a.t:.2f}，简单算的是 {a.plain_t:.2f}"
    if a.month_t is not None:
        said += f"，按整月算的是 {a.month_t:.2f}"
    return said + "。这个结论要打折看。"


def market_says(shape: Shape) -> str:
    after = shape.market
    if after is None:
        return ""
    lead = f"扣掉跟着 S&P 500 走的部分以后，t = {after.t:.2f}"
    side, own = side_of(after.t), shape.average.side
    if side > 0 and own > 0:
        said = "仍在红线右边：赚的不只是跟着股市涨。"
    elif side > 0:
        said = "到了红线右边：跟股市无关的那部分比总数看得清楚。"
    elif side < 0:
        said = "落到左边的红线以外：扣掉股市以后，比零低得不太像光靠运气（看的条数多，总会有几条这样）。"
    elif own > 0:
        said = "没到红线：上面的平均有一部分是跟着股市涨赚来的。"
    else:
        said = "没到红线：扣掉股市以后，分不出是不是运气。"
    return f"{lead}，{said}（{SAME_CLOCK}）"


def luck_sentence(looked: int, right: int) -> str:
    """The line near the top: how many stand right of the red line, beside how many would by luck."""
    by_luck = round(RIGHT_BY_LUCK * looked, 1)
    return (
        f"存着每日收益、画在这里的策略一共 {looked} 条。"
        f"就算它们全都没有本事，光靠运气大约也会有 {by_luck:g} 条落到红线右边；实际有 {right} 条。"
    )


def ranking_how() -> str:
    """Under the picture of all strategies against one red line, in t."""
    return (
        "怎么看：圆点在红线右边的，平均收益不太像光靠运气。"
        "每条策略一行，圆点是它的 t 值，横杠是圆点左右各 1.645，红线是大家共用的、10% 显著性的位置"
        "（两边一起算），从上到下按 t 值排；S&P 500 和 60/40 只是参照。"
        "用 t 值当尺子，是因为各条的年数不同，换成每年百分之几时红线各不相同"
        "（一年波动 10%、有 T 年数据时大约是 1.645 × 10% ÷ √T）。"
    )


def ranking_says(looked: int, right: int, left: int) -> str:
    """``looked`` strategies (yardsticks not counted), ``right`` of the red line and ``left`` of its mirror."""
    if not looked:
        return "说明什么：还没有可以画的策略。"
    by_luck = round(RIGHT_BY_LUCK * looked, 1)
    if not right:
        said = f"{looked} 条里一条也没有落到红线右边。"
    elif right <= 2 * RIGHT_BY_LUCK * looked:
        said = f"落到红线右边的有 {right} 条，光靠运气大约也会有 {by_luck:g} 条，差得不多，不能当成本事。"
    else:
        said = (
            f"有 {right} 条在红线右边，比光靠运气的大约 {by_luck:g} 条多得多。"
            "不过这些策略彼此相像，又都用过同一段数据，不能一条一条都当成本事。"
        )
    if left:
        said += (
            f"另有 {left} 条的 t 低于 −{Z}（左边对称的位置，图里没画线）；"
            f"全都没有本事的话，光靠运气大约也会有 {by_luck:g} 条低于它。"
        )
    return "说明什么：" + said
