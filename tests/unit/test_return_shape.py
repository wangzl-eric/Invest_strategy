"""The shape of a strategy's returns (G306): hand-worked numbers, the edge cases, every wording of the sentences.

Every series is made up by hand to check the arithmetic, except the one known-answer test at the end, which reads the
saved days of the old base book and skips where they are absent (CI).
"""

from __future__ import annotations

import math
import re
from dataclasses import replace

import numpy as np
import pandas as pd
import pytest

from alpha_research.portfolio import return_shape as rs

pytestmark = pytest.mark.unit


def _series(values, start="2024-01-02"):
    values = list(values)
    return pd.Series(
        values, index=pd.bdate_range(start, periods=len(values)), dtype=float
    )


def _phi(z):
    return 0.5 * (1.0 + math.erf(z / math.sqrt(2.0)))


# ----------------------------------------------------------------------------- the average and how sure it is
def test_newey_west_on_four_days_by_hand():
    # days 4%, 2%, 0%, -2%: mean 1%; deviations 3, 1, -1, -3 (in %)
    # g0 = (9 + 1 + 1 + 9) / 4 = 5 (in %^2); g1 = (1*3 + -1*1 + -3*-1) / 4 = 5/4
    # lags = floor(4 * (4/100)^(2/9)) = 1, Bartlett weight 1 - 1/2
    # variance of one day = g0 + 2 * 1/2 * g1 = 6.25, of the mean 6.25 / 4, so the standard error is 1.25%
    a = rs.average_of(_series([0.04, 0.02, 0.0, -0.02]))
    assert a.lags == 1
    assert a.yearly == pytest.approx(252 * 0.01)
    assert a.se == pytest.approx(252 * 0.0125)
    assert a.t == pytest.approx(0.01 / 0.0125)  # 0.8
    assert a.p == pytest.approx(2 * _phi(-0.8))
    assert a.red == pytest.approx(1.645 * 252 * 0.0125)
    assert (a.low, a.high) == pytest.approx((a.yearly - a.red, a.yearly + a.red))
    # the plain one: sd (ddof 1) = sqrt(20 / 3) %, over sqrt(4)
    assert a.plain_t == pytest.approx(0.01 / (math.sqrt(20e-4 / 3) / 2))  # 0.7746
    assert a.month_t is None and a.side == 0 and not a.disagree


def test_the_side_of_the_red_line():
    assert [rs.side_of(t) for t in (1.646, 1.645, 0.0, -1.645, -1.646)] == [
        1,
        0,
        0,
        0,
        -1,
    ]
    assert rs.side_of(None) is None


def test_the_t_of_whole_months_and_a_disagreement():
    # month sums 1%, 3%, 2%: mean 2%, sd 1%, so t = 2 / (1 / sqrt 3) = 3.4641
    a = rs.average_of(_series([0.04, 0.02, 0.0, -0.02]), pd.Series([0.01, 0.03, 0.02]))
    assert a.month_t == pytest.approx(2 * math.sqrt(3))
    assert (a.side, a.plain_side, a.month_side) == (0, 0, 1)
    assert a.disagree


# ----------------------------------------------------------------------------- one picture
def test_skewness_kurtosis_and_tails_by_hand():
    # days -4%, 1%, 1%, 1%, 1%: mean 0; m2 = (16 + 4) / 5 = 4, m3 = (-64 + 4) / 5 = -12, m4 = (256 + 4) / 5 = 52
    # sample skewness = sqrt(5 * 4) / 3 * (-12 / 4^1.5) = -sqrt 5
    # sample excess kurtosis = 4 / (3 * 2) * (6 * (52 / 16 - 3) + 6) = 5
    # sd (ddof 1) = sqrt(20 / 4) = sqrt 5 %
    s = rs.spread_of(_series([-0.04, 0.01, 0.01, 0.01, 0.01]))
    assert s.n == 5
    assert s.mean == pytest.approx(0.0, abs=1e-15)
    assert s.sd == pytest.approx(math.sqrt(5) / 100)
    assert s.skew == pytest.approx(-math.sqrt(5))
    assert s.excess_kurtosis == pytest.approx(5.0)
    assert (s.worst, s.worst_when) == (-0.04, "2024-01-02")
    assert (s.best, s.best_when) == (0.01, "2024-01-03")  # the first of equals
    two, three = s.tails
    assert (two.level, two.count) == (-0.02, 1)
    assert two.bell == pytest.approx(5 * _phi(-2 / math.sqrt(5)))  # 0.93 days
    assert (three.level, three.count) == (-0.03, 1)
    assert three.bell == pytest.approx(5 * _phi(-3 / math.sqrt(5)))  # 0.45 days
    # within half a sd (1.118%) of the mean: the four days at 1%; past three sd (6.7%): none
    assert (s.near, s.far) == (4, 0)
    assert s.near_bell == pytest.approx(5 * (_phi(0.5) - _phi(-0.5)))
    assert s.far_bell == pytest.approx(5 * 2 * _phi(-3))


