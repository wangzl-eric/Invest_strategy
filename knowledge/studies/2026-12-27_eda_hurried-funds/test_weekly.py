"""IDEA-117: nothing after a week's positions day reaches a number of that week (plan sections 3 and 7).

Small tables typed by hand or written by a rule in the test. No market data, no random number.
"""

from __future__ import annotations

from importlib import import_module
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from alpha_research.quant_data.futures.spec import BDAY

HERE = Path(__file__).resolve().parent
weekly = import_module(f"knowledge.studies.{HERE.name}.weekly")
D = pd.Timestamp
SESSIONS = pd.DatetimeIndex(
    pd.date_range("2015-01-01", "2022-06-30", freq=BDAY)
).as_unit("ns")


class Bomb:
    """A price nobody may look at."""

    def _boom(self, *args, **kwargs):
        raise AssertionError("a price after the positions day was read")

    __float__ = __int__ = __index__ = __bool__ = __abs__ = __neg__ = _boom
    __add__ = __radd__ = __sub__ = __rsub__ = __mul__ = __rmul__ = _boom
    __truediv__ = __rtruediv__ = __pow__ = __lt__ = __le__ = __gt__ = __ge__ = _boom
    __eq__ = __ne__ = _boom
    __hash__ = object.__hash__


def daily(first, last, returns, start=100.0, contract="CLZ2030", carry=0.05):
    """A market by session: the returns repeat in the order given."""
    index = SESSIONS[(SESSIONS >= D(first)) & (SESSIONS <= D(last))]
    ret = np.resize(np.asarray(returns, dtype=float), len(index))
    ret[0] = np.nan  # the first settle has no return
    settle = start * np.cumprod(1 + np.nan_to_num(ret))
    columns = {"ret": ret, "settle": settle, "contract": contract, "carry": carry}
    return pd.DataFrame(columns, index=index)


def tuesdays(first, last):
    return pd.DatetimeIndex(pd.date_range(first, last, freq="W-TUE")).as_unit("ns")


# ------------------------------------------------------------------ the weekly return


def test_a_week_compounds_from_the_day_after_the_last_report_to_this_one():
    t = daily("2019-03-04", "2019-03-19", [0.0])
    t["ret"] = 0.0
    t.loc[
        D("2019-03-12"), "ret"
    ] = 0.50  # the positions day of the week before: not ours
    t.loc[D("2019-03-13"), "ret"] = 0.10  # Wednesday
    t.loc[D("2019-03-19"), "ret"] = -0.20  # Tuesday, the positions day
    days = pd.DatetimeIndex([D("2019-03-12"), D("2019-03-19")])
    got = weekly.week_rows(t, days, SESSIONS)
    # by hand: 1.10 x 0.80 - 1 = -0.12
    assert got["R"].iloc[1] == pytest.approx(-0.12)
    assert np.isnan(got["R"].iloc[0])  # no week before the first day


def test_three_percent_in_a_two_percent_market_is_one_and_a_half():
    # 52 past weeks at +2% and -2% in turn have a standard deviation of 0.02 x sqrt(52/51)
    past = [0.02, -0.02] * 26
    r = pd.DataFrame({"CL": past + [0.03]}, index=tuesdays("2018-01-02", "2019-01-01"))
    sigma = 0.02 * np.sqrt(52 / 51)
    assert weekly.usual_move(r)["CL"].iloc[-1] == pytest.approx(sigma)
    assert weekly.price_move(r)["CL"].iloc[-1] == pytest.approx(0.03 / sigma)
    assert 0.03 / 0.02 == pytest.approx(1.5)  # plan 5.5, with sigma given as 2%


def test_this_week_is_not_in_its_own_usual_move_and_46_past_weeks_are_enough():
    days = tuesdays("2018-01-02", "2019-01-01")
    r = pd.DataFrame({"CL": [0.02, -0.02] * 26 + [0.03]}, index=days)
    wild = r.copy()
    wild.iloc[-1] = 9.0
    assert weekly.usual_move(wild)["CL"].iloc[-1] == weekly.usual_move(r)["CL"].iloc[-1]
    six_gone, seven_gone = r.copy(), r.copy()
    six_gone.iloc[1:7] = np.nan
    seven_gone.iloc[1:8] = np.nan
    assert np.isfinite(weekly.usual_move(six_gone)["CL"].iloc[-1])
    assert np.isnan(weekly.usual_move(seven_gone)["CL"].iloc[-1])


# --------------------------------------------------------- holes and prices below zero


