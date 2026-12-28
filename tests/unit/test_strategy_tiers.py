"""Three tiers of a saved strategy (G308): every case is worked out by hand in its comment. All series are made up.

The building blocks. ``c = 0.01``. ``UD`` is the four days ``(+1, +1, -1, -1)``, ``UDDU`` is ``(+1, -1, -1, +1)``, both
repeated 16 times: 64 days, mean 0, each the other's right angle, and a standard deviation (one degree of freedom) of
``sqrt(64 / 63)``. So a series of size ``c`` has a volatility a year of ``c sqrt(252 * 64 / 63) = c * 16``, and the one
number that brings it to 10% turns ``c`` into ``s = 0.10 / 16 = 0.00625``.

The t of the intercept. With a regressor of mean 0 at a right angle to the noise ``e``, the intercept is the mean ``a``
and its Newey-West variance is ``S / n^2`` with ``S = sum e^2 + 2 sum_l (1 - l / (L + 1)) sum_t e_t e_(t-l)``.
``n = 64`` gives ``L = floor(4 (0.64)^(2/9)) = 3``, weights 3/4, 2/4, 1/4.

* ``e = c UDDU``: the three lagged sums are ``-1, -62, +1`` times ``c^2``, so ``S = (64 - 63) c^2`` and ``t = 64 a / c``.
* ``e = c UD``:   the three lagged sums are ``+1, -62, -1`` times ``c^2``, so ``S = (64 - 61) c^2`` and
  ``t = 64 a / (sqrt(3) c)``.
"""

from __future__ import annotations

import math

import numpy as np
import pandas as pd
import pytest

from alpha_research.portfolio import tiers

pytestmark = pytest.mark.unit

C = 0.01
S = 0.00625  # C brought to 10% a year
UD = np.tile([1.0, 1.0, -1.0, -1.0], 16)
UDDU = np.tile([1.0, -1.0, -1.0, 1.0], 16)
UP_DOWN = np.tile([1.0, -1.0], 32)


def days(values, start="2019-01-02"):
    return pd.Series(
        np.asarray(values, float), pd.bdate_range(start, periods=len(values))
    )


# ----------------------------------------------------------------------------- the numbers and the three lines
def test_all_three_lines_make_the_first_tier():
    # book = a + c UDDU, trivial = c UD. a = 1.7 c / 64, so t = 64 a / c = 1.7 (above 1.645), beta 0.
    # Scaled, the daily mean is 1.7 s / 64 and the intercept a year 252 times that.
    a = 1.7 * C / 64
    got = tiers.judge(days(a + C * UDDU), days(C * UD))
    mean = 1.7 * S / 64
    assert got["n_days"] == 64 and got["days_left_out"] == 0
    assert got["avg_book"] == pytest.approx(252 * mean)
    assert got["avg_trivial"] == pytest.approx(0.0, abs=1e-12)
    assert got["sharpe_book"] == pytest.approx(252 * mean / 0.10)
    assert got["intercept"] == pytest.approx(252 * mean)
    assert got["beta"] == pytest.approx(0.0, abs=1e-9)
    assert got["t"] == pytest.approx(1.7)
    # the book: after the first day it has risen, so the fall from there is two days down, (1 - s + mean)^2 - 1,
    # and every four days end higher than they began
    assert got["fall_book"] == pytest.approx((1 - S + mean) ** 2 - 1)
    # the trivial one: up, up, down, down returns (1 - s^2)^2 of where it was, so it sinks all the way:
    # the peak is after the first two days, the low after the last
    assert got["fall_trivial"] == pytest.approx((1 - S**2) ** 32 / (1 + S) ** 2 - 1)
    assert (got["more"], got["beyond_luck"], got["no_deeper"]) == (True, True, True)
    assert tiers.tier(got, None) == 1
    assert tiers.tier(got, (False, False, False)) == 1


def test_line_two_fails_below_the_red_line():
    # as above with t = 1.6: it earned more and fell less, but that could be luck
    got = tiers.judge(days(1.6 * C / 64 + C * UDDU), days(C * UD))
    assert got["t"] == pytest.approx(1.6)
    assert (got["more"], got["beyond_luck"], got["no_deeper"]) == (True, False, True)
    assert tiers.tier(got, (True, True, True)) == 2
    assert tiers.tier(got, (True, True, False)) == 3
    assert tiers.tier(got, None) == 3