def test_no_day_falls_out_of_the_bars():
    # one day beyond 4% on each side, one exactly on each outer edge, one on an inner edge
    values = [-0.06, -0.04, -0.02, 0.0001, 0.0399, 0.04, 0.05]
    s = rs.spread_of(_series(values))
    assert len(s.bars) == 34  # 32 of 0.25 points from -4% to 4%, one open at each end
    low, high = s.bars[0], s.bars[-1]
    assert (low.low, low.high, low.count) == (None, -0.04, 1)
    assert (high.low, high.high, high.count) == (0.04, None, 2)  # 4% and 5%
    assert low.open and high.open and not s.bars[1].open
    at = {b.low: b.count for b in s.bars[1:-1]}
    # a bar takes its lower edge: -4% and -2% stand in the bar that starts there
    assert at[-0.04] == 1 and at[-0.02] == 1 and at[0.0] == 1 and at[0.0375] == 1
    assert sum(b.count for b in s.bars) == len(values)
    assert sum(b.bell for b in s.bars) == pytest.approx(len(values))
    # "below -2%" is strict, and is what the bars under -2% hold
    assert s.tails[0].count == 2
    assert sum(b.count for b in s.bars if b.high is not None and b.high <= -0.02) == 2


def test_the_bars_of_the_big_losses():
    s = rs.spread_of(_series([-0.06, -0.02, 0.0, 0.01, 0.02]))
    tail = rs.tail_bars(s)
    assert tail[0].low is None and tail[-1].high == pytest.approx(-0.015)
    assert sum(b.count for b in tail) == 2


# ----------------------------------------------------------------------------- months
def test_month_sums_by_hand_and_the_unfinished_months():
    # January starts on the 2nd (the 1st is a holiday) and March ends on the 28th (the 29th was Good Friday): both whole.
    # April stops on the 10th: left out and counted.
    days = [
        "2024-01-02",
        "2024-01-31",
        "2024-02-15",
        "2024-03-01",
        "2024-03-28",
        "2024-04-10",
    ]
    y = pd.Series([0.01, 0.02, -0.01, 0.005, 0.005, 0.5], index=pd.to_datetime(days))
    sums, cut = rs.month_sums(y)
    assert [str(m) for m in sums.index] == ["2024-01", "2024-02", "2024-03"]
    # summed, not compounded: 1 + 2, -1, 0.5 + 0.5
    np.testing.assert_allclose(sums.to_numpy(), [0.03, -0.01, 0.01])
    assert cut == 1


def test_an_unfinished_first_month():
    # from the 4th of January (two sessions missing beside the holiday) to the 10th of April
    y = _series([0.01] * 70, start="2024-01-04")
    assert y.index[-1] == pd.Timestamp("2024-04-10")
    sums, cut = rs.month_sums(y)
    assert [str(m) for m in sums.index] == ["2024-02", "2024-03"]
    assert cut == 2


def test_only_one_unfinished_month_leaves_nothing():
    sums, cut = rs.month_sums(_series([0.01, 0.02], start="2024-01-10"))
    assert len(sums) == 0 and cut == 1


def test_the_month_picture_has_bars_of_one_point_with_open_ends():
    sums = pd.Series(
        [-0.12, -0.005, 0.005, 0.11],
        index=pd.period_range("2024-01", periods=4, freq="M"),
    )
    s = rs.spread_of(sums, step=rs.MONTH_STEP, edge=rs.MONTH_EDGE)
    assert len(s.bars) == 22
    assert (s.bars[0].count, s.bars[-1].count) == (1, 1)
    assert sum(b.count for b in s.bars) == 4
    assert (s.worst_when, s.best_when) == ("2024-01", "2024-04")


# ----------------------------------------------------------------------------- the whole shape
def _two_years():
    """500 weekdays from 2024-01-02: +1% and -0.8% by turns."""
    return _series([0.01, -0.008] * 250)


def test_one_constant_brings_the_days_to_ten_per_cent():
    # by turns a = 1% and b = -0.8%: mean 0.1%, every deviation 0.9%, sd (ddof 1) = 0.9% * sqrt(500 / 499)
    y = _two_years()
    sd = 0.009 * math.sqrt(500 / 499)
    k = 0.10 / (sd * math.sqrt(252))
    shape = rs.return_shape(y)
    assert shape.scale == pytest.approx(k)
    assert shape.daily.sd * math.sqrt(252) == pytest.approx(0.10)
    assert shape.average.yearly == pytest.approx(252 * 0.001 * k)
    assert (shape.days, shape.aside, shape.missing) == (500, 0, 0)
    assert (shape.first, shape.last) == (y.index[0], y.index[-1])
    assert shape.market is None
    # size does not move a t
    assert shape.average.plain_t == pytest.approx(0.001 / (sd / math.sqrt(500)))
    assert rs.return_shape(y * 7).average.t == pytest.approx(shape.average.t)


