"""Known answers of joint_falls_plan.md, worked out by hand (goal G315, 2026-12-28, before any data run)."""

from __future__ import annotations

from importlib import import_module
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

jf = import_module(
    f"knowledge.studies.{Path(__file__).resolve().parent.name}.joint_falls"
)
TUESDAYS = pd.date_range(
    "2015-09-01", periods=9, freq="7D"
)  # five in September, four in October


def test_a_month_of_four_equal_sales_and_one_that_cancels():
    x = pd.DataFrame(
        {"A": [np.nan] * 5 + [-0.02] * 4, "B": [np.nan] * 5 + [0.02, -0.02] * 2},
        index=TUESDAYS,
    )
    z = jf.month_changes(x, pd.DataFrame(0.02, index=TUESDAYS, columns=["A", "B"]))
    assert z.loc["2015-10"].to_dict() == pytest.approx({"A": -2.0, "B": 0.0})
    assert z.loc["2015-09"].isna().all()


def test_the_usual_week_is_the_one_known_before_the_month():
    x = pd.DataFrame({"A": [0.0] * 5 + [-0.02] * 4}, index=TUESDAYS)
    size = pd.DataFrame({"A": [0.02] * 6 + [9.0] * 3}, index=TUESDAYS)
    assert jf.month_changes(x, size).loc["2015-10", "A"] == pytest.approx(-2.0)


def test_one_missing_report_and_a_month_of_three_give_nothing():
    x = pd.DataFrame({"A": [0.01] * 5 + [0.01, np.nan, 0.01, 0.01]}, index=TUESDAYS)
    size = pd.DataFrame({"A": 0.01}, index=TUESDAYS)
    z = jf.month_changes(x, size)["A"]
    assert z["2015-09"] == pytest.approx(5 / np.sqrt(5)) and np.isnan(z["2015-10"])
    assert jf.month_changes(x.iloc[:8], size.iloc[:8])["A"].isna()["2015-10"]


def test_both_fell_needs_both():
    r = pd.DataFrame({"SPY": [-0.01, -0.01, 0.02], "IEF": [-0.001, 0.0, -0.01]})
    assert list(jf.both_fell(r)) == [True, False, False]
    with pytest.raises(ValueError):
        jf.both_fell(r.where(r > 0))


def test_returns_run_between_the_same_two_report_days():
    days = pd.DatetimeIndex(
        ["2013-08-27", "2013-09-03", "2013-09-10", "2013-09-17", "2013-09-24"]
    )
    close = pd.DataFrame(
        {"SPY": [90.0, 100, 99, 105], "IEF": [100.0, 100, 99.5, 101]},
        index=pd.DatetimeIndex(
            ["2013-08-26", "2013-08-27", "2013-09-24", "2013-09-30"]
        ),
    )
    r = jf.span_returns(close, days)
    assert list(r.index) == [pd.Period("2013-09", "M")]
    assert r.iloc[0].to_dict() == pytest.approx({"SPY": -0.01, "IEF": -0.005})
    assert bool(jf.both_fell(r).iloc[0])
    no_session = jf.span_returns(close.drop(pd.Timestamp("2013-08-27")), days)
    assert no_session["SPY"].iloc[0] == pytest.approx(0.1)


def test_what_producers_took():
    assert jf.taken_by(
        pd.DataFrame({"A": [-2.0]}), pd.DataFrame({"A": [1.5]})
    ) == pytest.approx(0.75)
    two = jf.taken_by(pd.DataFrame({"A": [-2.0, 1.0]}), pd.DataFrame({"A": [1.0, 1.0]}))
    assert two == pytest.approx(0.0)


def _means(a, b, c, d):
    return pd.Series({"e": a, "m": b, "g": c, "l": d, "all": np.mean([a, b, c, d])})


def test_the_three_readings():
    zero = _means(0, 0, 0, 0)
    assert jf.reading(_means(-1, -1, -1, 1), zero) == "funds left commodities"
    assert jf.reading(_means(-3, -1, 1, 1), zero) == "no clear side"  # only two classes
    assert (
        jf.reading(_means(-0.2, -0.2, -0.2, -0.2), zero) == "no clear side"
    )  # above the line
    assert jf.reading(_means(1, 1, 1, 0.5), zero) == "funds bought"


def test_the_table_by_hand():
    classes = {c: [f"{c}{i}" for i in range(3)] for c in "emgl"}
    names = [m for ms in classes.values() for m in ms]
    months = pd.period_range("2013-05", periods=3, freq="M")
    fund = pd.DataFrame(
        [[-1.0] * 12, [0.5] * 12, [-0.5] * 12], index=months, columns=names
    )
    falls = pd.Series([True, False, True], index=months)
    weeks = pd.DatetimeIndex(["2013-05-07", "2013-06-04", "2013-07-02"])
    z = pd.DataFrame([[-1.0] * 12, [0.5] * 12, [0.0] * 12], index=weeks, columns=names)
    t = jf.table(fund, -0.5 * fund, z, falls, classes)
    assert t["mean Z, joint falls"]["all"] == pytest.approx(-0.75)
    assert t["reading"] == "funds left commodities"
    assert t["months"] == {"joint falls": 2, "others": 1, "joint falls without 2013": 0}
    assert t["producers took, joint falls"] == pytest.approx(0.5)
    assert t["share of clear market-weeks, joint falls"] == pytest.approx(0.5)
    assert t["share of clear market-weeks, other months"] == 0.0
