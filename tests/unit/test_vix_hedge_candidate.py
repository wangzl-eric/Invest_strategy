# 2026-12-13: created by researcher drawdown-leaders (follow-up of the VIX hedge sandbox, for the bench of goal G134).
"""Known answers for knowledge/studies/2026-12-13_vix_hedge_sandbox/candidate.py, which the base-book bench plugs in."""

import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

STUDY = (
    Path(__file__).resolve().parents[2]
    / "knowledge/studies/2026-12-13_vix_hedge_sandbox"
)
DAYS = pd.bdate_range("2019-01-07", periods=15)  # a Monday


@pytest.fixture(scope="module")
def plug():
    spec = importlib.util.spec_from_file_location("g134", STUDY / "candidate.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def closes(inverted):
    """VIX at 22 on the sessions in ``inverted`` and 15 on the rest, VIX3M at 20, public one calendar day later."""
    vix = np.where(np.isin(np.arange(len(DAYS)), inverted), 22.0, 15.0)
    frame = pd.DataFrame({"VIXCLS": vix, "VXVCLS": 20.0}, index=DAYS)
    return frame.set_axis(DAYS + pd.Timedelta(days=1))


def test_alarm_counts_public_closes_and_only_looks_back(plug):
    seen = closes(
        [3, 4]
    )  # a Thursday and a Friday; Friday's close is public on Saturday
    on = plug.alarm(seen, DAYS)
    assert list(np.flatnonzero(on)) == [
        5,
        6,
        7,
        8,
        9,
    ]  # Monday; off after five calm closes
    for n in range(1, len(DAYS)):
        assert plug.alarm(seen.loc[: DAYS[n]], DAYS[: n + 1]).equals(on.iloc[: n + 1])


def test_the_pick_leaves_the_funds_alone_and_two_steps_sell_the_rest_once(plug):
    on = pd.Series([False, True, True, True, False, True], index=DAYS[:6])
    ratio = pd.Series([1.2, 1.02, 1.12, 1.01, 0.9, 1.05], index=on.index)
    kept = {n: plug.share_kept(on, ratio, a).tolist() for n, a in plug.ACTIONS.items()}
    assert kept[plug.PICK] == [1.0] * 6
    assert kept["half"] == kept["half_and_vixy_1pct"] == [1, 0.5, 0.5, 0.5, 1, 0.5]
    assert kept["two_steps"] == [1, 0.5, 0, 0, 1, 0.5]


def test_trades_are_at_the_next_open_and_an_open_alarm_has_no_sale(plug):
    on = pd.Series([0, 1, 1, 1, 0, 0, 1], index=DAYS[:7]).astype(bool)
    first, last = plug.hedge_trades(on, plug.ACTIONS[plug.PICK]).to_dict("records")
    days = ["alarm_close", "buy_open", "clear_close", "sell_open"]
    assert [first[k] for k in days] == [DAYS[1], DAYS[2], DAYS[4], DAYS[5]]
    assert (first["ticker"], first["size"]) == ("VIXY", 0.01)
    assert last["alarm_close"] == DAYS[6]
    assert all(pd.isna(last[k]) for k in days[1:])
    held = plug.hedge_trades(on, {"hedge": "VIXY", "size": 0.01, "hold": 2})
    assert held["sell_open"][0] == DAYS[4]
    assert plug.hedge_trades(on & False, plug.ACTIONS[plug.PICK]).empty


def test_the_saved_dates_stay_inside_the_training_years(plug):
    days = ["alarm_close", "buy_open", "clear_close", "sell_open"]
    saved = pd.read_csv(STUDY / "candidate_alarms.csv", parse_dates=days)
    assert len(saved) == 34 and saved[days].max().max() <= pd.Timestamp("2021-12-31")
    covered = saved["buy_open"] >= pd.Timestamp("2011-01-04")
    assert covered.sum() == saved["vixy_open_to_open"].notna().sum() == 24