def test_the_whole_months_of_a_shape():
    shape = rs.return_shape(_two_years())
    y = _two_years()
    # 500 weekdays end on 2025-12-01: that December is unfinished
    assert y.index[-1] == pd.Timestamp("2025-12-01")
    assert shape.cut_months == 1
    assert shape.months.n == 23
    want = (y * shape.scale).groupby(y.index.to_period("M")).sum().iloc[:-1]
    assert shape.months.mean == pytest.approx(want.mean())
    assert shape.average.month_t == pytest.approx(
        want.mean() / (want.std() / math.sqrt(23))
    )


def test_fewer_than_twelve_whole_months_draw_no_month_picture():
    shape = rs.return_shape(_two_years().iloc[:200])
    assert shape.months is None and shape.average.month_t is None
    assert rs.months_says(shape).endswith("这张图不画。")


def test_days_aside_are_left_out_of_the_picture_only():
    # 60 days held (+1% and -0.8% by turns), then 40 days of nothing
    y = _series([0.01, -0.008] * 30 + [0.0] * 40)
    shape = rs.return_shape(y)
    assert (shape.days, shape.aside, shape.daily.n) == (100, 40, 60)
    assert sum(b.count for b in shape.daily.bars) == 60
    # the average is of all 100 days: 60 * 0.1% / 100 = 0.06% a day
    assert shape.average.yearly == pytest.approx(252 * 0.0006 * shape.scale)
    assert shape.average.plain_t == pytest.approx(float(y.mean() / (y.std() / 10)))
    # the size is read on all days too
    assert shape.scale == pytest.approx(0.10 / (y.std() * math.sqrt(252)))
    # the bell curve is that of the days drawn
    assert shape.daily.mean == pytest.approx(0.001 * shape.scale)


def test_a_series_that_stands_aside_most_of_the_time():
    y = _series([0.0] * 900 + [0.01, -0.008] * 50)
    shape = rs.return_shape(y)
    assert (shape.days, shape.aside, shape.daily.n) == (1000, 900, 100)
    assert sum(b.count for b in shape.daily.bars) == 100
    # most months hold nothing and are still months: their sum is 0
    assert shape.months.n == len(rs.month_sums(y)[0])
    assert "收益正好是 0 的 900 天" in rs.days_how(shape)


def test_a_picture_or_an_average_that_cannot_be_made_is_refused():
    with pytest.raises(rs.ShapeError, match="只有 3 个数"):
        rs.spread_of(_series([0.01, 0.02, 0.03]))
    with pytest.raises(rs.ShapeError, match="都一样"):
        rs.spread_of(_series([0.01] * 10))
    with pytest.raises(rs.ShapeError, match="每天都一样"):
        rs.average_of(_series([0.01] * 10))


def test_what_counts_as_holding_something():
    y = _series([0.0, 0.0, 0.01, -0.002, 1e-12])
    # no weights: a day is aside when its return is 0 within 1e-9
    assert rs.days_held(y).tolist() == [False, False, True, True, False]
    # saved weights decide: a day with a position is held even when it earned nothing; a day with no position is aside,
    # even with a cost of getting out booked on it (the fourth day); a day the weights do not cover goes by its return
    weights = pd.DataFrame(
        {"A": [1.0, 0.0, 0.5, 0.0], "B": [0.0, 0.0, -0.5, 0.0]}, index=y.index[:4]
    )
    assert rs.days_held(y, weights).tolist() == [True, False, True, False, False]
    assert rs.days_held(y, weights["B"]).tolist() == [False, False, True, False, False]
    shape = rs.return_shape(
        _series([0.0] * 10 + [0.01, -0.008] * 30),
        weights=pd.Series(1.0, index=pd.bdate_range("2024-01-02", periods=5)),
    )
    assert (shape.aside, shape.daily.n) == (5, 65)
    assert shape.by_weights and not rs.return_shape(_two_years()).by_weights


def test_missing_days_are_dropped_and_counted():
    y = _two_years()
    y.iloc[[3, 100]] = np.nan
    y.iloc[7] = np.inf
    shape = rs.return_shape(y.sample(frac=1, random_state=0))  # order does not matter
    assert (shape.days, shape.missing) == (497, 3)
    assert shape.first == y.index[0]


@pytest.mark.parametrize(
    "series, words",
    [
        (pd.Series(dtype=float), "没有每日收益"),
        (_series([np.nan] * 80), "没有每日收益"),
        (_series([0.01, -0.01] * 29 + [0.01]), "只有 59 天"),
        (_series([0.0] * 80), "每天都一样"),
        (_series([0.001] * 80), "每天都一样"),
        (_series([0.0] * 77 + [0.01, -0.01, 0.02]), "只有 3 天有持仓"),
        (_series([0.0] * 70 + [0.01] * 10), "持仓的日子收益都一样"),
    ],
)
def test_a_series_that_cannot_be_read_is_refused_in_words(series, words):
    with pytest.raises(rs.ShapeError, match=words):
        rs.return_shape(series)