def test_line_one_fails_when_it_earned_less():
    # the mirror image: a mean of -1.7 s / 64 a day, so it earned less and the intercept is negative
    got = tiers.judge(days(-1.7 * C / 64 + C * UDDU), days(C * UD))
    assert got["avg_book"] == pytest.approx(-252 * 1.7 * S / 64)
    assert got["t"] == pytest.approx(-1.7)
    assert (got["more"], got["beyond_luck"]) == (False, False)


def test_line_three_fails_alone_when_the_fall_is_deeper():
    # book = a + c UD, trivial = c (+1, -1, ...). a = 2 sqrt(3) c / 64, so t = 2.
    # The book falls two days in a row, (1 - s + a')^2 - 1, about 1.2%. The trivial one only drifts: each pair of days
    # returns 1 - s^2 and its low is (1 - s^2)^32 / (1 + s) - 1, about 0.7%.
    a = 2 * math.sqrt(3) * C / 64
    got = tiers.judge(days(a + C * UD), days(C * UP_DOWN))
    mean = 2 * math.sqrt(3) * S / 64
    assert got["t"] == pytest.approx(2.0)
    assert got["fall_book"] == pytest.approx((1 - S + mean) ** 2 - 1)
    assert got["fall_trivial"] == pytest.approx((1 - S**2) ** 32 / (1 + S) - 1)
    assert got["fall_book"] < got["fall_trivial"] < 0
    assert (got["more"], got["beyond_luck"], got["no_deeper"]) == (True, True, False)
    assert tiers.tier(got, (False, True, True)) == 3


def test_the_intercept_is_of_the_regression_on_the_trivial_portfolio():
    # trivial x = c (1 + UP_DOWN): 2c and 0 by turns, mean c. book = a + 0.6 x + 0.8c UDDU. The noise is at a right
    # angle to the constant and to UP_DOWN, so beta = 0.6 and the intercept is a. The two have the same standard
    # deviation (0.36 + 0.64 = 1), so one number, s / c, brings both to 10%.
    # Newey-West: with a regressor whose mean equals its swing, the intercept's error is that of
    # u = e (1 - UP_DOWN) = 0.8s (0, -2, 0, +2) repeated. In units of 0.8s: sum u^2 = 128, the lagged sums are
    # 0, -124, 0, so S = 128 - 2 * 124 / 2 = 4 and the error is 2 * 0.8s / 64. So t = 64 a / (1.6 c): a = c / 20 is 2.
    # The book earned LESS than the trivial portfolio (0.65c against c a day) and still has an intercept above the
    # red line: a number made from the book's own mean alone would not pass this.
    a = C / 20
    trivial = C * (1 + UP_DOWN)
    got = tiers.judge(days(a + 0.6 * trivial + 0.8 * C * UDDU), days(trivial))
    assert got["beta"] == pytest.approx(0.6)
    assert got["intercept"] == pytest.approx(252 * S / 20)
    assert got["t"] == pytest.approx(2.0)
    assert got["avg_book"] == pytest.approx(252 * 0.65 * S)
    assert got["avg_trivial"] == pytest.approx(252 * S)
    # the trivial one never falls; the book's four days are +2.05, -0.75, +0.45, +0.85 (in c), so its deepest fall is
    # the second day alone
    assert got["fall_trivial"] == pytest.approx(0.0, abs=1e-12)
    assert got["fall_book"] == pytest.approx(-0.75 * S)
    assert (got["more"], got["beyond_luck"], got["no_deeper"]) == (False, True, False)


def test_the_same_t_on_calendar_months():
    # one day a month, so a month returns what that day did, and 64 months have the lags of 64 days: the same t.
    # Daily data of 64 days is three or four months, under the 60 a regression needs
    month_starts = pd.date_range("2015-01-01", periods=64, freq="MS")
    a = 2 * math.sqrt(3) * C / 64
    got = tiers.judge(
        pd.Series(a + C * UD, month_starts), pd.Series(C * UP_DOWN, month_starts)
    )
    assert got["t_month"] == pytest.approx(2.0)
    assert got["t_month"] == pytest.approx(got["t"])
    assert tiers.judge(days(a + C * UD), days(C * UP_DOWN))["t_month"] is None


