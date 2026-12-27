"""The four bad-times rules and the total over a stretch (G309). Made-up series, answers worked out by hand."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from alpha_research.portfolio import bad_times as bt

pytestmark = pytest.mark.unit


def _days(n: int) -> pd.DatetimeIndex:
    return pd.bdate_range("2020-01-01", periods=n)


def _dates(*d: str) -> pd.DatetimeIndex:
    return pd.DatetimeIndex(d)


def _at(stretches, sessions) -> list:
    """Each stretch as its (first, last) position in ``sessions``, after checking that no session in between is left out."""
    out = []
    for s in stretches:
        a, b = sessions.get_loc(s[0]), sessions.get_loc(s[-1])
        assert list(s) == list(sessions[a : b + 1])
        out.append((a, b))
    return out


# ----------------------------------------------------------------------------- recessions


def test_recession_months_in_a_row_are_one_stretch_from_first_to_last_session():
    sessions = _dates(
        "2001-01-30",
        "2001-01-31",
        "2001-02-01",
        "2001-02-02",
        "2001-03-01",
        "2001-04-02",
    )
    usrec = pd.Series(
        [0, 1, 1, 0], _dates("2001-01-01", "2001-02-01", "2001-03-01", "2001-04-01")
    )
    # February and March are 1: the three sessions of those two months
    assert _at(bt.recessions(usrec, sessions), sessions) == [(2, 4)]


def test_recession_at_the_start_of_the_data_and_a_second_one():
    sessions = _dates("2001-01-30", "2001-01-31", "2001-02-01", "2001-03-01")
    usrec = pd.Series([1, 0, 1], _dates("2001-01-01", "2001-02-01", "2001-03-01"))
    assert _at(bt.recessions(usrec, sessions), sessions) == [(0, 1), (3, 3)]


def test_recession_month_with_no_session_gives_no_stretch():
    sessions = _dates("2001-01-30", "2001-01-31")
    usrec = pd.Series([0, 1], _dates("2001-01-01", "2001-02-01"))
    assert bt.recessions(usrec, sessions) == []


# ----------------------------------------------------------------------------- storms


def _vix(sessions, **hot) -> pd.Series:
    v = pd.Series(20.0, sessions)
    for at, value in hot.items():
        v.iloc[int(at[1:])] = value
    return v


def test_storm_window_is_cut_at_the_start_of_the_data():
    sessions = _days(40)
    # hot on session 2: 10 before would be -8, so it starts at 0; 10 after ends at 12
    assert _at(bt.storms(_vix(sessions, d2=30), sessions), sessions) == [(0, 12)]


def test_storm_needs_a_close_above_25_not_at_25():
    sessions = _days(40)
    assert bt.storms(_vix(sessions, d20=25.0), sessions) == []
    assert _at(bt.storms(_vix(sessions, d20=25.01), sessions), sessions) == [(10, 30)]


def test_overlapping_storm_windows_join():
    sessions = _days(40)
    # 2..22 and 15..35 share sessions: one stretch 2..35
    got = bt.storms(_vix(sessions, d12=30, d25=40), sessions)
    assert _at(got, sessions) == [(2, 35)]


def test_storm_windows_apart_stay_apart_and_touching_ones_are_one():
    sessions = _days(40)
    # 0..20 and 23..39 (cut at the end): sessions 21 and 22 are in neither
    apart = bt.storms(_vix(sessions, d10=30, d33=30), sessions)
    assert _at(apart, sessions) == [(0, 20), (23, 39)]
    # 0..20 and 21..39: nothing lies between them
    touching = bt.storms(_vix(sessions, d10=30, d31=30), sessions)
    assert _at(touching, sessions) == [(0, 39)]


def test_a_session_without_a_vix_close_is_not_hot():
    sessions = _days(40)
    vix = _vix(sessions, d20=np.nan).drop(sessions[5])
    assert bt.storms(vix, sessions) == []


# ----------------------------------------------------------------------------- crashes


def _level(*v: float) -> pd.Series:
    return pd.Series(v, _days(len(v)), dtype=float)


def test_crash_runs_from_the_high_to_the_low():
    spy = _level(100, 110, 105, 99, 95, 97, 111, 108)
    # high 110 (session 1), 99 is 10% under it, low 95 (session 4), 111 is a new high
    got = bt.crashes(spy)
    assert _at(got, spy.index) == [(2, 4)]
    # the total over the stretch is low over high
    r = spy.pct_change(fill_method=None)
    assert bt.result_in(r, got[0]) == pytest.approx(95 / 110 - 1)


def test_crash_needs_ten_percent():
    assert bt.crashes(_level(100, 90.01, 100)) == []
    spy = _level(100, 90, 95)  # exactly 10%, and the high is the first close there is
    assert _at(bt.crashes(spy), spy.index) == [(1, 1)]


def test_crash_that_never_recovers_runs_to_the_lowest_close():
    spy = _level(100, 80, 85, 70, 75)
    assert _at(bt.crashes(spy), spy.index) == [(1, 3)]


def test_a_second_crash_needs_a_new_high_first():
    spy = _level(100, 85, 98, 80, 101, 90)
    # 98 is no new high, so 80 is the low of the first fall; 101 is one, so 90 starts another
    assert _at(bt.crashes(spy), spy.index) == [(1, 3), (5, 5)]


def test_the_new_high_is_the_highest_of_the_window_not_of_all_time(monkeypatch):
    monkeypatch.setattr(bt, "HIGH_SESSIONS", 5)
    spy = _level(100, 80, 82, 83, 84, 86, 77, 90)
    # at session 5 the last five closes are 80 82 83 84 86: 86 is a new high, though under 100
    # session 6: 77 is 10.5% under 86
    assert _at(bt.crashes(spy), spy.index) == [(1, 1), (6, 6)]


def test_of_two_equal_highs_the_fall_starts_at_the_later_one():
    spy = _level(100, 95, 100, 85)
    assert _at(bt.crashes(spy), spy.index) == [(3, 3)]


def test_crash_ignores_dates_without_a_close():
    spy = _level(100, np.nan, 85)
    assert [list(s) for s in bt.crashes(spy)] == [[spy.index[2]]]


# ----------------------------------------------------------------------------- months all down

SESSIONS = _dates(
    "2020-01-31",
    "2020-02-14",
    "2020-02-28",
    "2020-03-31",
    "2020-04-30",
    "2020-05-15",
)


def _three():
    spy = pd.Series([100, 105, 95, 90, 90, 80], SESSIONS, dtype=float)
    ief = pd.Series([50, 49, 49, 48, 47, 40], SESSIONS, dtype=float)
    # the dollar has its own (release) dates
    usd = pd.Series(
        [10, 12, 9, 11, 10, 9],
        _dates(
            "2020-01-27",
            "2020-02-03",
            "2020-02-24",
            "2020-03-30",
            "2020-04-27",
            "2020-05-11",
        ),
        dtype=float,
    )
    return spy, ief, usd


def test_months_in_which_all_fell():
    spy, ief, usd = _three()
    # February: 100>95, 50>49, 10>9. March: the dollar rose. April: SPY 90 to 90 is no fall.
    # May is unfinished at 15 May. January has no month before it.
    assert _at(bt.months_all_down([spy, ief, usd], SESSIONS), SESSIONS) == [(1, 2)]
    # without the dollar, February and March, each month its own stretch
    assert _at(bt.months_all_down([spy, ief], SESSIONS), SESSIONS) == [(1, 2), (3, 3)]


def test_a_month_is_finished_once_the_data_run_to_its_end():
    spy, ief, usd = _three()
    got = bt.months_all_down([spy, ief, usd], SESSIONS, through="2020-05-31")
    assert _at(got, SESSIONS) == [(1, 2), (5, 5)]


def test_a_month_without_a_value_is_left_out_with_the_one_after_it():
    spy, ief, usd = _three()
    usd = usd.drop(pd.Timestamp("2020-03-30"))
    ief.loc["2020-02-28"] = np.nan  # February keeps its earlier value, 49
    got = bt.months_all_down([spy, ief, usd], SESSIONS, through="2020-05-31")
    # no March dollar: neither March nor April can be measured
    assert _at(got, SESSIONS) == [(1, 2), (5, 5)]


# ----------------------------------------------------------------------------- the total over a stretch


def test_result_in_is_the_total_return_over_the_stretch():
    r = pd.Series([0.01, -0.02, 0.03, 0.05], _days(4))
    # 1.01 x 0.98 x 1.03 = 1.019494
    assert bt.result_in(r, r.index[:3]) == pytest.approx(0.019494)


def test_result_in_is_none_when_a_session_has_no_value():
    r = pd.Series([0.01, np.nan, 0.03], _days(3))
    assert bt.result_in(r, _days(3)) is None  # a hole
    assert bt.result_in(r, _days(5)[2:]) is None  # the series ends inside the stretch
    assert bt.result_in(r, _days(3)[:0]) is None  # no session at all