def test_a_date_twice_is_refused():
    y = _two_years()
    with pytest.raises(rs.ShapeError, match="同一天"):
        rs.return_shape(pd.concat([y, y.iloc[:1]]))


# ----------------------------------------------------------------------------- what is left after the market
def test_after_the_market():
    mkt = _series([0.012, -0.009, 0.004, -0.006] * 125)
    mine = 0.5 * mkt + _series([0.003, 0.001, -0.001, 0.001, -0.002] * 100)
    after = rs.after_market(mine, mkt)
    from alpha_research.backtests.stats.spanning import spanning_alpha

    want = spanning_alpha(mine, {"market": mkt})
    assert after.t == want["alpha_tstat"]
    assert after.beta == want["betas"]["market"]
    assert (after.days, after.lags) == (500, want["nw_lags"])
    assert after.yearly == want["alpha_annual"]
    # the market against itself leaves nothing to test; too few common days, neither
    assert rs.after_market(mkt, mkt * 2) is None
    assert rs.after_market(mine.iloc[:30], mkt) is None
    assert rs.after_market(mine, None) is None
    shape = rs.return_shape(mine, market=mkt)
    assert shape.market.t == pytest.approx(after.t)
    assert shape.market.beta == pytest.approx(after.beta * shape.scale)


# ----------------------------------------------------------------------------- the sentences
def _spread(**changes):
    base = rs.spread_of(_series([-0.04, 0.01, 0.01, 0.01, 0.01]))
    return replace(base, **changes)


def _shape(**changes):
    return replace(rs.return_shape(_two_years()), **changes)


def _average(t, yearly=0.05, **changes):
    base = rs.average_of(_series([0.04, 0.02, 0.0, -0.02]))
    side = rs.side_of(t)
    return replace(
        base,
        **{
            "t": t,
            "yearly": yearly,
            "se": 0.022,
            "p": 2 * _phi(-abs(t)),
            "side": side,
            "plain_side": side,
            "plain_t": t,
            **changes,
        },
    )


def test_how_to_read_the_days():
    plain = rs.days_how(_shape())
    assert plain.startswith("怎么看：") and "开口" in plain and "空仓" not in plain
    # with saved positions the days aside are days without one; without, only days that returned 0, and that is said
    held = rs.days_how(_shape(aside=40, by_weights=True))
    assert "什么都没拿的 40 天" in held and "不等于" not in held
    unknown = rs.days_how(_shape(aside=40))
    assert "收益正好是 0 的 40 天" in unknown and "不等于确切的空仓天数" in unknown


@pytest.mark.parametrize(
    "changes, words",
    [
        (dict(far=30, far_bell=3.0, near=600, near_bell=383.0), "中间更尖、两头更长"),
        (dict(far=30, far_bell=3.0, near=300, near_bell=383.0), "两头比钟形曲线长"),
        (dict(far=4, far_bell=3.0, near=600, near_bell=383.0), "中间比钟形曲线尖"),
        (dict(far=1, far_bell=3.0, near=385, near_bell=383.0), "差得不远"),
    ],
)
def test_what_the_days_say(changes, words):
    said = rs.days_says(_shape(daily=_spread(n=1000, skew=0.0, **changes)))
    assert said.startswith("说明什么：") and words in said


@pytest.mark.parametrize(
    "skew, words",
    [(-0.5, "亏的一边拖得更长"), (0.5, "赚的一边拖得更长"), (0.1, "两边大致对称")],
)
def test_which_side_is_longer(skew, words):
    assert words in rs.days_says(_shape(daily=_spread(skew=skew)))


def _tails(two, bell, three=0, bell3=0.2):
    return (rs.Tail(-0.02, two, bell), rs.Tail(-0.03, three, bell3))


@pytest.mark.parametrize(
    "tails, words",
    [
        (_tails(43, 3.3, 10, 0.1), "多得多"),
        (_tails(0, 3.3), "一天也没有"),
        (_tails(20, 60.0), "比钟形曲线说的少"),
        (_tails(5, 3.3), "差不多"),
        (_tails(48, 40.0, 4, 3.0), "大跌的日子和钟形曲线说的差不多"),
        (_tails(55, 40.0, 4, 3.0), "大跌的日子比钟形曲线说的多一些"),
        (_tails(65, 84.0, 4, 3.0), "大跌的日子比钟形曲线说的少一些"),
        (_tails(34, 40.0, 4, 3.0), "大跌的日子和钟形曲线说的差不多"),
    ],
)
def test_what_the_big_losses_say(tails, words):
    said = rs.tail_says(_spread(tails=tails))
    assert said.startswith("说明什么：") and words in said
    assert "最差一天亏 4.0%（2024-01-02）" in said