def test_the_size_a_book_was_saved_at_changes_nothing():
    # three times the book and half the trivial one: both are scaled to 10% by their own constant
    book, trivial = C * UDDU + 1.7 * C / 64, C * UD
    once = tiers.judge(days(book), days(trivial))
    again = tiers.judge(days(3 * book), days(0.5 * trivial))
    for key in ("avg_book", "avg_trivial", "t", "fall_book", "fall_trivial"):
        assert again[key] == pytest.approx(once[key], abs=1e-12)


@pytest.mark.parametrize("times", [1.0, 2.0])
def test_the_trivial_portfolio_itself_passes_only_line_three(times):
    # once or twice the trivial portfolio is the same book at 10%: not more, nothing left to tell from luck (no t,
    # not a ratio of two rounding errors), and the same fall
    x = days(C * UD + 0.001)
    got = tiers.judge(times * x, x)
    assert got["t"] is None
    assert (got["more"], got["beyond_luck"], got["no_deeper"]) == (False, False, True)


@pytest.mark.parametrize(
    "avg, t, fall, want",
    [
        ((0.02, 0.01), 1.645, (-0.10, -0.10), (True, True, True)),  # on both borders
        ((0.02, 0.01), 1.6449999, (-0.10, -0.10), (True, False, True)),
        ((0.01, 0.01), 2.0, (-0.10, -0.10), (False, True, True)),  # equal is not more
        ((0.02, 0.01), 2.0, (-0.1000001, -0.10), (True, True, False)),
        ((0.02, 0.01), None, (-0.05, -0.10), (True, False, True)),
        ((0.02, 0.01), float("nan"), (-0.05, -0.10), (True, False, True)),
    ],
)
def test_the_borders_of_the_three_lines(avg, t, fall, want):
    got = tiers.answers(*avg, t, *fall)
    assert (got["more"], got["beyond_luck"], got["no_deeper"]) == want


def test_the_red_line_and_the_target_are_the_written_ones():
    assert tiers.RED_LINE == 1.645 and tiers.TARGET == 0.10
    assert tiers.END == pd.Timestamp("2025-09-30")


# ----------------------------------------------------------------------------- the days
def test_a_book_flat_for_years_counts_its_flat_days():
    # 64 days in cash (0 above cash), then +-c for 64 days. The flat days count in the volatility: the standard
    # deviation is c sqrt(64 / 127), so the book is brought up to s' = 0.10 / sqrt(252 * 64 / 127) a day, about 1.4 s.
    # Flat, then pairs of 1 - s'^2: the peak is after the first active day, the low at the end.
    book = days(np.r_[np.zeros(64), C * UP_DOWN])
    trivial = days(np.tile(C * UDDU, 2))
    got = tiers.judge(book, trivial)
    up = 0.10 / math.sqrt(252 * 64 / 127)
    assert got["n_days"] == 128
    assert got["fall_book"] == pytest.approx((1 - up**2) ** 32 / (1 + up) - 1)
    assert got["avg_book"] == pytest.approx(0.0, abs=1e-12)
    # half the days are flat; on the others it swings +-up, a standard deviation of up sqrt(64 / 63) a day
    assert got["flat_share"] == 0.5
    assert got["vol_held"] == pytest.approx(up * math.sqrt(252 * 64 / 63))
    assert got["vol_held"] > 0.14


def test_a_day_one_of_them_lacks_is_left_out_of_both():
    # the trivial portfolio has a day more, a fall of half in one day; the book has no number that day. Both are
    # judged on the 64 days they share, so that day is in nobody's fall and in nobody's average.
    book, trivial = days(1.7 * C / 64 + C * UDDU), days(C * UD)
    extra = book.index[10] + pd.Timedelta(hours=12)
    longer = pd.concat([trivial, pd.Series([-0.5], [extra])]).sort_index()
    holed = pd.concat([book, pd.Series([np.nan], [extra])]).sort_index()
    for b in (book, holed):
        got = tiers.judge(b, longer)
        assert got["n_days"] == 64 and got["days_left_out"] == 1
        assert got["fall_trivial"] == pytest.approx(
            (1 - S**2) ** 32 / (1 + S) ** 2 - 1
        )
        assert got["t"] == pytest.approx(1.7)


