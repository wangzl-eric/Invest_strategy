"""Tests that fail when somebody breaks a rule of eda_plan.md section 3. Tables typed by hand."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

HERE = Path(__file__).resolve().parent


def _load(name):
    spec = importlib.util.spec_from_file_location(
        f"idea117_{name}", HERE / f"{name}.py"
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


calc, measure = _load("calc"), _load("measure")
T = pd.Timestamp
near = pytest.approx


def weeks(n, start="2015-01-06"):
    return pd.date_range(start, periods=n, freq="7D")


# ---------------------------------------------------------------- the scale


def test_the_week_itself_is_not_in_its_own_scale():
    x = pd.DataFrame({"A": [0.03, -0.03] * 26 + [3.0, 0.0]}, weeks(54))
    z = calc.scaled(x, calc.usual_size(x))["A"]
    assert z.iloc[52] == near(
        100.0
    )  # 3.0 / 0.03; with itself inside it could not pass 7.3
    # the week after does know it: 51 squares of 0.0009 and one of 9, over 52
    assert calc.usual_size(x)["A"].iloc[53] == near(((51 * 0.0009 + 9) / 52) ** 0.5)


def test_the_week_itself_is_not_in_its_own_habit():
    lean = pd.DataFrame({"A": [0.3, 0.5] * 78 + [40.4]}, weeks(157))
    q = calc.against_own_past(lean)["A"].iloc[-1]
    assert q == near(
        40.0 / (0.1 * (156 / 155) ** 0.5)
    )  # mean 0.4, sample sd just above 0.1


@pytest.mark.parametrize("there, answers", [(46, True), (45, False)])
def test_at_least_46_of_the_52_past_weeks(there, answers):
    past = [0.03] * there + [np.nan] * (52 - there)
    x = pd.DataFrame({"A": past + [0.06]}, weeks(53))
    z = calc.scaled(x, calc.usual_size(x))["A"].iloc[-1]
    assert (
        (z == near(2.0)) if answers else np.isnan(z)
    )  # the mean is over those present


@pytest.mark.parametrize("there, answers", [(138, True), (137, False)])
def test_at_least_138_of_the_156_past_weeks(there, answers):
    past = ([0.3, 0.5] * 78)[:there] + [np.nan] * (156 - there)
    lean = pd.DataFrame({"A": past + [0.5]}, weeks(157))
    assert np.isfinite(calc.against_own_past(lean)["A"].iloc[-1]) == answers


def test_the_53rd_week_back_is_forgotten():
    x = pd.DataFrame({"A": [50.0] + [0.03] * 52 + [0.06]}, weeks(54))
    assert calc.scaled(x, calc.usual_size(x))["A"].iloc[-1] == near(2.0)


# ---------------------------------------------------------------- the weekly change


@pytest.mark.parametrize(
    "days, exists", [(5, 0), (6, 1), (7, 1), (8, 1), (9, 0), (14, 0)]
)
def test_a_change_needs_two_reports_a_week_apart(days, exists):
    i = pd.DatetimeIndex([T("2015-01-06"), T("2015-01-06") + pd.Timedelta(days=days)])
    net, oi = pd.DataFrame({"A": [100.0, 160]}, i), pd.DataFrame(
        {"A": [1000.0, 1000]}, i
    )
    assert calc.weekly_change(net, oi)["A"].notna().sum() == exists
    assert calc.ratio_change(net, oi)["A"].notna().sum() == exists


def test_a_missing_report_costs_two_changes_and_is_not_bridged():
    net = pd.DataFrame({"A": [100, 110, np.nan, 130, 140]}, weeks(5), dtype=float)
    oi = net * 0 + 1000.0
    x = calc.weekly_change(net, oi)["A"]
    assert x.isna().tolist() == [True, False, True, True, False]


def test_nobody_trading_is_no_change_when_open_interest_shrinks():
    i = weeks(2)
    net, oi = pd.DataFrame({"A": [100.0, 100]}, i), pd.DataFrame(
        {"A": [1000.0, 500]}, i
    )
    assert calc.weekly_change(net, oi)["A"].iloc[1] == 0
    assert calc.ratio_change(net, oi)["A"].iloc[1] == near(0.1)


# ---------------------------------------------------------------- speaking


def test_a_class_with_two_usable_markets_does_not_speak():
    z = pd.DataFrame({"a": [2.0, 2.0], "b": [-2.0, -2.0], "c": [np.nan, 0.0]}, weeks(2))
    classes = {"x": ["a", "b", "c"]}
    assert calc.class_counts(z, classes)["x"].tolist() == [False, True]
    assert calc.speaks(z, classes)["x"].tolist() == [False, True]
    assert calc.pairs(z, classes)["week"].tolist() == [z.index[1]]


def test_the_line_belongs_to_clear():
    z = pd.DataFrame(
        {"a": [1.0, 0.999], "b": [-1.0, -1.0], "c": [0.0, np.nan]}, weeks(2)
    )
    assert calc.clear(z)["a"].tolist() == [1, 0]
    assert calc.clear(z)["b"].tolist() == [-1, -1]
    assert calc.clear(z)["c"].isna().tolist() == [False, True]


def test_the_slow_form_buys_the_highest():
    q = pd.DataFrame({"a": [1.5], "b": [-1.5], "c": [0.0]}, weeks(1))
    p = calc.pairs(q, {"x": ["a", "b", "c"]}, buy="highest")
    assert p[["buy", "sell"]].values.tolist() == [["a", "b"]]


# ---------------------------------------------------------------- late reports

SESSIONS = pd.bdate_range("2015-01-01", "2015-12-31")


def test_a_late_report_is_not_traded_and_nothing_is_moved_back():
    p = pd.DataFrame(
        {"week": weeks(4), "cls": ["x"] * 4, "buy": ["a"] * 4, "sell": ["b"] * 4}
    )
    days = weeks(4)  # Tuesdays
    published = pd.Series(
        # Friday; the Monday after (day 5); the Tuesday after (day 6); no day known
        [days[0] + pd.Timedelta(days=3), days[1] + pd.Timedelta(days=6)]
        + [days[2] + pd.Timedelta(days=7), pd.NaT],
        index=days,
    )
    plan = calc.schedule(published, SESSIONS)
    assert plan["e"].iloc[:3].tolist() == [4, 5, 6]
    assert plan["enterable"].tolist() == [True, True, False, False]
    assert plan["lost"].tolist() == [0, 1, 6, 6]
    assert calc.enterable_only(p, plan)["week"].tolist() == list(days[:2])


def test_a_pair_whose_week_has_no_publication_line_is_an_error():
    p = pd.DataFrame({"week": weeks(2), "cls": "x", "buy": "a", "sell": "b"})
    plan = calc.schedule(pd.Series({weeks(1)[0]: T("2015-01-09")}), SESSIONS)
    with pytest.raises(KeyError):
        calc.enterable_only(p, plan)


def test_the_publication_day_itself_is_too_late():
    monday = T("2015-01-12")
    assert calc.first_usable_session(T("2015-01-06"), monday, SESSIONS) == 5  # Tuesday
    with pytest.raises(ValueError):
        calc.first_usable_session(T("2015-01-06"), T("2015-01-05"), SESSIONS)


# ---------------------------------------------------------------- classes and later weeks


def test_a_class_with_19_pairs_is_named_and_left_out():
    values = pd.Series({"x": 0.2, "y": 0.4, "z": 0.9})
    mean, out = measure.class_mean(values, pd.Series({"x": 20, "y": 300, "z": 19}))
    assert (mean, out) == (near(0.3), ["z"])  # equal weights, whatever the count
    mean, out = measure.class_mean(values, pd.Series({"x": 1, "y": 1}))
    assert np.isnan(mean) and out == ["x", "y", "z"]


def test_a_gap_in_the_later_reports_takes_the_leg_out():
    i = weeks(4)
    x = pd.DataFrame({"a": [0.1, np.nan, 0.2, 0.3], "b": [0.1, 0.1, 0.2, 0.3]}, i)
    assert measure.weeks_ahead(x, 1).iloc[0].isna().tolist() == [True, False]
    assert measure.weeks_ahead(x, 2).iloc[0].isna().tolist() == [True, False]
    assert measure.weeks_ahead(x, 2)["b"].iloc[0] == 0.2


def test_weeks_three_and_four_add_up_to_the_same_direction():
    i = weeks(5)
    x = pd.DataFrame({"a": [0.1, -9, -9, 0.3, -0.1], "b": [-0.1, 9, 9, -0.1, 0.1]}, i)
    leg = pd.DataFrame(
        {
            "week": [i[0]] * 2,
            "cls": "x",
            "market": ["a", "b"],
            "z": [2.0, -2],
            "sign": [1.0, -1],
        }
    )
    # a: 0.3 - 0.1 > 0 as z; b: -0.1 + 0.1 = 0 is not the same direction; weeks 1, 2 left out
    share, n = measure.same_way_share(leg, x)
    assert (share["x"], n["x"]) == (near(0.5), 1)


def test_explained_share_leaves_a_week_with_two_whole_markets_out():
    y = pd.DataFrame({"a": [1.0, 5], "b": [0.0, 1], "c": [-1.0, 9]}, weeks(2))
    x = pd.DataFrame({"a": [1.0, 7], "b": [1.0, 2], "c": [-2.0, np.nan]}, weeks(2))
    fit = measure.explained_share(y, [x], {"k": ["a", "b", "c"]})
    assert fit["n"]["k"] == 3 and fit["V"] == near(0.75)


def test_the_legs_only_pick_which_squares_count():
    y = pd.DataFrame({"a": [1.0], "b": [0.0], "c": [-1.0]}, weeks(1))
    x = pd.DataFrame({"a": [1.0], "b": [1.0], "c": [-2.0]}, weeks(1))
    only = pd.DataFrame({"week": [y.index[0]] * 2, "market": ["a", "c"]})
    fit = measure.explained_share(y, [x], {"k": ["a", "b", "c"]}, only=only)
    # one regression over all three: b = 3/6, left (0.5, -0.5, 0); of a and c V = 1 - 0.25/2. A
    # new regression on these two alone would say b = 3/5 and V = 0.9
    assert fit["b"] == [near(0.5)] and fit["V"] == near(0.875)
    assert fit["rows"]["market"].tolist() == ["a", "c"] and fit["n"]["k"] == 2


def test_each_class_weighs_the_same_among_the_legs_too():
    i = weeks(1)
    y = pd.DataFrame([[1.0, 0, -1, 1, 0, -1]], i, ["a1", "a2", "a3", "b1", "b2", "b3"])
    x = pd.DataFrame([[1.0, 1, -2, 0, 1, -1]], i, y.columns)
    classes = {"a": ["a1", "a2", "a3"], "b": ["b1", "b2", "b3"]}
    only = pd.DataFrame({"week": [i[0]] * 3, "market": ["a1", "a3", "b1"]})
    # b = (3 + 1) / (6 + 2) = 0.5; squares left: a1 0.25, a3 0, b1 1. Class means of the legs:
    # (0.125 + 1) / (1 + 1) = 0.5625; counting the three legs alike would give 1.25 / 3
    assert measure.explained_share(y, [x], classes, only=only)["V"] == near(0.4375)


def test_did_the_market_bought_most_rise_more():
    i = weeks(3)
    p = pd.DataFrame({"week": i, "cls": "k", "buy": "a", "sell": "b"})
    rho = pd.DataFrame({"a": [0.5, 1.0, np.nan], "b": [1.5, -1.0, 2.0]}, i)
    # b is the market the funds bought most: 1.5 > 0.5 yes, -1 > 1 no, the third has no price
    assert measure.moved_with_funds(p, rho)["agrees"].tolist() == [True, False]


def test_the_heavy_side_is_above_the_median_and_not_the_mean():
    lean = pd.DataFrame({"a": [0.9], "b": [0.2], "c": [0.1], "d": [0.0]}, weeks(1))
    # median 0.15: a and b; the mean, 0.3, would leave a alone
    assert measure.heavy_side(lean).iloc[0].tolist() == [1, 1, 0, 0]
    lean[
        "c"
    ] = np.nan  # median of the three there is 0.2; at the median is not above it
    heavy = measure.heavy_side(lean).iloc[0]
    assert heavy[["a", "b", "d"]].tolist() == [1, 0, 0] and np.isnan(heavy["c"])