def test_the_count_the_bell_expects_is_said_plainly():
    said = rs.tail_says(_spread(tails=_tails(43, 3.3, 10, 0.1)))
    assert "43 天" in said and "3.3 天" in said and "不到 1 天" in said
    assert "60 天" in rs.tail_says(_spread(tails=_tails(20, 60.0)))


@pytest.mark.parametrize(
    "tails, words",
    [
        # as many as the bell curve's below -2%, many times its days below -3%: both halves are said
        (_tails(20, 22.0, 9, 1.5), "和钟形曲线说的差不多，亏超过 3% 的却多得多"),
        (_tails(12, 30.0, 9, 2.0), "比钟形曲线说的少得多，亏超过 3% 的却多得多"),
        # 60% more days than the bell curve's are more, not about as many
        (_tails(64, 40.0, 26, 8.0), "比钟形曲线说的多一些，亏超过 3% 的却多得多"),
    ],
)
def test_the_deepest_losses_are_not_hidden_behind_those_of_two_per_cent(tails, words):
    said = rs.tail_says(_spread(tails=tails))
    assert words in said and "会估得太少" in said
    assert not rs.many_big_losses(
        _spread(tails=tails)
    )  # the count of small_says is of -2%


def _deep(three, bell3, four, bell4, two=60, bell2=58.0):
    """A spread with these days below -2%, -3% and -4%; the last are what the open bar at the left holds."""
    base = _spread(tails=_tails(two, bell2, three, bell3))
    open_bar = replace(base.bars[0], count=four, bell=bell4)
    assert (open_bar.low, open_bar.high) == (None, -0.04)
    return replace(base, bars=(open_bar,) + base.bars[1:])


def test_far_more_days_at_a_deeper_bar_is_not_called_about_as_many():
    # made-up counts in the proportions of one book: below -3% 29 days against 15.07 (1.92 times, short of twice),
    # below -4% 12 days against 1.6 (7.5 times, 10 days more)
    said = rs.tail_says(_deep(29, 15.07, 12, 1.6))
    assert "亏超过 2% 的日子和钟形曲线说的差不多，亏超过 4% 的却多得多" in said
    assert "亏超过 4% 的有 12 天，钟形曲线说该有 1.6 天" in said and "会估得太少" in said
    assert "大跌的日子和钟形曲线说的差不多" not in said
    # the counts at -2% and -3% stay; those at -4% are added to them
    assert "亏超过 2% 的有 60 天，钟形曲线说该有 58 天" in said
    assert "亏超过 3% 的有 29 天，钟形曲线说该有 15 天" in said
    # the deepest depth where it holds is the one printed
    assert "亏超过 4% 的有 12 天" in rs.tail_says(_deep(31, 15.0, 12, 1.6))
    only_three = rs.tail_says(_deep(31, 15.0, 3, 1.6))
    assert "亏超过 3% 的有 31 天，钟形曲线说该有 15 天" in only_three and "4%" not in only_three
    # where -2% is far more already, the same: the deepest depth that holds is printed
    many = rs.tail_says(_deep(29, 15.07, 12, 1.6, two=40, bell2=10.0))
    assert "多得多" in many and "亏超过 4% 的有 12 天" in many
    # the bell's days count as at least 1: 4 days are 3 more than that, 3 days are not
    assert "亏超过 4% 的却多得多" in rs.tail_says(_deep(5, 4.0, 4, 0.1))
    assert "差不多" in rs.tail_says(_deep(5, 4.0, 3, 0.0))


def test_about_as_many_stays_where_no_depth_has_far_more():
    # 29 against 15.07 is short of twice, and 3 against 1.6 is neither twice nor 3 more
    said = rs.tail_says(_deep(29, 15.07, 3, 1.6))
    assert "大跌的日子和钟形曲线说的差不多" in said and "多得多" not in said
    assert "亏超过 2% 的有 60 天，钟形曲线说该有 58 天" in said
    assert "亏超过 3% 的有 29 天，钟形曲线说该有 15 天" in said


def test_a_series_that_never_lost_a_day_says_so():
    said = rs.tail_says(_spread(worst=0.001, tails=_tails(0, 0.0)))
    assert "没有亏钱的日子" in said and "该有不到 1 天" in said


def test_how_to_read_the_other_pictures():
    assert rs.tail_how().startswith("怎么看：")
    assert rs.average_how().startswith("怎么看：") and "红线" in rs.average_how()
    assert "没有画进来" not in rs.months_how(_shape(cut_months=0))
    assert "2 个没走完的月份没有画进来" in rs.months_how(_shape(cut_months=2))