def test_no_day_after_the_end_of_the_exploratory_data():
    # 64 days ending on 2025-09-30, then a day of October that would ruin the book: it is not read
    index = pd.bdate_range(end="2025-09-30", periods=64)
    book = pd.Series(1.7 * C / 64 + C * UDDU, index)
    trivial = pd.Series(C * UD, index)
    later = pd.Series([-0.5], [pd.Timestamp("2025-10-01")])
    got = tiers.judge(pd.concat([book, later]), pd.concat([trivial, later]))
    assert got["n_days"] == 64 and got["last"] == "2025-09-30"
    assert got["t"] == pytest.approx(1.7)


def test_too_few_days_and_a_book_that_never_moved_are_refused():
    with pytest.raises(ValueError, match="common days"):
        tiers.judge(days(C * UD[:40]), days(C * UD[:40]))
    with pytest.raises(ValueError, match="never moved"):
        tiers.judge(days(np.zeros(64)), days(C * UD))


# ----------------------------------------------------------------------------- the months
def test_the_correlation_of_months():
    # one day moves in each of three months, so a month returns what that day did: a = (1%, -2%, 3%). Twice it
    # correlates 1, its negative -1. A day only one of the two has is left out of both.
    index = pd.to_datetime(["2020-01-02", "2020-02-03", "2020-03-02"])
    a = pd.Series([0.01, -0.02, 0.03], index)
    assert tiers.month_corr(a, 2 * a) == pytest.approx(1.0)
    extra = pd.concat([-a, pd.Series([0.5], [pd.Timestamp("2020-01-03")])])
    assert tiers.month_corr(a, extra.sort_index()) == pytest.approx(-1.0)
    # two months, or a book that never moves, give no number
    assert tiers.month_corr(a.iloc[:2], a.iloc[:2]) is None
    assert tiers.month_corr(a, 0 * a) is None


# ----------------------------------------------------------------------------- the trivial portfolio
@pytest.mark.parametrize(
    "universe, line, holds",
    [
        # line 1: one thing, with or without cash beside it, whatever its kind
        (["SPY"], 1, ["SPY"]),
        (["TLT", "SGOV", "BIL"], 1, ["TLT"]),
        (["6E"], 1, ["6E"]),
        (["ZZZZ"], 1, ["ZZZZ"]),  # one thing needs no table
        # line 2: two or more, all US share funds
        (["XLK", "XLE"], 2, ["SPY"]),
        (["SPY", "IWM", "SGOV"], 2, ["SPY"]),
        # line 3: share funds and Treasuries both, whatever else is there
        (["SPY", "IEF"], 3, ["SPY", "IEF"]),
        (["EFA", "SHY"], 3, ["SPY", "IEF"]),
        (["SPY", "TLT", "GLD", "LQD", "BIL"], 3, ["SPY", "IEF"]),
        # line 4: the same things in equal shares
        (["XLK", "EWJ"], 4, ["XLK", "EWJ"]),  # one fund abroad ends line 2
        (["SHY", "IEF", "TLT"], 4, ["SHY", "IEF", "TLT"]),
        (["TLT", "GLD"], 4, ["TLT", "GLD"]),  # Treasuries, no share fund
        (
            ["SPY", "HYG", "LQD"],
            4,
            ["SPY", "HYG", "LQD"],
        ),  # corporate bonds are no Treasuries
        (["USO", "GLD", "BIL"], 4, ["USO", "GLD"]),
        (["6E", "6J"], 4, ["6E", "6J"]),
        (["EFA", "EMB"], 4, ["EFA", "EMB"]),
    ],
)
def test_the_trivial_portfolio(universe, line, holds):
    got = tiers.trivial_of(universe)
    assert got.line == line and list(got.holds) == holds and got.why
    want = [0.6, 0.4] if line == 3 else [1 / len(holds)] * len(holds)
    assert got.weights == pytest.approx(want)


def test_a_name_twice_is_one_thing():
    assert tiers.trivial_of(["SPY", "SPY", "BIL"]).line == 1


def test_what_the_table_does_not_know_is_not_guessed():
    with pytest.raises(ValueError, match="ZZZZ"):
        tiers.trivial_of(["SPY", "ZZZZ"])
    for universe in ([], ["SGOV", "BIL"]):
        with pytest.raises(ValueError, match="trades nothing"):
            tiers.trivial_of(universe)