def test_a_hole_inside_the_week_makes_it_missing_and_is_listed_apart():
    t = daily("2019-03-04", "2019-03-26", [0.01])
    t = t.drop(D("2019-03-14"))  # a Thursday the files lack
    days = tuesdays("2019-03-05", "2019-03-26")
    got = weekly.week_rows(t, days, SESSIONS)
    assert list(got["hole"]) == [False, False, True, False]
    assert np.isnan(got["R"][D("2019-03-19")]) and np.isfinite(
        got["R"][D("2019-03-26")]
    )
    assert weekly.holes(t, SESSIONS, days) == [D("2019-03-14")]


def test_without_a_settle_on_the_positions_day_the_last_one_before_closes_the_week():
    t = daily("2019-03-04", "2019-03-26", [0.01]).drop(D("2019-03-19"))
    days = tuesdays("2019-03-05", "2019-03-26")
    got = weekly.week_rows(t, days, SESSIONS)
    # Wednesday to Monday: four sessions at +1%
    assert got["R"][D("2019-03-19")] == pytest.approx(1.01**4 - 1)
    assert got["settle"][D("2019-03-19")] == t["settle"][D("2019-03-18")]
    assert not got["hole"].any()
    assert weekly.holes(t, SESSIONS, days) == [D("2019-03-19")]


def test_a_market_holiday_is_no_hole():
    t = daily("2019-04-08", "2019-04-23", [0.01])
    assert D("2019-04-19") not in t.index  # Good Friday
    got = weekly.week_rows(t, tuesdays("2019-04-09", "2019-04-23"), SESSIONS)
    assert not got["hole"].any()
    assert got["R"][D("2019-04-23")] == pytest.approx(1.01**4 - 1)


@pytest.mark.parametrize("day", ["2020-04-20", "2020-04-21"])
def test_a_held_contract_at_or_below_zero_makes_the_week_missing(day):
    t = daily("2020-04-06", "2020-05-05", [0.0])
    t.loc[D(day), "settle"] = 0.0 if day.endswith("21") else -37.63
    got = weekly.week_rows(t, tuesdays("2020-04-07", "2020-05-05"), SESSIONS)
    assert np.isnan(got["R"][D("2020-04-21")]) and got["below_zero"][D("2020-04-21")]
    # it is the start of the next week when it is the positions day itself
    assert got["below_zero"][D("2020-04-28")] == day.endswith("21")
    assert np.isfinite(got["R"][D("2020-05-05")])


def test_a_contract_left_below_zero_on_its_change_day_counts_too():
    t = daily("2020-04-06", "2020-04-28", [0.0])
    t.loc[
        D("2020-04-20"), "ret"
    ] = -3.06  # the old contract's last day; the new one is at 20
    got = weekly.week_rows(t, tuesdays("2020-04-07", "2020-04-28"), SESSIONS)
    assert np.isnan(got["R"][D("2020-04-21")]) and got["below_zero"][D("2020-04-21")]


# ---------------------------------------------------- nothing after the positions day

PATTERN = [0.010, -0.004, 0.007, -0.012, 0.003, 0.009, -0.006]


def _numbers(tables, day):
    names = ("R", "sigma", "rho", "carry", "momentum", "settle")
    return {n: tables[n].loc[:day].astype(float) for n in names}


def test_a_later_price_explodes_when_it_is_read():
    with pytest.raises(AssertionError, match="was read"):
        float(Bomb())
    t = daily("2019-03-04", "2019-03-19", [0.01]).astype(object)
    t.loc[D("2019-03-15"), ["ret", "settle"]] = Bomb()
    with pytest.raises(AssertionError, match="was read"):
        weekly.week_rows(t, tuesdays("2019-03-05", "2019-03-19"), SESSIONS)


def test_every_week_is_computed_without_reading_a_later_row():
    t = {"CL": daily("2018-01-02", "2020-03-31", PATTERN)}
    days = tuesdays("2018-01-09", "2020-03-31")
    whole = weekly.week_tables(t, days, SESSIONS)
    assert (
        whole["rho"]["CL"].notna().sum() > 60
        and whole["momentum"]["CL"].notna().sum() > 40
    )
    assert whole["carry"]["CL"].notna().sum() > 30
    for day in days[50::7]:
        mined = t["CL"].astype(object)
        later = mined.index > day
        for column in mined.columns:
            mined.loc[later, column] = Bomb()
        got = weekly.week_tables({"CL": mined}, days[days <= day], SESSIONS)
        for name, table in _numbers(got, day).items():
            pd.testing.assert_frame_equal(
                table, _numbers(whole, day)[name], check_freq=False
            )
        assert list(got["contract"]["CL"]) == list(whole["contract"]["CL"].loc[:day])