@pytest.mark.parametrize(
    "day_kurt, month_kurt, words",
    [
        (15.0, 0.5, "按月加起来就接近钟形曲线了"),
        (0.4, 0.5, "按天和按月看都接近钟形曲线"),
        (15.0, 4.0, "两头还是偏长"),
        (3.0, 4.0, "没有更接近钟形曲线"),
    ],
)
def test_what_the_months_say(day_kurt, month_kurt, words):
    shape = _shape(
        daily=_spread(excess_kurtosis=day_kurt),
        months=_spread(excess_kurtosis=month_kurt),
    )
    said = rs.months_says(shape)
    assert said.startswith("说明什么：") and words in said


@pytest.mark.parametrize(
    "t, yearly, words",
    [
        (2.33, 0.052, "在红线右边"),
        (0.8, 0.02, "还没到红线"),
        (-0.8, -0.02, "没有比现金多赚"),
        (-2.5, -0.06, "左边的红线以外"),
    ],
)
def test_what_the_average_says(t, yearly, words):
    said = rs.average_says(_average(t, yearly))
    assert said.startswith("说明什么：") and words in said


@pytest.mark.parametrize(
    "t, words",
    [
        (2.33, "红线右边，不太像运气"),
        (0.8, "分不出是不是运气"),
        (-0.8, "分不出是不是运气"),
        (-2.5, "平均在亏"),
    ],
)
def test_the_title_of_the_average(t, words):
    assert words in rs.average_title(_average(t))


def test_a_negative_average_gets_the_mirror_line_too():
    up, down = _average(1.0, 0.02), _average(-1.0, -0.02)
    assert rs.red_lines(up) == (up.red,)
    assert rs.red_lines(down) == (down.red, -down.red)


@pytest.mark.parametrize(
    "right, left, words",
    [
        (0, 0, "一条也没有"),
        (4, 0, "差得不多"),  # by luck 2 of 40: up to twice that is not told apart
        (5, 0, "多得多"),
        (5, 2, "另有 2 条的 t 低于 −1.645（左边对称的位置，图里没画线）"),
    ],
)
def test_what_all_strategies_against_one_line_say(right, left, words):
    said = rs.ranking_says(40, right, left)
    assert said.startswith("说明什么：") and words in said
    assert "看过很多回数据才留下" not in said
    assert ("又都用过同一段数据" in said) == (right > 4)
    assert ("光靠运气大约也会有 2 条低于它" in said) == bool(left)
    assert "左边的红线" not in said  # that picture draws the right line only


def test_how_to_read_all_strategies():
    said = rs.ranking_how()
    assert said.startswith("怎么看：") and "1.645" in said and "√T" in said
    assert rs.ranking_says(0, 0, 0).endswith("还没有可以画的策略。")


def test_t_in_one_sentence_with_its_own_numbers():
    said = rs.t_sentence(_average(2.33, 0.052))
    assert "5.2%" in said and "2.2%" in said and "2.33" in said and "大约是 2%" in said
    assert "-5.2%" in rs.t_sentence(_average(-2.33, -0.052))
    assert "不到 0.1%" in rs.t_sentence(_average(5.0))
    assert "大约是 不到" not in rs.t_sentence(_average(5.0))
    # a chance next to the red line's own 10% keeps one decimal: t = 1.63 is short of the line, and its chance over 10%
    assert "大约是 10.3%" in rs.t_sentence(_average(1.63))
    assert "平均离零有 1.63 个误差远" in rs.t_sentence(_average(1.63))
    assert "平均在零下面，离零有 1.63 个误差远" in rs.t_sentence(_average(-1.63, -0.03))


def test_a_number_that_shows_as_nothing_has_no_minus():
    assert [rs.percent(x) for x in (-0.0001, 0.052, -0.052, 0.0)] == [
        "0.0%",
        "5.2%",
        "-5.2%",
        "0.0%",
    ]
    said = rs.average_says(_average(1.0, 0.02, low=-0.0001, high=0.04))
    assert "每年 0.0% 到 4.0%" in said


def test_what_the_top_of_the_page_says_of_t_and_of_the_line():
    assert "不要求每天的收益是 t 分布或钟形" in rs.T_NOTE
    assert "没到红线也不等于没通过" in rs.NOT_A_PASS
    assert "红线是 10% 显著性的位置" in rs.average_how()


def test_the_three_ts_on_different_sides_are_said():
    assert rs.disagreement(_average(2.0)) == ""
    said = rs.disagreement(_average(2.0, plain_t=1.2, plain_side=0))
    assert "不在红线的同一边" in said and "1.20" in said and "整月" not in said
    said = rs.disagreement(_average(2.0, month_t=1.1, month_side=0))
    assert "按整月算的是 1.10" in said


