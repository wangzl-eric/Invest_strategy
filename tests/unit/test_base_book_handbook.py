"""The page 底仓说明书 (G307): each definition against hand arithmetic on made-up numbers, then the committed files.

Every number in the first part is made up and small enough to redo by hand; none is a market price.
"""

import importlib.util
import json
import math
import os
from pathlib import Path

import pandas as pd
import pytest
import yaml

from alpha_research.portfolio import bad_times

ROOT = Path(__file__).resolve().parents[2]
HANDBOOK = ROOT / "alpha_research/research/strategies/base_book_v1/handbook"
spec = importlib.util.spec_from_file_location(
    "build_handbook", HANDBOOK / "build_handbook.py"
)
hb = importlib.util.module_from_spec(spec)
spec.loader.exec_module(hb)


def page_module():
    spec = importlib.util.spec_from_file_location(
        "handbook_page", HANDBOOK / "handbook_page.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def days(n, start="2001-01-01"):
    return pd.bdate_range(start, periods=n)


def series(values, start="2001-01-01"):
    return pd.Series(values, index=days(len(values), start), dtype=float)


def test_scale_to_ten_percent():
    # +1%, -1%, +1%, -1%: mean 0, sample variance 4e-4 / 3, daily sd 0.011547, a year 0.011547 * sqrt(252) = 0.183303
    k = hb.scale_to_vol(series([0.01, -0.01, 0.01, -0.01]))
    assert k == pytest.approx(0.10 / (math.sqrt(4e-4 / 3) * math.sqrt(252)))
    assert k == pytest.approx(0.545545, abs=1e-6)


def test_deepest_fall_peak_low_and_day_regained():
    # 1.10, 0.88, 0.792, 1.188: peak day 1, low day 3 at 0.792 / 1.10 - 1 = -28%, regained day 4
    r = series([0.10, -0.20, -0.10, 0.50])
    d = hb.deepest_fall(r)
    assert d["depth"] == pytest.approx(-0.28)
    assert (d["peak"], d["low"], d["regained"]) == (r.index[0], r.index[2], r.index[3])


def test_three_falls_in_order_of_depth():
    # falls of -5%, -10% and -2% from highs that are regained in between
    r = series([-0.05, 0.10, -0.10, 0.20, -0.02, 0.05])
    got = hb.falls(r, 2)
    assert [round(f["depth"], 6) for f in got] == [-0.10, -0.05]


class Fake:
    """A two-holding book filled at the open. Day 3 buys the second holding at its open."""

    def __init__(self):
        i = days(3)
        self.weights = pd.DataFrame({"AAA": [0.5, 0.5, 0.5], "BBB": [0, 0, 0.5]}, i)
        self.prices = pd.DataFrame({"AAA": [100, 110, 110], "BBB": [50, 50, 55]}, i)
        self.opens = pd.DataFrame({"AAA": [100, 100, 110], "BBB": [50, 50, 50]}, i)
        self.cash_rate = pd.Series(0.01, i)
        # day 2: AAA +10% open to close on 0.5 = 0.05, idle half earns 0.5 * 0.01 = 0.005, no trade: 0.055
        # day 3: AAA 0, BBB bought at 50, closes at 55: 0.5 * 0.10 = 0.05, idle 0, trading cost 0.001: 0.049
        self.net = pd.Series([0.005, 0.055, 0.049], i)
        self.replay = pd.Series([0.005, 0.054, 0.048], i)  # whole shares: 10 bp less
        self.run = "made-up"


def test_parts_add_up_with_cost_and_whole_share_difference():
    b = Fake()
    d = hb.parts_frame(b, {"a": ["AAA"], "b": ["BBB"]})
    day3 = d.iloc[2]
    # part = holding return - weight * rate: AAA 0 - 0.005, BBB 0.05 - 0.005
    assert day3["part_a"] == pytest.approx(-0.005)
    assert day3["part_b"] == pytest.approx(0.045)
    # cost = parts - (paper - rate) = 0.040 - 0.039; whole = 0.048 - 0.049
    assert day3["cost"] == pytest.approx(0.001)
    assert day3["whole"] == pytest.approx(-0.001)
    total = d["part_a"] + d["part_b"] - d["cost"] + d["whole"]
    assert (total - (b.replay - 0.01)).abs().max() < 1e-12


def test_year_table_marks_a_part_year():
    i = pd.DatetimeIndex(["2001-12-28", "2001-12-31", "2002-01-02"])
    t = hb.year_table(pd.DataFrame({"a": [0.01, 0.02, 0.03]}, i), ("2001-12-28",))
    assert t.loc[2001, "a"] == pytest.approx(0.03)
    assert t.loc[2002, "a"] == pytest.approx(0.03)
    assert bool(t.loc[2001, "part_year"])


def test_the_mean_without_the_best_full_year():
    # 2001 is cut and does not count, though it is the best; 2003 (+5%) beats 2002 (+1%)
    i = pd.DatetimeIndex(
        ["2001-12-31", "2002-01-02", "2002-01-03", "2003-01-02", "2003-01-03"]
    )
    r = pd.Series([0.09, 0.03, -0.02, 0.04, 0.01], i)
    got = hb.without_best_year(r, ("2001-12-31",))
    assert (got["year"], got["value"]) == (2003, pytest.approx(0.05))
    assert got["mean"] == pytest.approx(252 * (0.09 + 0.03 - 0.02) / 3)


def test_the_mean_without_the_year_of_the_largest_lead():
    # 2001 is cut and does not count, though the lead is largest there; 2002 leads by 6 points, 2003 trails by one
    i = pd.DatetimeIndex(["2001-12-31", "2002-01-02", "2002-01-03", "2003-01-02"])
    ours, theirs = pd.Series([0.09, 0.03, 0.02, 0.01], i), pd.Series([0.0, 0.01, -0.02, 0.02], i)  # fmt: skip
    got = hb.without_best_lead(ours, theirs, ("2001-12-31",))
    assert (got["year"], got["lead"]) == (2002, pytest.approx(0.06))
    assert got["ours"] == pytest.approx(252 * (0.09 + 0.01) / 2)
    assert got["theirs"] == pytest.approx(252 * (0.0 + 0.02) / 2)


def test_the_best_years_of_a_gain_and_the_rest():
    # gains of 5, -2, 1 and 4 points: the two best are 2001 and 2004, the rest is -1 over two sessions
    i = pd.DatetimeIndex(["2001-01-02", "2002-01-02", "2003-01-02", "2004-01-02"])
    ours, theirs = pd.Series([0.06, 0.0, 0.02, 0.03], i), pd.Series([0.01, 0.02, 0.01, -0.01], i)  # fmt: skip
    got = hb.best_years_of_gain(ours, theirs)
    assert got["years"] == [2001, 2004]
    assert got["best"] == pytest.approx(0.09)
    assert got["rest"] == pytest.approx(-0.01)
    assert got["rest_a_year"] == pytest.approx(252 * -0.01 / 2)


def test_new_holdings_come_in_on_a_month_s_first_session_unless_skipped():
    i = pd.DatetimeIndex(["2001-01-31", "2001-02-01", "2001-02-02", "2001-03-01"])
    assert list(hb.holding_changes(i, [])) == [False, True, False, True]
    # February's month-end was skipped, so March starts with the holdings of February
    assert list(hb.holding_changes(i, ["2001-02"])) == [False, True, False, False]


def test_a_fall_cut_after_its_first_sessions_and_at_the_first_rebalance():
    # a high on Monday 2001-01-29, then four sessions; new holdings come in on Thursday 1 February, the third of them
    i = days(5, "2001-01-29")
    a = pd.Series([0.5, -0.01, -0.02, -0.03, 0.04], i)
    b = pd.Series([0.5, 0.01, 0.0, -0.05, -0.02], i)
    changes = hb.holding_changes(i, [])
    got = hb.early_and_late({"a": a, "b": b}, i[1:], changes, count=3)
    assert got["first_change"] == 3
    want = {
        "a": {"early": -0.06, "before": -0.03, "after": -0.03, "later": 0.04},
        "b": {"early": -0.04, "before": 0.01, "after": -0.05, "later": -0.02},
    }
    for book, pieces in want.items():
        assert got[book] == pytest.approx(pieces)
    # with two sessions there is no rebalance in the first piece: all of it is before
    short = hb.early_and_late({"a": a, "b": b}, i[1:], changes, count=2)
    assert short["first_change"] is None
    assert short["a"] == pytest.approx({"early": -0.03, "before": -0.03, "after": 0.0, "later": 0.01})  # fmt: skip
    # the two cuts added up; a lost less than b at the start in the second one only
    other = {"first_change": 1, "a": {"early": 0.01, "before": 0.0, "after": 0.01, "later": 0.02}, "b": {"early": 0.0, "before": 0.0, "after": 0.0, "later": 0.0}}  # fmt: skip
    total = hb.cut_totals([got, other], "a", "b")
    assert total["better_early"] == 1
    assert total["a"] == pytest.approx({"early": -0.05, "before": -0.03, "after": -0.02, "later": 0.06})  # fmt: skip


def test_how_much_the_split_of_the_falls_hangs_on_where_they_are_cut():
    # two falls, of three and of two sessions
    i = days(6)
    a = pd.Series([0.5, -0.01, -0.04, 0.03, -0.02, 0.01], i)
    b = pd.Series([0.5, -0.02, -0.01, -0.05, -0.01, -0.01], i)
    got = hb.other_cuts({"a": a, "b": b}, [i[1:4], i[4:6]], "a", "b", count=2, other=3)
    # cut after one session both have lost 3; after two a has lost 6 and b 5
    assert got["widest"] == pytest.approx(0.01)
    # cut after three: a -2 and -1, b -8 and -2
    assert got["at"] == pytest.approx({"sessions": 3, "a": -0.03, "b": -0.10})
    # only the first fall is longer than two sessions; after them a gained 3 and b lost 5
    assert (got["longer"], got["better_later"]) == (1, 1)


def test_split_of_a_fall_adds_up_to_the_fall():
    # values 1.10, 0.99, 0.891: the fall from the peak is -19%.
    # day 2: a -0.06, b -0.04 on 1.10 / 1.10; day 3: a -0.10 on 0.99 / 1.10 = -0.09
    parts = pd.DataFrame(
        {"a": [0.1, -0.06, -0.10], "b": [0.0, -0.04, 0.0]}, index=days(3)
    )
    r = parts.sum(axis=1)
    got = hb.split_fall(parts, r, r.index[0], r.index[2])
    assert got["a"] == pytest.approx(-0.15)
    assert got["b"] == pytest.approx(-0.04)
    assert got.sum() == pytest.approx(0.891 / 1.10 - 1)


def test_four_kinds_of_month():
    i = pd.DatetimeIndex(["2001-01-31", "2001-02-28", "2001-03-30", "2001-04-30"])
    book = pd.Series([0.01, 0.02, -0.03, -0.01], i)
    spy = pd.Series([0.05, -0.05, -0.05, 0.05], i)
    ief = pd.Series([0.01, 0.01, -0.01, -0.01], i)
    got = hb.month_kinds(book, spy, ief, "2001-01", "2001-04")
    assert got["both_up"]["months"] == 1 and got["both_up"]["mean"] == pytest.approx(
        0.01
    )
    assert got["stock_down_bond_up"]["total"] == pytest.approx(0.02)
    assert got["both_down"] == pytest.approx(
        {"months": 1, "mean": -0.03, "lost": 1, "total": -0.03}
    )
    assert got["stock_up_bond_down"]["lost"] == 1
    assert sum(v["months"] for v in got.values()) == 4


def test_a_month_that_ends_where_it_began_is_no_fall():
    """The same three months of stocks differ in the last digit only, so they have to stand in the same cell."""
    i = pd.DatetimeIndex(["2001-01-31", "2001-02-28", "2001-03-30", "2001-04-30", "2001-05-31"])  # fmt: skip
    spy = pd.Series([0.0, 4e-16, -4e-16, -0.0001, 0.0], i)
    ief = pd.Series([-0.01, -0.01, -0.01, -0.01, 0.0], i)
    book = pd.Series([-0.02, 0.01, -0.03, -0.04, 0.02], i)
    span = ("2001-01", "2001-05")
    cells = hb.month_cells(spy, ief, *span)
    assert list(cells["stock_up_bond_down"]) == [True, True, True, False, False]
    assert list(cells["both_down"]) == [False, False, False, True, False]
    assert list(cells["both_up"]) == [False, False, False, False, True]
    fell_too = pd.Series(1, i)
    assert hb.all_three_down(book, spy, ief, fell_too, *span)["months"] == 1
    edge = hb.joint_edge({"a": book}, spy, ief, *span)
    assert [(m["month"], m["flat"], m["a"]) for m in edge["list"]] == [
        ("2001-01", ["SPY"], pytest.approx(-0.02)),
        ("2001-02", ["SPY"], pytest.approx(0.01)),
        ("2001-03", ["SPY"], pytest.approx(-0.03)),
        ("2001-05", ["SPY", "IEF"], pytest.approx(0.02)),
    ]
    # all five months: -2 + 1 - 3 - 4 + 2 = -6 points, three of them lost
    assert edge["with_them"] == pytest.approx({"months": 5, "lost": 3, "a": -0.06})


def test_storm_rule_starts_on_day_twenty_one():
    r = series([0.02, -0.02] * 11)  # 22 days
    v = hb.storm_vol(r)
    assert v.iloc[:20].isna().all()
    assert not math.isnan(v.iloc[20])
    # 21 values, 11 of +2% and 10 of -2%: sample variance (21*4e-4 - 21*(0.02/21)**2) / 20
    want = math.sqrt((21 * 4e-4 - 21 * (0.02 / 21) ** 2) / 20 * 252)
    assert v.iloc[20] == pytest.approx(want)


def test_inside_and_outside_are_totals():
    x = series([0.10, 0.10, -0.50, 0.20, 0.30])
    # the first and third day inside, the second and fourth outside, the fifth in neither
    got = hb.two_sides({"a": x}, x.index[[0, 2]], x.index[[1, 3]])
    # inside 1.10 * 0.50 - 1, outside 1.10 * 1.20 - 1
    assert got["books"]["a"] == pytest.approx({"inside": -0.45, "outside": 0.32})
    assert got["share"] == 0.5


def test_a_run_that_touches_an_end_of_the_data_is_left_out():
    i = days(8)
    marked = pd.Series([True, False, True, True, False, False, True, True], i)
    want = [False, False, True, True, False, False, False, False]
    assert list(hb.whole_runs(marked)) == want
    inner = pd.Series([False, True, False], i[:3])
    assert list(hb.whole_runs(inner)) == [False, True, False]
    assert not hb.whole_runs(pd.Series([True, True], i[:2])).any()


def test_how_much_of_the_inside_lies_in_the_stretches():
    x = series([0.1, -0.2, 0.3, 0.4, 0.5])
    i = x.index
    # inside: days 1, 2, 4 and 5; the stretch: days 2 and 3. One of the four days is in both
    got = hb.part_of(x, i[[0, 1, 3, 4]], [i[1:3]])
    assert got == {"share": 0.25, "here": -0.2, "rest": 1.0}


def test_a_fall_the_data_end_in_the_middle_of_is_kept_apart():
    # the rule itself (from the day after the high to the low) is tested with alpha_research/portfolio/bad_times.py.
    # high 110 on day 2, low 88 on day 5, new high 111 on day 7; 99 on day 8 is a second fall, over with 112 on day 9
    level = series([100, 110, 104, 99, 88, 95, 111, 99, 112])
    whole, cut = hb.finished_falls(level)
    assert [list(s) for s in whole] == [list(level.index[2:5]), list(level.index[7:8])]
    assert cut is None
    # 100 is more than 10% under 112 and no new high follows: the third fall is not over, so it is in no sum
    longer = series([100, 110, 104, 99, 88, 95, 111, 99, 112, 100])
    whole, cut = hb.finished_falls(longer)
    assert [list(s) for s in whole] == [list(level.index[2:5]), list(level.index[7:8])]
    assert list(cut) == [longer.index[9]]


def test_a_fall_is_over_when_a_close_is_again_the_highest_of_the_window():
    # window of three closes; the low is 9. 11 is under the 12 of two days before; 12.5 is the highest of three
    level = series([10, 12, 9, 11, 12.5])
    low = level.index[2]
    assert hb.still_open(level, low, window=3) is False
    assert hb.still_open(level.iloc[:4], low, window=3) is True
    assert hb.still_open(level.iloc[:3], low, window=3) is True
    # it need not pass the first high: with 20 out of the window, 11 is the highest of the last three
    assert hb.still_open(series([20, 10, 9, 11]), days(4)[2], window=3) is False


def test_a_basket_put_back_once_a_month():
    # 60/40 of a fund that gains 10% a day and one that stands still. Within the month it drifts:
    # 1.06, then 0.6 * 1.21 + 0.4 = 1.126; the new month starts at 60/40 again
    i = pd.DatetimeIndex(["2001-01-30", "2001-01-31", "2001-02-01"])
    r = pd.DataFrame({"a": [0.1, 0.1, 0.1], "b": [0.0, 0.0, 0.0]}, i)
    got = hb.monthly_mix(r, [0.6, 0.4])
    assert list(got) == pytest.approx([0.06, 1.126 / 1.06 - 1, 0.06])
    assert list(got.index) == list(i)
    # held at 60/40 every day it gains six per cent on each
    assert list(hb.daily_mix(r, [0.6, 0.4])) == pytest.approx([0.06] * 3)
    # January ends at 0.726 and 0.4 of 1.126, so 0.044760 is sold of the one and bought of the other; the last month is
    # still open. Three days of 252 a year: 0.089520 * 84
    assert hb.moved_a_year(r, [0.6, 0.4]) == pytest.approx(7.51972, rel=1e-5)


def test_the_run_and_the_lake_must_give_one_price():
    lake = series([0.01, -0.02, 0.03])
    own = lake.iloc[:2] + 1e-8
    assert hb.same_prices(own, lake, "SPY") is lake
    with pytest.raises(ValueError, match="SPY"):
        hb.same_prices(own + 1e-5, lake, "SPY")
    with pytest.raises(ValueError, match="nan"):  # a day the lake does not have
        hb.same_prices(lake, own, "SPY")


def test_sharpe_and_deepest_fall_of_a_series():
    # +2%, -1%: mean 0.5%, standard deviation 2.1213%, so 0.2357 a day and 3.7417 a year; the fall is the 1%
    got = hb.sharpe_and_depth(series([0.02, -0.01]))
    assert got["sharpe"] == pytest.approx(0.005 / 0.0212132 * 252**0.5, rel=1e-5)
    assert got["depth"] == pytest.approx(-0.01)


def test_recession_months_in_a_row_are_one_stretch():
    # one or two sessions of five months: February and March are one recession, May another
    i = pd.DatetimeIndex(
        "2001-01-31 2001-02-01 2001-02-28 2001-03-01 2001-04-02 2001-05-01".split()
    )
    got = hb.recession_stretches(pd.Series([0, 1, 1, 1, 0, 1], i))
    assert [list(s) for s in got] == [list(i[1:4]), [i[5]]]


def test_falls_that_are_not_the_market_s_stop_the_build():
    # high 110 on day 2 and low 88 on day 5, over with 111 on day 7; the book has every day of it
    level = series([100, 110, 104, 99, 88, 95, 111])
    i, none = level.index, pd.Series([0.0], pd.DatetimeIndex(["2001-01-01"]))
    fall = {"start": str(i[1].date()), "end": str(i[4].date()), "sessions": 3}
    hb.check_the_stretches({"crashes": [fall], "recession": []}, i, level, none)
    for wrong in ({**fall, "end": str(i[3].date())}, {**fall, "sessions": 4}):
        with pytest.raises(ValueError, match="falls"):
            hb.check_the_stretches(
                {"crashes": [wrong], "recession": []}, i, level, none
            )
    # a book that stops on day 4 has a part of it only: then it must not be on the page
    hb.check_the_stretches({"crashes": [], "recession": []}, i[:4], level, none)
    with pytest.raises(ValueError, match="falls"):
        hb.check_the_stretches({"crashes": [fall], "recession": []}, i[:4], level, none)
    # all seven days in a month of recession: the page has to show it
    flagged = pd.Series([1.0], pd.DatetimeIndex(["2001-01-01"]))
    with pytest.raises(ValueError, match="recessions"):
        hb.check_the_stretches({"crashes": [fall], "recession": []}, i, level, flagged)


def test_the_stages_of_a_storm_and_their_sums():
    # made-up closes above 25 on days 3 and 6, two sessions either side: 1-2 before, 4-5 between, 7-8 after, 9 outside
    closes = series([10, 10, 30, 10, 10, 30, 10, 10, 10])
    stages = hb.storm_stages(closes, closes.index, line=25, pad=2)
    assert list(stages) == ["before"] * 2 + ["high"] + ["between"] * 2 + ["high"] + ["after"] * 2 + [""]  # fmt: skip

    # the other rule has already marked days 6 and 7: they are left out. Returns of 1 to 9 per cent on days 1 to 9, so
    # 1 + 2 before, 3 on the high day that is left, 8 after, 4 + 5 between
    book = series([0.01, 0.02, 0.03, 0.04, 0.05, 0.06, 0.07, 0.08, 0.09])
    seen = series([0, 0, 0, 0, 0, 1, 1, 0, 0]).astype(bool)
    got = hb.stage_sums({"a": book}, stages, seen)
    assert {k: v["a"] for k, v in got.items()} == pytest.approx(
        {"before": 0.03, "high": 0.03, "after": 0.08, "between": 0.09}
    )


def test_sessions_after_a_skipped_month_end_and_their_share_of_a_move():
    i = pd.DatetimeIndex(["2001-01-30", "2001-01-31", "2001-02-01", "2001-03-01"])
    assert list(hb.stale_sessions(i, ["2001-01"])) == [False, False, True, False]
    assert hb.skipped_between(i[0], i[3], i, ["2001-01"]) == 1
    assert hb.skipped_between(i[1], i[3], i, ["2001-01"]) == 0
    # values 1.0, 1.1, 1.21, 1.21 from day 1: the move is +0.21, of which 0.11 on the marked day
    h = pd.Series([0.0, 0.10, 0.10, 0.0], i)
    points, share = hb.share_of_days(hb.stale_sessions(i, ["2001-01"]), h, i[0], i[3])
    assert points == pytest.approx(0.11)
    assert share == pytest.approx(0.11 / 0.21)


def test_months_in_which_all_three_fell():
    i = pd.DatetimeIndex(["2001-01-31", "2001-02-28", "2001-03-30", "2001-04-30"])
    book = pd.Series([0.01, -0.02, -0.03, 0.04], i)
    down = pd.Series([-0.01, -0.01, -0.01, 0.01], i)
    usd = pd.Series([-1, 1, 0, 1], i)  # unknown in January, up in March
    got = hb.all_three_down(book, down, down, usd, "2001-01", "2001-04")
    assert (got["months"], got["lost"], got["from"]) == (1, 1, "2001-02")
    assert got["mean"] == pytest.approx(-0.02)


def test_newey_west_error_with_one_lag_by_hand():
    # 1,2,3,4,10: mean 4, deviations -3,-2,-1,0,6. g0 = 50/5 = 10, g1 = (6 + 2 + 0 + 0)/5 = 1.6,
    # weight 1 - 1/2 = 0.5: S = 10 + 2 * 0.5 * 1.6 = 11.6, error = sqrt(11.6 / 5)
    assert hb.nw_se(series([1, 2, 3, 4, 10]), 1) == pytest.approx(math.sqrt(11.6 / 5))


def test_red_line_and_ninety_percent_range():
    x = series([1, 2, 3, 4, 10])
    got = hb.red_line(x, 1)
    se = math.sqrt(11.6 / 5) * 252
    assert got["mean"] == pytest.approx(4 * 252)
    assert got["line"] == pytest.approx(1.645 * se)
    assert got["low"] == pytest.approx(4 * 252 - 1.645 * se)
    assert got["high"] == pytest.approx(4 * 252 + 1.645 * se)
    assert got["t"] == pytest.approx(4 * 252 / se)


def test_leverage_need():
    # at 4 times: 0.8, 1.6, 2.4, 1.6 -> mean 1.6, median 1.6, max 2.4, 3 of 4 above 1.5, borrowed (0+.6+1.4+.6)/4
    got = hb.leverage_need(series([0.2, 0.4, 0.6, 0.4]), 4.0, 1.5)
    assert got["mean"] == pytest.approx(1.6)
    assert got["median"] == pytest.approx(1.6)
    assert got["max"] == pytest.approx(2.4)
    assert got["share_above"] == pytest.approx(0.75)
    assert got["borrowed_mean"] == pytest.approx(0.65)


def test_a_fall_cut_in_pieces_each_from_its_own_start():
    # ours: -10% (a -6, b -4), then +10% (a), then -20% (b). Cut after the +10%.
    # piece 1: 0.90 * 1.10 - 1 = -1%, of which a = -0.06 + 0.90 * 0.10 = +0.03 and b = -0.04
    # piece 2: -20%, all of it b. The other book: 1.5 * 0.5 - 1 = -25%, then +10%
    i = days(4)
    parts = pd.DataFrame({"a": [0, -0.06, 0.10, 0], "b": [0, -0.04, 0, -0.20]}, i)
    books = {"M-010": parts.sum(axis=1), "M-001": pd.Series([0, 0.5, -0.5, 0.1], i)}
    held = pd.Series([0.9, 0.2, 0.4, 0.7], i)
    one, two = hb.legs_of(parts, books, held, [i[0], i[2], i[3]])
    assert (one["from"], one["to"], one["sessions"]) == ("2001-01-01", "2001-01-03", 2)
    assert one["M-010"] == pytest.approx(-0.01)
    assert one["M-001"] == pytest.approx(-0.25)
    assert one["by_part"] == pytest.approx({"a": 0.03, "b": -0.04})
    assert one["held"] == pytest.approx(0.3)  # the day of the peak is not in the piece
    assert (two["sessions"], two["held"]) == (1, 0.7)
    assert two["M-010"] == pytest.approx(-0.20)
    assert two["by_part"] == pytest.approx({"a": 0.0, "b": -0.20})


def test_months_in_which_the_book_adds():
    # average held: 10%, 25% (20 and 30), 30%, 45%. Rises of 15, 5 and 15 points: February and April add
    i = pd.DatetimeIndex(
        ["2001-01-31", "2001-02-27", "2001-02-28", "2001-03-30", "2001-04-30"]
    )
    held = pd.Series([0.10, 0.20, 0.30, 0.30, 0.45], i)
    book = pd.Series([0.01, -0.02, 0.0, 0.03, 0.04], i)
    got = hb.adding_months(book, held, "2001-02", "2001-04", step=0.10)
    assert [m["month"] for m in got] == ["2001-02", "2001-04"]
    assert got[0]["before"] == pytest.approx(0.10)
    assert got[0]["held"] == pytest.approx(0.25)
    assert [m["value"] for m in got] == pytest.approx([-0.02, 0.04])
    # the whole history: 2 months that add, 1 lost, mean +1%; the 2 others +1% and +3%
    assert hb.adding_record(book, held, "2001-01", "2001-04") == pytest.approx(
        {
            "months": 2,
            "lost": 1,
            "mean": 0.01,
            "other_months": 2,
            "other_lost": 0,
            "other_mean": 0.02,
        }
    )


def test_months_split_by_part_add_up_to_the_months():
    # January: +10% (a), then a -5%, b +5% on 1.10: a = 0.10 - 0.055, b = 0.055, the month +10%
    # February starts again from 1: a -10%, b -10%
    i = pd.DatetimeIndex(["2001-01-30", "2001-01-31", "2001-02-28"])
    parts = pd.DataFrame({"a": [0.10, -0.05, -0.10], "b": [0.0, 0.05, -0.10]}, i)
    book = parts.sum(axis=1)
    january, february = pd.Period("2001-01", "M"), pd.Period("2001-02", "M")
    got = hb.split_months(parts, book, [january])
    assert got["a"] == pytest.approx(0.045)
    assert got["b"] == pytest.approx(0.055)
    both = hb.split_months(parts, book, [january, february])
    assert both["a"] == pytest.approx(-0.055)
    assert both["b"] == pytest.approx(-0.045)
    assert both.sum() == pytest.approx(hb.monthly(book).sum())


def test_months_both_fell_and_what_the_book_held_when_they_began():
    # two sessions a month. February and March fall together (shares, Treasuries), May again; April is shares alone.
    # The holding is read on a month's first session; the 9 on the second one must not be used.
    i = pd.DatetimeIndex([f"2001-{m:02d}-{d}" for m in range(1, 7) for d in (10, 20)])
    spy = pd.Series([0.01, 0.01, 0, -0.02, 0, -0.01, -0.01, 0, 0, -0.03, 0, 0.01], i)
    ief = pd.Series([0.01, 0.01, -0.01, 0, 0, -0.02, 0.02, 0, -0.01, 0, 0, 0.01], i)
    held = pd.DataFrame({"held": [0.5, 9, 0.4, 9, 0.1, 9, 0.2, 9, 0.3, 9, 0.05, 9]}, i)
    ours = pd.Series([0.02, 0, 0, -0.03, -0.01, 0, 0.01, 0, 0.005, 0, 0, 0], i)
    got = hb.joint_falls(
        {"M-010": ours, "M-001": 2 * ours}, held, spy, ief, "2001-01", "2001-05"
    )
    assert [(m["month"], m["kind"]) for m in got["list"]] == [
        ("2001-02", "first"),
        ("2001-03", "behind"),
        ("2001-05", "first"),
    ]
    numbers = [[m[c] for c in ("held", "held_next", "M-010", "M-001")] for m in got["list"]]  # fmt: skip
    assert numbers[0] == pytest.approx([0.4, 0.1, -0.03, -0.06])
    assert numbers[1] == pytest.approx([0.1, 0.2, -0.01, -0.02])
    assert numbers[2] == pytest.approx([0.3, 0.05, 0.005, 0.01])
    kinds = got["kinds"]
    # first: February and May, held (0.4 + 0.3) / 2, a month later (0.1 + 0.05) / 2, together -3% + 0.5%
    assert kinds["first"] == pytest.approx(
        {
            "months": 2,
            "lost": 1,
            "held": 0.35,
            "held_next": 0.075,
            "M-010": -0.025,
            "M-001": -0.05,
        }
    )
    assert (kinds["behind"]["months"], kinds["behind"]["lost"]) == (1, 1)
    # other: January and April, held (0.5 + 0.2) / 2, a month later (0.4 + 0.3) / 2, together +2% + 1%
    assert kinds["other"] == pytest.approx(
        {
            "months": 2,
            "lost": 0,
            "held": 0.35,
            "held_next": 0.35,
            "M-010": 0.03,
            "M-001": 0.06,
        }
    )


def test_days_on_which_both_fell():
    # days 1 and 5; on day 4 shares did not move, so it does not count. Ours: -0.5% and +0.3%
    i = days(5)
    spy = pd.Series([-0.01, -0.01, 0.01, 0, -0.02], i)
    ief = pd.Series([-0.01, 0.01, -0.01, -0.01, -0.01], i)
    ours = pd.Series([-0.005, 0.1, 0.1, 0.1, 0.003], i)
    mix = pd.Series([-0.01, 0.2, 0.2, 0.2, -0.02], i)
    got = hb.joint_days({"M-010": ours, "M-001": mix}, spy, ief)
    assert got == pytest.approx({"days": 2, "lost": 1, "M-010": -0.002, "M-001": -0.03})


def test_joint_falls_begun_light_and_the_year_with_the_most():
    found = [
        {"month": "2001-03", "held": 0.10, "M-010": -0.010, "M-001": -0.02},
        {"month": "2002-01", "held": 0.60, "M-010": -0.050, "M-001": -0.03},
        {"month": "2002-02", "held": 0.20, "M-010": -0.020, "M-001": -0.04},
        {"month": "2002-09", "held": 0.05, "M-010": 0.002, "M-001": -0.06},
    ]
    got = hb.joint_groups(found, 0.20)
    # below 0.20: the first and the last, (-1% + 0.2%) / 2; exactly 0.20 is not below
    assert got["light"] == pytest.approx({"months": 2, "mean": -0.004})
    assert got["rest"] == pytest.approx({"months": 2, "mean": -0.035})
    # 2002 has three; after its first the most held is 0.20; -5% - 2% + 0.2%, and -3% - 4% - 6%
    assert got["crowded"] == pytest.approx(
        {"year": 2002, "months": 3, "held_later": 0.20, "M-010": -0.068, "M-001": -0.13}
    )


def test_the_fewest_parts_that_make_half_of_a_loss():
    reach_half = page_module().reach_half
    # one part is 3 of a loss of 5; then 4 and 3 of a loss of 10 (one of three equal ones is taken first)
    picked, share = reach_half({"a": -3.0, "b": -2.0, "c": 1.0, "d": -1.0}, -5.0)
    assert (picked, share) == (["a"], pytest.approx(0.6))
    picked, share = reach_half({"a": -3.0, "b": -4.0, "c": -3.0}, -10.0)
    assert (picked, share) == (["b", "a"], pytest.approx(0.7))


def test_a_number_that_rounds_to_zero_has_no_sign():
    page = page_module()
    said = [page.pt(x) for x in (-0.0004, 0.0004, -0.0006, 0.012)]
    assert said == ["0.0", "0.0", "-0.1", "+1.2"]
    assert (page.sg(-0.0001), page.sg(-0.012)) == ("0.0%", "-1.2%")


def test_before_and_after_split():
    i = pd.DatetimeIndex(["2013-06-27", "2013-06-28", "2013-07-01"])
    got = hb.before_after(pd.Series([0.01, 0.02, 0.04], i), "2013-06-27")
    assert got["before"] == pytest.approx(0.01 * 252)
    assert got["after"] == pytest.approx(0.03 * 252)


# --- the committed files ---------------------------------------------------------------------------------------------


def committed():
    daily = hb.read_daily(HANDBOOK / "daily.csv.gz")
    numbers = json.loads((HANDBOOK / "numbers.json").read_text(encoding="utf-8"))
    return daily, numbers


def close(a, b, where="numbers"):
    if isinstance(a, dict):
        assert a.keys() == b.keys(), where
        for k in a:
            close(a[k], b[k], f"{where}.{k}")
    elif isinstance(a, list):
        assert len(a) == len(b), where
        for n, (x, y) in enumerate(zip(a, b)):
            close(x, y, f"{where}[{n}]")
    elif isinstance(a, float):
        assert a == pytest.approx(b, rel=1e-9, abs=1e-12), where
    else:
        assert a == b, where


def test_numbers_rebuild_from_the_committed_daily_file():
    daily, numbers = committed()
    for key in (
        "storm_vix",
        "yield10",
    ):  # read from the lake, rebuilt by tests of their own
        numbers.pop(key)
    close(json.loads(json.dumps(hb.compute(daily, numbers["made_on"]))), numbers)


def test_the_storm_totals_rebuild_from_the_lake():
    daily, numbers = committed()
    if not (
        hb.shared_root() / "data_lake/clean/fred/macro/global/native/series_id=VIXCLS"
    ).is_dir():
        pytest.skip("the lake is not on this machine")
    close(
        json.loads(json.dumps(hb.vix_storm_block(daily, hb.shared_root()))),
        numbers["storm_vix"],
    )


def test_the_falls_and_recessions_are_those_of_the_market_s_own_calendar():
    daily, numbers = committed()
    root = hb.shared_root()
    if not (root / hb.USREC).is_file():
        pytest.skip("the lake is not on this machine")
    hb.check_the_stretches(
        numbers, daily.index, hb.market_level(root), hb._fred(root, "USREC")
    )


def test_the_months_both_fell_are_those_of_the_shared_rule():
    daily, numbers = committed()
    funds = [(1 + daily[c]).cumprod() for c in ("spy_tr", "ief_tr")]
    # the book starts in September 2005: its first whole month is October; the last whole one is February 2025
    found = bad_times.months_all_down(funds, daily.index, pd.Timestamp("2025-02-28"))
    got = [f"{s[0]:%Y-%m}" for s in found]
    assert got == [m["month"] for m in numbers["joint"]["list"]]


def test_known_answers():
    daily, n = committed()
    b = n["books"]
    assert (n["days"], n["first"], n["last"]) == (4920, "2005-09-02", "2025-03-25")
    ours = b["M-010"]
    assert round(100 * ours["mean"], 2) == 5.20
    assert round(n["sure"]["M-010"]["t"], 2) == 2.33
    assert n["sure"]["M-010"]["lags"] == 9
    assert round(ours["sharpe"], 2) == 0.52
    assert round(100 * ours["depth"], 1) == -25.9
    assert round(100 * ours["cagr"], 1) == 4.8
    assert round(b["M-002"]["k"], 2) == 0.52
    # 60/40 and the S&P 500 a second way: perl over spy_tr, ief_tr and cash of daily.csv.gz; the second reader's own
    # script, from the lake, gave the same (2026-12-27)
    columns = ("mean", "sharpe", "depth", "grew")
    got = {k: [round(b[k][c], 4) for c in columns] for k in ("M-001", "M-002")}
    assert got == {
        "M-001": [0.0613, 0.6129, -0.3014, 3.0011],
        "M-002": [0.0525, 0.5255, -0.3319, 2.5300],
    }
    falls = [[round(100 * c[k], 1) for k in ("M-001", "M-002")] for c in n["crashes"]]
    assert falls == [
        [-30.1, -33.2],
        [-6.3, -8.3],
        [-5.8, -9.8],
        [-4.6, -6.8],
        [-6.0, -5.4],
        [-10.3, -10.7],
        [-17.5, -18.7],
        [-19.6, -13.6],
    ]
    slump = [[round(100 * r[k], 1) for k in ("M-001", "M-002")] for r in n["recession"]]
    assert slump == [[-16.2, -18.3], [1.9, 0.3]]
    # the eight falls of SPY that the book covers to the end, and its total in each
    want = [
        ("2007-10-09", "2009-03-09", 14.6),
        ("2010-04-23", "2010-07-02", -2.5),
        ("2011-04-29", "2011-10-03", 2.0),
        ("2015-07-20", "2016-02-11", -1.5),
        ("2018-01-26", "2018-02-08", -9.8),
        ("2018-09-20", "2018-12-24", -3.1),
        ("2020-02-19", "2020-03-23", -11.6),
        ("2022-01-03", "2022-10-12", -3.4),
    ]
    got = [(c["start"], c["end"], round(100 * c["M-010"], 1)) for c in n["crashes"]]
    assert got == want
    assert n["crash_unfinished"] == "2025-02-19"
    # the plan's first recession total is 3.3; this definition gives 3.2
    assert [round(100 * r["M-010"], 1) for r in n["recession"]] == [3.2, -3.4]
    need = n["need"]
    assert (round(need["mean"], 2), round(need["median"], 2)) == (1.37, 1.46)
    assert (round(need["max"], 2), round(100 * need["share_above"])) == (3.32, 48)
    # the run says 0.494 over its 4,921 days; over the 4,920 days of the page it is 0.4946
    assert n["paper"]["sharpe"] == pytest.approx(0.494, abs=0.001)
    # the committed component file keeps eight digits, so the paper stream agrees to that and no closer
    assert n["paper"]["gap_to_components_td"] < 1e-9
    # 8 skipped month-ends inside the 2006-07 fall, 12 by the day the high is regained
    assert (n["falls"][1]["skipped_to_low"], n["falls"][1]["skipped_to_regained"]) == (
        8,
        12,
    )
    # 36 months from 2006-02; the page counts from 2005-10
    h = (daily["replay"] - daily["rf"]) * ours["k"]
    down = hb.month_kinds(h, daily["spy_tr"], daily["ief_tr"], "2006-02", "2025-02")
    down = down["both_down"]
    assert (down["months"], down["lost"], round(100 * down["mean"], 1)) == (
        36,
        31,
        -2.0,
    )


def test_known_answers_of_the_pieces_and_the_kinds_of_month():
    """Worked out a second way (an awk script over daily.csv.gz, 2026-12-27) before the code below was first run."""
    _, n = committed()

    def shown(legs):
        return [
            (
                leg["sessions"],
                round(100 * leg["M-010"], 2),
                round(100 * leg["M-001"], 2),
                round(100 * leg["held"]),
            )
            for leg in legs
        ]

    first, second, third = n["falls"]
    assert "legs" not in first and "adds" not in first and "adds" not in second
    assert shown(second["legs"]) == [
        (36, -10.16, -2.37, 34),
        (146, 0.74, 6.58, 16),
        (91, -8.52, 0.44, 67),
    ]
    assert shown(third["legs"]) == [
        (95, -3.09, -0.62, 29),
        (251, -2.17, -9.48, 3),
        (260, -8.79, 6.15, 33),
    ]
    # the pieces of a fall, one after the other, are the fall
    for fall in (second, third):
        whole = 1.0
        for leg in fall["legs"]:
            whole *= 1 + leg["M-010"]
            assert sum(leg["by_part"].values()) == pytest.approx(leg["M-010"])
        assert whole - 1 == pytest.approx(fall["depth"])
    best = n["without_best"]
    got = {b: (best[b]["year"], round(100 * best[b]["mean"], 2)) for b in best}
    assert got["M-010"] == (2010, 4.68) and got["M-001"] == (2019, 5.58)
    # the second reader's own script (2026-12-27) got these before the page's code had them
    paper, other = n["paper"], n["other_way"]
    assert round(paper["sharpe"], 2) == 0.49
    assert round(100 * paper["minus_M-020"], 1) == 1.5
    monthly, study = other["monthly"], other["study"]
    got = [round(monthly[c], 4) for c in ("sharpe", "depth", "moved")]
    assert got == [0.6017, -0.3195, 0.2122]
    # the saved lines of the study of 2026-12-12, whose engine adds the night and the day: a little less than compounded
    got = {b: [round(study[b][c], 3) for c in ("sharpe", "depth")] for b in study}
    assert got == {"M-001": [0.609, -0.303], "M-002": [0.522, -0.334]}

    assert [f["worst_month"] and f["worst_month"]["after_peak"] for f in n["falls"]] == [None, True, False]  # fmt: skip
    # one yuan, by the chart module as by awk; the mean once the loan costs 1.5 points above the bill rate
    grew = {b: round(n["books"][b]["grew"], 2) for b in ("M-010", "M-001")}
    assert grew == {"M-010": 2.50, "M-001": 3.00}
    before, after = (round(100 * n["books"]["M-001"][c], 1) for c in ("before", "after"))  # fmt: skip
    assert (before, after) == (5.2, 6.8)
    left = n["books"]["M-010"]["mean"] - n["need"]["loan_cost"]
    assert round(100 * left, 1) == 4.3
    ever = n["adds_ever"]
    assert (ever["months"], ever["lost"]) == (77, 35)
    assert (ever["other_months"], ever["other_lost"]) == (156, 62)
    want = {  # equity, rates, inflation, credit, commodity
        "both_up": [33.05, 21.94, 27.74, 45.23, 20.91],
        "stock_up_bond_down": [37.73, -25.96, -15.83, 2.66, 19.83],
        "stock_down_bond_up": [-21.02, 39.80, 22.12, -4.53, -0.21],
        "both_down": [-27.90, -10.99, -9.46, -22.29, -6.12],
    }
    for cell, row in want.items():
        got = n["month_parts"][cell]
        assert [round(100 * v, 2) for v in list(got.values())[:5]] == row
        assert sum(got.values()) == pytest.approx(n["months"]["M-010"][cell]["total"])
    assert round(100 * n["need"]["with_short"]["share_above"]) == 62
    assert round(n["need"]["with_short"]["borrowed_mean"], 2) == 1.03
    # why the two storm rules disagree: the second reader's own script, from the lake (2026-12-27)
    vix = n["storm_vix"]
    only = {
        stage: [round(100 * v[b], 1) for b in ("M-010", "M-001")]
        for stage, v in vix["only_here"].items()
    }
    assert only == {
        "before": [10.0, -28.9],
        "high": [-4.6, -47.5],
        "after": [15.5, 30.2],
        "between": [19.0, 18.4],
    }
    sides = vix["books"]
    got = {b: [round(100 * v, 1) for v in sides[b].values()] for b in sides}
    assert got == {
        "M-010": [62.4, 54.3],
        "M-001": [-9.6, 238.5],
        "M-020": [3.3, 70.2],
        "M-002": [-25.2, 245.7],
    }
    assert (vix["share"], vix["only_share"], vix["left_out"]) == (0.34, 0.15, 1)
    # the second reader's own script (2026-12-27): 6% of the days inside, -39 points on them, +93 on the others
    heads = vix["first_days"]
    got = (heads["share"], round(100 * heads["here"]), round(100 * heads["rest"]))
    assert got == (0.06, -39, 93)


def test_known_answers_of_the_storms_by_the_market_s_own_volatility():
    """Worked out a second way (perl over daily.csv.gz, 2026-12-27) before the code that leaves out the run of days on
    which the data end was first run; the second reader's own script gave the same.
    """
    _, n = committed()
    got = {
        line: (
            v["cut"],
            round(v["share"], 4),
            *(
                round(100 * v["books"][b][s], 1)
                for b in v["books"]
                for s in ("inside", "outside")
            ),
        )  # fmt: skip
        for line, v in n["storm"].items()
    }
    assert got == {
        "0.15": (14, 0.3922, 40.0, 77.9, 40.0, 115.8, 17.4, 50.1, 24.9, 103.8),
        "0.20": (5, 0.2128, 8.7, 128.2, 24.7, 137.2, -2.6, 80.9, 16.4, 114.3),
        "0.25": (0, 0.1179, -2.9, 157.7, 15.3, 160.3, -3.4, 83.5, 9.1, 131.9),
    }


def test_the_file_does_not_tell_when_the_last_storm_began():
    """The exact numbers of days inside and outside, with the number of days in all, would give one date of the VIX, and
    so would an exact result: only shares to a hundredth and results to a tenth of a point.
    """
    _, n = committed()
    vix = n["storm_vix"]
    shares = {"share", "only_share"}
    assert set(vix) == {*shares, "left_out", "first_days", "only_here", "books"}
    fine = [vix[key] for key in shares] + list(vix["first_days"].values())
    assert all(value == round(value, 2) for value in fine)
    for table in ("books", "only_here"):
        for row in vix[table].values():
            assert not {"sessions", "days"} & set(row)
            assert all(value == round(value, 3) for value in row.values())


def test_known_answers_of_the_months_both_fell():
    """Worked out a second way (perl and awk over daily.csv.gz, 2026-12-27) before the code below was first run."""
    _, n = committed()
    joint, both = n["joint"], n["months"]["M-010"]["both_down"]
    assert len(joint["list"]) == both["months"] == 37
    shares = ("held", "held_next", "with_short", "with_short_next")
    got = {
        name: (
            v["months"],
            v["lost"],
            *(round(100 * v[c], 1) for c in (*shares, "M-010", "M-001")),
        )  # fmt: skip
        for name, v in joint["kinds"].items()
    }
    assert got == {
        "first": (31, 27, 35.3, 17.8, 46.6, 25.6, -73.7, -77.1),
        "behind": (6, 5, 8.2, 5.2, 16.4, 14.5, -3.5, -30.0),
        "other": (196, 65, 34.5, 37.4, 48.5, 52.0, 177.4, 226.5),
    }
    # the kinds add up to the table of the four kinds of month and to the whole
    kinds = joint["kinds"]
    fell = kinds["first"]["M-010"] + kinds["behind"]["M-010"]
    assert fell == pytest.approx(both["total"])
    assert kinds["other"]["M-010"] == pytest.approx(n["other_months"]["total"])
    worst = min(joint["list"], key=lambda m: m["M-010"])
    assert worst["month"] == "2024-10" and worst["kind"] == "first"
    assert [round(100 * worst[c], 1) for c in ("M-010", "M-001", "held", "held_next")] == [-8.3, -2.1, 82.4, 27.6]  # fmt: skip
    light, rest, crowd = joint["light"], joint["rest"], joint["crowded"]
    assert (light["months"], round(100 * light["mean"], 2)) == (13, -0.66)
    assert (rest["months"], round(100 * rest["mean"], 2)) == (24, -2.86)
    assert (crowd["year"], crowd["months"]) == (2022, 7)
    assert [round(100 * crowd[c], 2) for c in ("held_later", "M-010", "M-001")] == [8.23, -3.77, -31.34]  # fmt: skip
    # November 2010: Treasuries fell and stocks ended where they began, so the month is not among the 37
    (edge,), wide = joint["edge"]["list"], joint["edge"]["with_them"]
    assert (edge["month"], edge["flat"]) == ("2010-11", ["SPY"])
    assert [round(100 * edge[c], 2) for c in ("M-010", "M-001")] == [-3.75, -0.31]
    assert (wide["months"], wide["lost"]) == (38, 33)
    assert [round(100 * wide[c], 1) for c in ("M-010", "M-001")] == [-80.9, -107.4]
    # one session in six: both closed lower on 820 of 4,920, and the book lost on 662 of them
    d = joint["days"]
    assert (d["days"], d["lost"]) == (820, 662)
    assert (round(100 * d["M-010"], 1), round(100 * d["M-001"], 1)) == (-330.5, -386.6)


def test_known_answers_of_the_first_month_of_a_fall():
    """Worked out a second way (perl over daily.csv.gz, 2026-12-27) before the code below was first run."""
    _, n = committed()
    cut, crashes = n["crash_cut"], n["crashes"]
    got = {
        book: [
            round(100 * cut[book][p], 1) for p in ("early", "before", "after", "later")
        ]  # fmt: skip
        for book in ("M-010", "M-001", "M-020")
    }
    assert got == {
        "M-010": [-40.2, -3.4, -36.8, 26.5],
        "M-001": [-35.4, -12.1, -23.3, -70.8],
        "M-020": [-37.8, -4.0, -33.8, -58.9],
    }
    assert cut["better_early"] == 4
    first = [c["cut"]["first_change"] for c in crashes]
    assert first == [17, 6, 1, 10, 4, 7, 8, 20]
    # what it lost more than 60/40 in those months comes from one fall, that of 2020
    one = next(c for c in crashes if c["start"] == "2020-02-19")["cut"]
    got = [round(100 * one[b]["early"], 1) for b in ("M-010", "M-001")]
    assert got == [-24.2, -16.2]
    # the cut was chosen after the result was seen: how much hangs on it
    lines = n["crash_lines"]
    assert round(100 * lines["widest"], 1) == 9.2  # after 13 sessions
    at = lines["at"]
    got = (at["sessions"], round(100 * at["M-010"], 1), round(100 * at["M-001"], 1))
    assert got == (23, -28.4, -43.1)
    assert (lines["longer"], lines["better_later"]) == (7, 7)
    assert round(100 * one["M-010"]["later"], 1) == 13.2
    turns = {c["held_change"]["day"]: c["held_change"] for c in crashes}
    blocks = ("equity", "credit", "inflation")

    def held(day, side):
        return [round(100 * turns[day][side][g]) for g in blocks]

    assert (held("2018-02-01", "before"), held("2018-02-01", "after")) == ([76, 87, 51], [72, 42, 7])  # fmt: skip
    assert (held("2020-03-02", "before"), held("2020-03-02", "after")) == ([32, 93, 92], [2, 66, 94])  # fmt: skip


def test_known_answers_of_the_years():
    """Worked out a second way (perl over daily.csv.gz, 2026-12-27) before the code below was first run."""
    _, n = committed()
    lead, gain = n["without_lead"], n["switch_years"]
    assert lead["year"] == 2008
    assert [round(100 * lead[c], 2) for c in ("ours", "theirs")] == [4.88, 7.30]
    assert gain["years"] == [2008, 2022]
    assert [round(100 * gain[c], 1) for c in ("best", "rest")] == [49.3, -14.9]
    assert round(100 * gain["rest_a_year"], 2) == -0.85
    assert round(n["corr_months"], 2) == 0.38


def test_known_answers_of_the_sentences_changed_after_the_reading():
    """The second reader's own scripts (awk over daily.csv.gz, 2026-12-27), before the code below was first run."""
    daily, n = committed()
    page = page_module().Page(n, daily, hb)
    # what is left once the loan costs 1.5 points above the bill rate: without the money for SHY, and with it
    assert [round(v, 4) for v in page.after_loan()] == [0.0434, 0.4341]
    assert [round(v, 4) for v in page.after_loan(short=True)] == [0.0365, 0.3653]

    def over(book, start, end):
        x = page.at10[book]
        x = x[(x.index > start) & (x.index <= end)]
        return len(x), round(100 * ((1 + x).prod() - 1), 1)

    # the fall of 2020 in three pieces: it first made money, and bounced on the last days
    days = ("2020-02-19", "2020-03-06", "2020-03-18", "2020-03-23")
    pieces = list(zip(days, days[1:]))
    assert [over("M-010", *p) for p in pieces] == [(12, 3.9), (8, -25.9), (3, 14.8)]
    assert [over("M-001", *p) for p in pieces] == [(12, -4.6), (8, -11.7), (3, -2.1)]
    whole = page.whole_of(n["falls"][0])
    assert [round(100 * whole[b], 1) for b in ("M-010", "M-001")] == [-11.6, -17.5]
    # SHY is most of the Treasuries, and nearly all it held between July 2006 and January 2007
    short = daily["w_SHY"]
    assert round(100 * short.mean(), 1) == 13.6 and round(100 * n["held"]["rates"], 1) == 17.7  # fmt: skip
    middle = short[(short.index > "2006-06-30") & (short.index <= "2007-01-31")]
    leg = n["falls"][1]["legs"][1]
    assert (leg["from"], leg["to"]) == ("2006-06-30", "2007-01-31")
    assert round(100 * middle.mean(), 1) == 15.3 and round(100 * leg["held"], 1) == 15.6


def test_the_later_windows_against_the_whole_history():
    # the kill line divides the mean Sharpe of the six windows from June 2013 by the whole history's, 0.519
    assert round(0.24925719828729884 / 0.519, 2) == 0.48


def test_the_limits_the_page_quotes_are_those_of_the_config():
    text = (ROOT / "alpha_research/research/factory/factory_config.yaml").read_text(
        encoding="utf-8"
    )
    config = yaml.safe_load(text)
    assert hb.PARAMS["gross_cap"] == config["risk_limits"]["max_gross_leverage"]
    assert hb.PARAMS["loan_spread"] == config["costs"]["financing_spread"]
    # the engine charges the spread on all money borrowed; only these two funds count as cash, so SHY is paid for
    assert config["costs"]["cash_instruments"] == ["BIL", "SGOV"]


#: sentences of other files the page takes numbers from: the sentence there -> name on the page: how that file writes it
QUOTED = {
    "16 countries, 1870–2015": {
        "eq_countries": "16",
        "eq_from": "1870",
        "eq_to": "2015",
    },
    "5.9 points a year over bills, Sharpe 0.28": {
        "eq_prem": "5.9",
        "eq_sharpe": "0.28",
    },
    "1.5 points over bills, Sharpe 0.18": {"bond_prem": "1.5", "bond_sharpe": "0.18"},
    "−0.3% a year over cash in 1950–81, 3.9% in 1981–2019": {
        "bond_bad": "0.3%",
        "bond_from": "1950",
        "bond_to": "1981",
    },
    "IEF explains 51% of its swings": {"tip_share": "51%"},
    "US 1936–2014": {"cr_from": "1936", "cr_to": "2014"},
    "1.4% a year over matched Treasuries, Sharpe 0.37": {
        "cr_prem": "1.4%",
        "cr_sharpe": "0.37",
    },
    "investment grade earned 0.2% to 0.4% a year for credit in 1997–2020": {
        "ig_low": "0.2%",
        "ig_high": "0.4%",
        "ig_from": "1997",
        "ig_to": "2020",
    },
    "(February 2012), gold and silver take 34% of it on average": {
        "metals_from": "February 2012",
        "metals_share": "34%",
    },
    "the average single commodity earned −0.5% a year": {"single_commodity": "0.5%"},
    "futures since 1960": {"trend_from": "1960"},
    "$t$ 5.0 with the long bias taken out": {"trend_t": "5.0"},
    "bond trend 0.74": {"trend_bond": "0.74"},
    "on 55 markets the gain over holding is 0.14% a month": {
        "trend_markets": "55",
        "trend_gain": "0.14%",
    },
    "was the largest loser in 7 of the 11": {"tip_largest": "7", "episodes": "11"},
    "it skipped 18 of its 235 monthly rebalances, between August 2006 and May 2012": {
        "skipped": "18",
        "rebalances": "235",
        "skip_from": "August 2006",
        "skip_to": "May 2012",
    },
    "CPER's bad prints 2014-12-04 and 2015-02-02 were checked": {
        "cper_one": "2014-12-04",
        "cper_two": "2015-02-02",
    },
    "recorded base book (d8cba4eb) -1.1 bp": {"cper_effect": "1.1"},
    "实际风险是股票 30%、信用债 25%、商品 22%、通胀债 14%、国债 9%": {
        "risk_equity": "30%",
        "risk_credit": "25%",
        "risk_commodity": "22%",
        "risk_inflation": "14%",
        "risk_rates": "9%",
    },
    "max_weight: 0.25": {"cap": "0.25"},
    "id: ibkr_tiered bps: 5.0": {"slippage": "5.0"},
    "whole shares on USD 100,000": {"capital": "100,000"},
    "| dsr | 0.707 | 0.95 |": {"dsr": "0.707", "dsr_line": "0.95"},
    "DSR n_trials (effective): `10`": {"tries": "10"},
    "| minbtl | 4921 | 10732 |": {"days_have": "4921", "days_need": "10732"},
    "| is_oos_ratio | 0.480 | 0.5 |": {"later_ratio": "0.480", "later_line": "0.5"},
    '"walkforward_oos_sharpe_mean": 0.24925719828729884': {
        "later_sharpe": "0.24925719828729884"
    },
    '"walkforward_oos_start": "2013-06-28"': {"later_from": "2013-06"},
    '"half": 0, "flat": 0': {"tier_days": '"half": 0, "flat": 0'},
    '"simulated_nav_max_drawdown": -0.07318340116703814': {
        "own_depth": "0.07318340116703814"
    },
    "Drawdown tiers -10% halve / -20% flatten (factory_config)": {
        "tier_half": "-10%",
        "tier_flat": "-20%",
    },
    "Our three trend screens on the same 18 funds all failed": {
        "own_trend_tries": "three"
    },
    "never significant (0.3% to 2.4% a year": {
        "own_trend_low": "0.3%",
        "own_trend_high": "2.4%",
    },
    "4.3 points a year over two centuries": {"emb_for": "4.3"},
    "about zero in 1970–2000": {"emb_from": "1970", "emb_to": "2000"},
    "10.5% in all, and 24 of the 33 lost money": {"curve_bad": "24", "curve_all": "33"},
    "The other 33 alarms from 2008 to 2021": {"curve_from": "2008", "curve_to": "2021"},
    "two weeks before the base book began to fall": {"curve_before": "two weeks"},
    "那次多赚 1.7 个百分点，其余 40 次合计亏 1.9 个百分点": {
        "curve_gain": "1.7",
        "curve_others": "40",
        "curve_lost": "1.9",
    },
    '"mean_gate": 0.34246070742983037': {"gate": "0.34246070742983037"},
    "24 of 28 alarms were false": {"dollar_bad": "24", "dollar_all": "28"},
}
#: one value written two ways: in the file -> on the page
ON_THE_PAGE = {
    "February 2012": "2012 年 2 月",
    "August 2006": "2006-08",
    "May 2012": "2012-05",
    "0.25": "25%",
    "5.0": "5",
    "100,000": "10 万美元",
    "0.707": "0.71",
    "0.480": "0.48",
    "0.24925719828729884": "0.25",
    "2013-06": "2013 年 6 月",
    '"half": 0, "flat": 0': "一天也没有",
    "0.07318340116703814": "7.3%",
    "-10%": "10%",
    "-20%": "20%",
    "three": "三",
    "two weeks": "两周",
    "0.34246070742983037": "34%",
}


def test_every_quoted_number_stands_in_the_file_the_page_names():
    sources = page_module().SOURCES
    quoted = {
        name: (sentence, there)
        for sentence, names in QUOTED.items()
        for name, there in names.items()
    }
    assert set(sources) == set(quoted) | {"skipped_list"}
    for name, (sentence, there) in quoted.items():
        shown, where = sources[name]
        assert there in sentence and shown == ON_THE_PAGE.get(there, there), name
        path = where.split("（")[0]
        file = (hb.shared_root() if path.startswith("data/") else ROOT) / path
        if path.startswith("data/") and not file.is_file():
            continue  # the saved run stays out of git
        text = " ".join(file.read_text(encoding="utf-8").split())
        assert sentence in text, f"{name}: not in {path}"


def test_the_listed_months_are_the_skipped_month_ends():
    said = page_module().SOURCES["skipped_list"][0].split(" 这些月底")[0]
    listed = []
    for stretch in said.split("、"):
        first, last = stretch.split(" 到 ")
        listed += [str(month) for month in pd.period_range(first, last, freq="M")]
    assert listed == committed()[1]["params"]["skipped_month_ends"]


def test_the_ten_year_yields_rebuild_from_the_lake():
    _, numbers = committed()
    if not (
        hb.shared_root() / "data_lake/clean/fred/macro/global/native/series_id=DGS10"
    ).is_dir():
        pytest.skip("the lake is not on this machine")
    assert hb.yields_at(numbers, hb.shared_root()) == numbers["yield10"]


def test_the_plan_s_index_figures_are_spy_held_without_costs():
    """The plan's S&P 500 figures are SPY's close-to-close total return above cash; so is M-002 on the page."""
    daily, n = committed()
    shown = [round(100 * c["M-002"], 1) for c in n["crashes"]]
    assert (shown[0], shown[4], shown[6], shown[7]) == (-33.2, -5.4, -18.7, -13.6)
    x = daily["spy_tr"] - daily["rf"]
    h = x * hb.scale_to_vol(x)
    assert round(252 * h.mean() / 0.10, 2) == 0.53
    assert round(100 * hb.deepest_fall(h)["depth"], 1) == -33.2
    assert round(100 * ((1 + h).prod() ** (252 / len(h)) - 1), 1) == 4.9

    def over(a, b):
        return round(100 * ((1 + h.loc[a:b]).prod() - 1), 1)

    assert over("2008-01-01", "2009-06-30") == -18.3
    assert over("2020-03-01", "2020-04-30") == 0.3
    assert over("2007-10-10", "2009-03-09") == -33.2
    assert over("2020-02-20", "2020-03-23") == -18.7
    assert over("2022-01-04", "2022-10-12") == -13.6
    assert over("2018-01-29", "2018-02-08") == -5.4


def test_page_builds_the_same_twice():
    daily, numbers = committed()
    assert hb.build_page(numbers, daily) == hb.build_page(numbers, daily)


def test_a_wrong_direction_stops_the_build():
    daily, numbers = committed()
    bad = json.loads(json.dumps(numbers))
    bad["books"]["M-001"]["depth"] = -0.01  # then the book's fall is the deeper one
    with pytest.raises(hb.FalseSentence):
        hb.build_page(bad, daily)


def test_own_split_of_a_fall_equals_the_event_study_on_the_paper_stream():
    from alpha_research.backtests.reporting.event_study import load_run
    from alpha_research.backtests.reporting.event_study.book import (
        Window,
        holding_returns,
        profit_by_holding,
    )

    folder = (
        Path(os.environ.get("IBKR_SHARED_ROOT") or ROOT) / "data/backtest_runs/d8cba4eb"
    )
    if not (folder / "stages").is_dir():
        pytest.skip("the saved run is not on this machine")
    book = load_run(folder)
    start, end = "2020-03-06", "2020-03-18"
    profit = profit_by_holding(book, Window.of(book, start, end)).iloc[-1]
    parts = holding_returns(book).copy()
    parts["interest minus costs"] = book.net - parts.sum(axis=1)
    own = hb.split_fall(parts, book.net, pd.Timestamp(start), pd.Timestamp(end))
    for name in own.index:  # the event study counts in percent of the book at the base
        assert own[name] == pytest.approx(profit[name] / 100, abs=1e-12), name
