"""G252: the small pieces of the Treasuries exploration that decide what the page says."""

import importlib.util
import sys
from pathlib import Path

import pandas as pd

PATH = Path("knowledge/studies/2026-12-22_exploration_treasuries/exploration.py")


def load():
    spec = importlib.util.spec_from_file_location("g252_exploration", PATH)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["g252_exploration"] = mod
    spec.loader.exec_module(mod)
    return mod


def test_an_inversion_needs_three_months_in_a_row():
    m = load()
    idx = pd.period_range("2000-01", periods=12, freq="M")
    s = pd.Series([1, -1, -1, 1, -1, -1, -1, 1, 1, 1, -1, 1], index=idx, dtype=float)
    out = m.spells(s)
    assert len(out) == 1  # only the run of three counts
    assert str(out[0]["start"]) == "2000-05" and out[0]["months"] == 3
    assert str(out[0]["resteepen"]) == "2000-08"


def test_a_policy_date_is_checked_by_medians_not_by_two_spot_values():
    m = load()
    days = pd.bdate_range("2000-12-15", "2001-01-31")
    dff = pd.Series(6.5, index=days)
    dff[dff.index >= "2001-01-03"] = 6.0  # the cut
    dff[dff.index == "2000-12-29"] = 5.5  # a year-end dip must not read as a rise
    assert round(m.dff_move_bp(dff, "2001-01-03"), 1) == -50.0
    assert m.dff_move_bp(dff, "2001-01-03") <= -15


def test_a_window_is_cut_out_of_both_ends():
    m = load()
    idx = pd.bdate_range("2020-01-01", "2020-06-30")
    df = pd.DataFrame({"a": range(len(idx))}, index=idx)
    out = m.without(df, m.COVID)
    assert (
        out.index.min() == idx.min()
        and not ((out.index >= m.COVID[0]) & (out.index <= m.COVID[1])).any()
    )