@pytest.mark.parametrize(
    "t, own, words",
    [
        (2.5, 2.6, "仍在红线右边"),
        (0.9, 2.6, "有一部分是跟着股市涨"),
        (2.5, 1.0, "比总数看得清楚"),
        (0.9, 1.0, "分不出是不是运气"),
        (-2.0, 1.0, "左边的红线以外"),
    ],
)
def test_what_is_left_after_the_market_says(t, own, words):
    after = rs.AfterMarket(t=t, yearly=0.01, beta=0.5, days=500, lags=5)
    said = rs.market_says(_shape(average=_average(own), market=after))
    assert words in said and "S&P 500" in said
    assert said.endswith("（大盘用和这条策略同样的时间算：开盘到开盘，或收盘到收盘）")


def test_a_loss_after_the_market_is_not_called_steady():
    after = rs.AfterMarket(t=-2.0, yearly=-0.01, beta=0.5, days=500, lags=5)
    said = rs.market_says(_shape(average=_average(1.0), market=after))
    assert "不太像光靠运气" in said and "总会有几条这样" in said and "稳定" not in said


def test_no_market_says_nothing():
    assert rs.market_says(_shape(market=None)) == ""


def test_the_line_about_luck():
    said = rs.luck_sentence(60, 12)
    assert "60 条" in said and "3 条" in said and "12 条" in said
    assert "2.5 条" in rs.luck_sentence(50, 1)


def test_the_words_of_the_page():
    """No 过线 / 没过线 or 达标, and no English beside t and the index's name."""
    said = [rs.tail_how(), rs.average_how(), rs.SIZE_NOTE, rs.NOT_A_PASS, rs.T_NOTE]
    said += [rs.ranking_how(), rs.ranking_says(40, 9, 1)]
    for t, yearly in ((2.3, 0.05), (0.5, 0.01), (-0.5, -0.01), (-2.3, -0.05)):
        a = _average(t, yearly, month_t=0.0, month_side=0)
        shape = _shape(average=a, market=rs.AfterMarket(t, 0.01, 0.5, 500, 5), aside=3)
        said += [rs.average_says(a), rs.t_sentence(a), rs.disagreement(a)]
        said += [rs.average_title(a)]
        said += [rs.days_how(shape), rs.days_says(shape), rs.tail_says(shape.daily)]
        said += [rs.months_how(shape), rs.months_says(shape), rs.market_says(shape)]
    said.append(rs.luck_sentence(40, 3))
    for text in said:
        assert not re.search("过线|达标", text), text
        assert not re.findall("[A-Za-z]{2,}", text.replace("S&P", "")), text


# ----------------------------------------------------------------------------- the known answer
def test_the_old_base_book_known_answer():
    from core.paths import shared_root

    run = shared_root() / "data/backtest_runs/d8cba4eb/daily_returns.parquet"
    bills = (
        shared_root()
        / "data_lake/clean/fred/macro/global/native/series_id=DTB3/part-000.parquet"
    )
    if not (run.exists() and bills.exists()):
        pytest.skip("the saved run or the bill rate is not on this computer")
    days = pd.read_parquet(run)
    days = days.set_index("date") if "date" in days.columns else days
    total = days.select_dtypes("number").iloc[:, 0]
    total.index = pd.to_datetime(total.index)
    rate = pd.read_parquet(bills)
    key = "reference_date" if "reference_date" in rate.columns else "date"
    rate = pd.Series(
        rate["value"].astype(float).to_numpy(), pd.to_datetime(rate[key])
    ).sort_index()
    rate = rate.dropna()
    cash = rate.reindex(total.index.union(rate.index)).ffill().shift(1)
    x = (total - cash.reindex(total.index) / 100 / 252).dropna()
    shape = rs.return_shape(x.loc["2005-09-02":"2025-03-25"])

    a, d = shape.average, shape.daily
    assert (shape.days, a.lags) == (4920, 9)
    assert round(100 * a.yearly, 2) == 5.20
    assert round(a.plain_t, 2) == 2.30
    assert round(a.t, 2) == 2.33
    assert d.tails[0].count == 43 and round(d.tails[0].bell, 1) == 3.3
    assert d.tails[1].count == 10
    assert (round(100 * d.worst, 2), d.worst_when) == (-6.68, "2020-03-18")
    assert (round(100 * d.best, 2), d.best_when) == (7.70, "2020-03-20")
    assert round(d.skew, 2) == -0.44
    assert round(d.excess_kurtosis, 2) == 15.31
    assert shape.cut_months == 1  # March 2025 stops on the 25th


# ----------------------------------------------------------------------------- beside the base book
def _by_month(values, start="2020-01"):
    """A daily series whose calendar months are exactly ``values``: all of a month's return is on its first day."""
    months = pd.period_range(start, periods=len(values), freq="M")
    days = pd.bdate_range(months[0].start_time, months[-1].end_time)
    out = pd.Series(0.0, index=days)
    for month, value in zip(months, values):
        out.loc[days[days.to_period("M") == month][0]] = value
    return out