def test_absurd_prices_after_a_positions_day_change_nothing_up_to_that_day():
    t = daily("2018-01-02", "2020-03-31", PATTERN)
    days = tuesdays("2018-01-09", "2020-03-31")
    day = D("2019-11-12")
    absurd = t.copy()
    later = absurd.index > day
    absurd.loc[later, ["ret", "settle", "carry"]] = [7.0, 1e9, -50.0]
    a = weekly.week_tables({"CL": t}, days, SESSIONS)
    b = weekly.week_tables({"CL": absurd}, days, SESSIONS)
    for name, table in _numbers(a, day).items():
        pd.testing.assert_frame_equal(table, _numbers(b, day)[name], check_freq=False)
    assert b["R"]["CL"][D("2019-11-19")] > 1000  # they really were there the week after


# --------------------------------------------------------------- momentum and carry


def test_momentum_counts_sessions_252_to_21_before_the_positions_day():
    t = daily("2018-01-02", "2019-12-31", [0.001])
    day = D("2019-11-12")
    days = pd.DatetimeIndex([day])
    back = t.index.get_loc(day)
    assert weekly.momentum(t, days)[day] == pytest.approx(1.001**231 - 1)
    for sessions_before, counts in ((20, False), (21, True), (251, True), (252, False)):
        one = t.copy()
        one.iloc[back - sessions_before, one.columns.get_loc("ret")] = 0.5
        moved = weekly.momentum(one, days)[day] > 0.4
        assert moved == counts, sessions_before


def test_the_last_finished_month_end_decides_the_carry():
    # Tuesday 2019-12-31 is the last session of its month; Tuesday 2021-12-28 is not
    assert weekly.finished_month(D("2019-12-31"), SESSIONS) == pd.Period("2019-12")
    assert weekly.finished_month(D("2019-12-24"), SESSIONS) == pd.Period("2019-11")
    assert weekly.finished_month(D("2021-12-28"), SESSIONS) == pd.Period("2021-11")


def test_carry_is_the_mean_of_twelve_month_ends_over_the_yearly_volatility():
    t = daily("2018-01-02", "2019-12-31", [0.01, -0.01])
    month = t.index.to_period("M")
    t["carry"] = [float(m.month) for m in month]  # every month carries its own number
    day = D("2019-06-11")
    got = weekly.carry_score(t, pd.DatetimeIndex([day]), SESSIONS)[day]
    # finished months: June 2018 (6) to December (12), January (1) to May 2019 (5): mean 6.5.
    # 252 returns of +1% and -1% in turn: sd = 0.01 sqrt(252/251), over a year times sqrt(252)
    assert got == pytest.approx(6.5 / (0.01 * np.sqrt(252 / 251) * np.sqrt(252)))
    running = t.copy()
    running.loc[
        (month == pd.Period("2019-06")), "carry"
    ] = 99.0  # the month is not finished
    assert weekly.carry_score(running, pd.DatetimeIndex([day]), SESSIONS)[day] == got


# -------------------------------------------- the change of contract (plan 5.7)


def test_the_deadline_comes_from_the_contract_calendar():
    # May 2019 crude: the 25th of April is a Thursday, three sessions earlier is Monday the 22nd,
    # the last trading day. Two sessions before that, over Good Friday: Wednesday the 17th.
    assert weekly.deadline("CL", 2019, 5) == D("2019-04-17")
    # May 2019 corn: first notice is the last session of April, the 30th; two before: the 26th
    assert weekly.deadline("ZC", 2019, 5) == D("2019-04-26")


def test_a_leg_changes_its_contract_only_between_entry_and_day_ten():
    # positions of 2019-04-09: entry Monday 04-15 (day 4), day 10 is Wednesday 04-24
    assert weekly.must_change("CL", "CLK2019", D("2019-04-15"), D("2019-04-24")) == 1
    assert weekly.must_change("CL", "CLM2019", D("2019-04-15"), D("2019-04-24")) == 0
    # the deadline on the entry day: we enter the next contract, whose deadline is in May
    assert weekly.must_change("CL", "CLK2019", D("2019-04-17"), D("2019-04-26")) == 0
    # the deadline on day 10: we leave at that settle anyway
    assert weekly.must_change("CL", "CLK2019", D("2019-04-09"), D("2019-04-17")) == 0
    # corn has no June contract: after May comes July
    assert weekly._next_active("ZC", 2019, 5) == (2019, 7)
    assert weekly._next_active("ZC", 2019, 12) == (2020, 3)
