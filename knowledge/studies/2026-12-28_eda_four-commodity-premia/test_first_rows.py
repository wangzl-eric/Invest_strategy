"""Known answers of eda_plan.md for the rows released first, worked out by hand (goal G315, before any data run)."""

from __future__ import annotations

from importlib import import_module
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

fr = import_module(
    f"knowledge.studies.{Path(__file__).resolve().parent.name}.first_rows"
)


def test_the_bond_of_known_answer_8():
    assert fr.bond_return(0.04, 0.04, 30) == pytest.approx(1.02 ** (60 / 365.25) - 1)
    assert fr.bond_return(0.04, 0.041, 30) == pytest.approx(-0.004825, abs=1e-6)


def test_a_joint_fall_needs_both():
    days = pd.DatetimeIndex(["1993-01-29", "1993-02-26", "1993-03-31", "1993-04-30"])
    shares = pd.Series([100.0, 99.0, 98.0, 99.0], index=days)
    yields = pd.Series([4.0, 4.0, 4.1, 4.3], index=days)
    marks = fr.both_fell(fr.two_returns(shares, yields))
    assert marks.to_dict() == {
        pd.Period("1993-02", "M"): False,
        pd.Period("1993-03", "M"): True,
        pd.Period("1993-04", "M"): False,
    }
    with pytest.raises(ValueError):
        fr.two_returns(shares.drop(days[2]), yields)


def test_agreement_counts():
    m = pd.period_range("2003-01", periods=4, freq="M")
    a = fr.agreement(
        pd.Series([True, True, False, False], m),
        pd.Series([True, False, True, False], m),
    )
    assert (a["first marks"], a["second marks"], a["both mark"]) == (2, 2, 1)
    assert a["only first"] == ["2003-02"] and a["same mark, share"] == 0.5


def test_a_report_is_used_28_days_late():
    days = pd.date_range("2008-01-01", periods=70, freq="7D")
    lean = pd.DataFrame({"A": np.arange(70.0)}, index=days)
    end = days[60] + pd.Timedelta(days=28)
    got = fr.slow_lean(lean, pd.DatetimeIndex([end, end - pd.Timedelta(days=1)]))["A"]
    assert got.iloc[0] == pytest.approx(np.arange(9, 61).mean())
    assert got.iloc[1] == pytest.approx(np.arange(8, 60).mean())


def test_the_hedger_line_counts_markets_and_ranks():
    days = pd.date_range("2008-01-01", periods=200, freq="7D")
    t = np.arange(200)
    new = pd.DataFrame({f"m{i}": i + np.sin(t / (3 + i)) for i in range(14)}, days)
    ends = pd.date_range("2009-06-30", "2011-06-30", freq="ME")
    row = fr.hedger_row(new, new, ends)
    assert row["status"] == "holds" and row["markets that follow"] == 14
    three_turned = new.copy()
    three_turned[["m0", "m1", "m2"]] = (
        2 * new[["m0", "m1", "m2"]].mean() - new[["m0", "m1", "m2"]]
    )
    row = fr.hedger_row(three_turned, new, ends)
    assert row["markets that follow"] == 11 and row["status"] == "refuted"
    assert row["rank correlation"] > 0.9


def test_skew_has_the_sign_of_the_one_big_week():
    days = pd.bdate_range("2011-01-03", periods=520)
    r = pd.DataFrame({"down": 0.0, "up": 0.0}, index=days)
    r.loc[days[400], "down"], r.loc[days[400], "up"] = -0.10, 0.10
    r += 1e-4 * np.sin(np.arange(520))[:, None]
    weekly, daily = fr.skews(r)
    assert weekly["down"].iloc[-1] < 0 < weekly["up"].iloc[-1]
    assert daily["down"].iloc[-1] < 0 < daily["up"].iloc[-1]


def test_july_1998_turns_on_the_coupon():
    """Yield 5.44% to 5.50%: by 31 days the bond gains a hair (not a joint fall), by a twelfth of a year it loses one."""
    assert fr.bond_return(0.0544, 0.0550, 31) == pytest.approx(0.000026, abs=1e-6)
    assert fr.bond_return(0.0544, 0.0550, 365.25 / 12) == pytest.approx(
        -0.000057, abs=1e-6
    )