def test_sharpe_of_four_days_by_hand():
    # days 3%, 1%, 1%, -1%: mean 1%, sd (ddof 1) = sqrt((4 + 0 + 0 + 4) / 3) %
    daily = _series([0.03, 0.01, 0.01, -0.01])
    assert rs.sharpe(daily) == pytest.approx(math.sqrt(3 / 8) * math.sqrt(252))


def test_sharpe_is_nothing_without_two_days_that_differ():
    assert rs.sharpe(_series([0.01])) is None
    assert rs.sharpe(_series([0.01, 0.01, 0.01])) is None
    assert rs.sharpe(_series([])) is None


def test_the_correlation_is_read_on_calendar_months():
    x = [0.01, -0.01, 0.01, -0.01] * 3
    a = _by_month(x)
    assert rs.month_correlation(a, a)[0] == pytest.approx(1.0)
    assert rs.month_correlation(a, -a)[0] == pytest.approx(-1.0)
    # up, up, down, down against up, down, up, down: the products cancel
    b = _by_month([0.01, 0.01, -0.01, -0.01] * 3)
    corr, months = rs.month_correlation(a, b)
    assert corr == pytest.approx(0.0, abs=1e-12) and months == 12


def test_the_same_month_counts_although_the_days_inside_it_differ():
    x = [0.02, -0.01, 0.03, 0.0, -0.02, 0.01] * 2
    a = _by_month(x)
    later = a.shift(3).fillna(0.0)  # each month's return three days on
    assert rs.month_correlation(a, later)[0] == pytest.approx(1.0)


def test_the_correlation_needs_twelve_months_and_two_series_that_move():
    a = _by_month([0.01, -0.01] * 5 + [0.01])  # eleven months
    assert rs.month_correlation(a, a) == (None, 11)
    flat = _by_month([0.0] * 12)
    assert rs.month_correlation(_by_month([0.01, -0.01] * 6), flat) == (None, 12)
    assert rs.month_correlation(a, a.iloc[:0]) == (None, 0)


def test_beside_cuts_both_to_the_days_both_span():
    base = _by_month([0.01, -0.01] * 9, start="2019-01")
    mine = _by_month([0.02, -0.01] * 9, start="2019-07")
    out = rs.beside(mine, base)
    assert (out.first, out.last) == (mine.index[0], base.index[-1])
    assert out.months == 12 and out.corr == pytest.approx(1.0)
    assert out.sharpe == pytest.approx(rs.sharpe(mine.loc[: base.index[-1]]))
    assert out.base_sharpe == pytest.approx(rs.sharpe(base.loc[mine.index[0] :]))
    assert rs.beside(mine, base.iloc[:0]) is None
    assert rs.beside(mine, _by_month([0.01] * 3, start="2030-01")) is None


@pytest.mark.parametrize("own_mean, raises", [(0.0006, True), (-0.0001, False)])
def test_a_small_addition_raises_the_mix_iff_it_is_above_the_line(own_mean, raises):
    # two made-up series: the base, and another that moves half with it
    up = np.array([1.0, 1.0, -1.0, -1.0] * 250)
    other = np.array([1.0, -1.0, 1.0, -1.0] * 250)
    base = _series(0.0004 + 0.008 * up)
    mine = _series(own_mean + 0.006 * up + 0.010 * other)
    corr = float(np.corrcoef(mine, base)[0, 1])
    side = rs.above_line(rs.sharpe(mine), corr, rs.sharpe(base))
    mixed = rs.sharpe(0.999 * base + 0.001 * mine)
    assert (side > 0) == raises and (mixed > rs.sharpe(base)) == raises


def test_the_error_of_a_sharpe_ratio_is_one_over_the_root_of_the_years():
    first, last = pd.Timestamp("2000-01-01"), pd.Timestamp("2016-01-01")
    assert rs.sharpe_error(first, last) == pytest.approx(0.25, rel=1e-3)


def test_one_window_for_many_series_takes_the_most_series_times_days():
    t = pd.Timestamp
    end = t("2020-01-01")
    spans = [(t(f"{y}-01-01"), end) for y in (2000, 2005, 2010, 2018)]
    spans.append((t("2001-01-01"), t("2015-01-01")))  # ends too early to be in any
    # 2000: 1 x 20 years; 2005: 2 x 15; 2010: 3 x 10, the same: the longer one; 2018: 4 x 2
    window = rs.common_window(spans, t("2000-01-01"), end)
    assert window == (t("2005-01-01"), end)
    assert [rs.covers(s, window) for s in spans] == [True, True, False, False, False]
    # never before the base book's first day
    assert rs.common_window(spans[:1], t("2008-01-01"), end) == (t("2008-01-01"), end)
    assert rs.common_window(spans[-1:], t("2000-01-01"), end) is None
    # a few days short at either end is still the whole window
    assert rs.covers((t("2005-01-04"), t("2019-12-30")), window)
