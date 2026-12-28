"""The small calculations of the basket page's 危机时期 block (G293), each with its answer worked out by hand.

The stretches and the holdings are G309's (``bad_times``, ``held``) and have their own tests. Every series is made up.
"""

from math import sqrt

import pandas as pd
import pytest

from alpha_research.portfolio import bad_times as bt
from alpha_research.portfolio import basket_periods as bp

pytestmark = pytest.mark.unit


def days(n, start="2020-01-06"):
    return pd.bdate_range(start, periods=n)


def test_by_hand_holdings_by_class_are_averaged_long_and_short_apart():
    rows = pd.DataFrame(
        {
            "SPY": [0.5, 0.3],
            "QQQ": [0.2, -0.2],
            "IEF": [-0.4, -0.2],
            "XYZ": [0.1, 0.0],
            "GLD": [0.0, 0.0],
        },
        index=days(2),
    )
    got = bp.by_class(rows)
    # shares, long: (0.5 + 0.2) and 0.3 -> 0.5; short: nothing and -0.2 -> -0.1
    assert got["股票"] == pytest.approx((0.5, -0.1))
    # Treasuries only short: -0.4 and -0.2 -> -0.3
    assert got["中长期美债"] == pytest.approx((0.0, -0.3))
    assert got["其他"] == pytest.approx((0.05, 0.0))  # a fund no class lists
    assert "商品" not in got  # held at nothing
    assert list(got) == ["股票", "中长期美债", "其他"]  # the classes' own order


def test_by_hand_a_class_is_listed_from_one_twentieth_of_a_percent():
    rows = pd.DataFrame({"GLD": [0.0006, 0.0004]}, index=days(2))  # 0.05% on average
    assert bp.by_class(rows)["商品"] == pytest.approx((0.0005, 0.0))
    assert bp.by_class(rows.iloc[1:]) == {}  # 0.04%: nothing to say


def test_by_hand_a_fund_of_each_kind_is_put_in_its_own_word():
    one_each = "SMH EWJ IEI ZROZ SHYG AGG UNG BIL 6A VXX ZZZ".split()
    got = bp.by_class(pd.DataFrame(0.05, index=days(1), columns=one_each))
    assert {k: round(v[0], 2) for k, v in got.items()} == {
        "股票": 0.10,  # an industry fund and a country fund
        "中长期美债": 0.10,
        "信用债": 0.05,
        "其他债券": 0.05,
        "商品": 0.05,
        "短债": 0.05,
        "外汇期货": 0.05,
        "波动率": 0.05,
        "其他": 0.05,
    }
    listed = [f for funds in bp.CLASSES.values() for f in funds]
    assert len(listed) == len(set(listed))  # no ticker in two classes


def test_by_hand_a_years_pace_and_volatility():
    daily = pd.Series([0.01, -0.01, 0.01, -0.01, 0.002], index=days(5))
    pace, rough = bp.yearly(daily)
    # the average day is 0.002 / 5 = 0.0004; times 252
    assert pace == pytest.approx(0.0004 * 252)
    # squares of the distances from 0.0004: two of 0.0096, two of 0.0104, one of 0.0016; over 4
    spread = sqrt((2 * 0.0096**2 + 2 * 0.0104**2 + 0.0016**2) / 4)
    assert rough == pytest.approx(spread * sqrt(252))
    assert bp.yearly(daily.iloc[:1]) == (None, None)
    assert bp.yearly(daily.iloc[:0]) == (None, None)


def level_of(*values):
    return pd.Series(values, index=days(len(values)), dtype=float)


def test_by_hand_a_fall_is_open_until_a_close_is_again_the_years_high():
    back = level_of(100, 90, 95, 100)  # down exactly 10%, then back to 100
    (fall,) = bt.crashes(back)
    assert list(fall) == [back.index[1]]
    assert not bp.still_open(back, fall)
    open_ = level_of(100, 90, 95, 99.9)  # not back
    (fall,) = bt.crashes(open_)
    assert bp.still_open(open_, fall)
    last = level_of(100, 101, 90)  # the last close is the low itself
    (fall,) = bt.crashes(last)
    assert bp.still_open(last, fall)


def test_by_hand_only_the_last_fall_can_be_open():
    # the first fall ends at 100 again, the second (from 100) does not
    two = level_of(100, 89, 100, 88, 90)
    first, second = bt.crashes(two)
    assert not bp.still_open(two, first) and bp.still_open(two, second)
