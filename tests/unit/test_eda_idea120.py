"""IDEA-120 (goal G317, 2026-12-28): the known answers of its plan, section 9, worked out by hand. No market data."""

import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

FILE = (
    Path(__file__).resolve().parents[2]
    / "knowledge/studies/2026-12-28_eda_market-state/market_state.py"
)


@pytest.fixture(scope="module")
def ms():
    spec = importlib.util.spec_from_file_location("market_state_g317", FILE)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _days(n):
    return pd.bdate_range("2001-01-01", periods=n)


def _noise(n, names, seed=1):
    """Uneven numbers for code checks only; nothing about a market is read from them."""
    g = np.random.default_rng(seed)
    return pd.DataFrame(g.normal(0, 0.01, (n, len(names))), _days(n), names)


def test_1_two_clocks(ms):
    m = ms.clock(pd.DataFrame({"a": [1.0, 0, 0]}, _days(3)), 15)["a"]
    assert m.round(6).tolist() == [0.045158, 0.043119, 0.041172]


def test_2_one_witness(ms):
    one = np.ones(1), np.ones((1, 1))
    assert ms.unit(15) == pytest.approx(0.151989, abs=1e-6)
    assert ms.unit(87) == pytest.approx(0.063116, abs=1e-6)
    assert ms.score(np.array([-0.30]), *one, 15) == pytest.approx(-1.9738, abs=1e-4)


def test_3_and_4_three_witnesses(ms):
    shares = np.array([[1, 0.68, 0.41], [0.68, 1, 0.34], [0.41, 0.34, 1]])
    assert ms.score(np.full(3, -0.30), np.ones(3), shares, 15) == pytest.approx(
        -2.4461, abs=1e-4
    )
    bonds = np.array([[1, 0.23, -0.21], [0.23, 1, 0.26], [-0.21, 0.26, 1]])
    z = ms.score(np.array([-0.2, -0.1, 0.3]), np.array([1.0, 1, -1]), bonds, 15)
    assert z == pytest.approx(-2.1536, abs=1e-4)


def test_5_switch(ms):
    z = pd.Series([-1.5, -1.8, -0.5, 0.0, -1.0], _days(5))
    assert ms.switch(z, 1.79).tolist() == [1, 0, 0, 1, 1]


def test_6_target(ms):
    sw = pd.DataFrame(
        {
            "shares fast": [0.0],
            "shares slow": [1.0],
            "treasuries fast": [1.0],
            "treasuries slow": [1.0],
        }
    )
    target = ms.MIX * 1.2 * ms.fractions(sw).to_numpy()[0]
    assert target == pytest.approx([0.36, 0.48])
    assert 1 - target.sum() == pytest.approx(0.16)


def test_7_one_trade(ms):
    value, w, traded = ms.one_session(
        np.array([0.60, 0.0]),
        np.array([0.30, 0.0]),
        np.array([True, False]),
        np.array([0.98, 1.0]),
        np.array([99 / 98, 1.0]),
        0.0,
    )
    assert value == pytest.approx(0.990966, abs=1e-6)
    assert traded[0] / 0.988 == pytest.approx(0.29514, abs=1e-5)


def test_7b_a_loan_costs_more_than_bills_pay(ms):
    flat = np.ones(2)
    no = np.array([False, False])
    lent, _, _ = ms.one_session(np.array([0.5, 0.0]), flat, no, flat, flat, 0.0001)
    owed, _, _ = ms.one_session(np.array([1.0, 0.5]), flat, no, flat, flat, 0.0001)
    assert lent - 1 == pytest.approx(0.5 * 0.0001)
    assert owed - 1 == pytest.approx(-0.5 * (0.0001 + 0.015 / 252))


def _still(ms, n, weights_of_spy_level):
    days = _days(n)
    level = pd.DataFrame({"SPY": weights_of_spy_level, "IEF": 1.0}, days)
    return {
        "close": level,
        "open": level.shift(1).fillna(1.0),
        "cash": pd.Series(0.0, days),
    }


@pytest.mark.parametrize("up, trades", [(1.62, 0), (1.70, 1)])
def test_8_band(ms, up, trades):
    """Target 45%: a price move that takes the weight to 57% is left alone, one to 58% is traded back in full."""
    days = _days(6)
    data = _still(ms, 6, [1, 1, 1, up, up, up])
    half = pd.DataFrame({"shares": 0.75, "treasuries": 0.0}, days)
    b = ms.book(data, half, pd.Series(1.0, days), start=days[2], end=days[5], cost=0.0)
    assert b["SPY"].iloc[1] == pytest.approx(0.45 * up / (0.45 * up + 0.55))
    assert (b["SPY"].iloc[1] - 0.45 > 0.125) == bool(trades)
    assert b["trade SPY"].iloc[1:].sum() == trades
    if trades:
        assert b["SPY"].iloc[2] == pytest.approx(0.45)


def test_9_one_asset_is_step_b(ms):
    y = _noise(400, ["a"]) / 0.01
    z = ms.state(y, {"a": 1}, 15)
    want = ms.clock(y, 15)["a"] / ms.unit(15)
    assert z.first_valid_index() == y.index[120]  # the session after the 120th reading
    pd.testing.assert_series_equal(z.iloc[120:], want.iloc[120:], check_names=False)


@pytest.mark.parametrize("half_life", [15, 87])
def test_10_equal_trust_kalman_filter_is_the_average(ms, half_life):
    k, r = ms.gain(half_life), 0.4767
    noise = np.full((3, 3), r) + (1 - r) * np.eye(3)
    ones = np.ones(3)
    v = noise.sum() / 9  # noise variance of the plain average
    q, p = v * k * k / (1 - k), 1.0
    for _ in range(20000):
        ahead = p + q
        weights = ahead * ones @ np.linalg.inv(ahead * np.outer(ones, ones) + noise)
        p = (1 - weights.sum()) * ahead
    assert weights == pytest.approx(np.full(3, k / 3), rel=1e-6)


def test_11_later_days_change_nothing_before(ms):
    names = ["SPY", "IEF", "HYG", "GSG", "GLD"]
    ret = _noise(700, names)
    ret.loc[: ret.index[200], "HYG"] = np.nan
    cash = pd.Series(0.0001, ret.index)
    full = ms.switches(ms.readings(ret, cash), many=True)
    lever = ms.size(ret)
    for cut in (450, 611):
        part = ret.iloc[:cut]
        got = ms.switches(ms.readings(part, cash.iloc[:cut]), many=True)
        pd.testing.assert_frame_equal(got, full.iloc[:cut])
        pd.testing.assert_series_equal(ms.size(part), lever.iloc[:cut])


def test_12_no_early_and_no_late_row(ms):
    with pytest.raises(ValueError):
        ms.load(start="1992-12-31")
    with pytest.raises(ValueError):
        ms.load(end="2025-10-01")


def test_month_ends(ms):
    """May 2021 ends on Friday the 28th: Monday the 31st is a holiday. A table cut on the 27th does not know an end."""
    days = pd.bdate_range("2021-04-28", "2021-05-28")
    assert [str(d.date()) for d in days[ms.month_ends(days)]] == [
        "2021-04-30",
        "2021-05-28",
    ]
    assert not ms.month_ends(days[:-1])[-1]


def test_month_end_trades_in_full(ms):
    """45% drifts to 57%, inside the band; it is set back only at the open after the month's last close."""
    days = pd.bdate_range(
        "2001-01-26", periods=6
    )  # the month's last close is the fourth day
    level = pd.DataFrame({"SPY": [1, 1, 1.62, 1.62, 1.62, 1.62], "IEF": 1.0}, days)
    data = {
        "close": level,
        "open": level.shift(1).fillna(1.0),
        "cash": pd.Series(0.0, days),
    }
    f = pd.DataFrame({"shares": 0.75, "treasuries": 0.0}, days)
    b = ms.book(data, f, pd.Series(1.0, days), start=days[1], end=days[5], cost=0.0)
    assert b["trade SPY"].tolist() == [True, False, False, True, False]
    assert b["SPY"].iloc[2] == pytest.approx(0.45 * 1.62 / (0.45 * 1.62 + 0.55))
    assert b["SPY"].iloc[3] == pytest.approx(0.45)


def test_two_mixes(ms):
    days = _days(4)
    f = pd.DataFrame({"shares": [1, 0.5, 0, 1.0], "treasuries": [1, 1, 0.5, 0.5]}, days)
    storm = pd.DataFrame({"shares": [0.0, 1, 1, 0], "treasuries": [1.0, 0, 0, 0]}, days)
    inside = np.array([False, True, True, True])
    assert ms.fixed_mix(f, inside).iloc[0].tolist() == pytest.approx([0.5, 2 / 3])
    mix = ms.noise_mix(f, storm, inside)
    assert mix["shares"].tolist() == [1.0, 0.25, 0.25, 1.0]
    assert mix["treasuries"].iloc[1:].tolist() == pytest.approx([2 / 3] * 3)


def test_noisy_is_above_its_own_median(ms):
    ret = _noise(400, ["SPY", "IEF"])
    ret.loc[ret.index[300] :, "SPY"] *= 5
    storm = ms.noisy(ret)
    assert storm["shares"].iloc[310:350].eq(1).all()
    assert storm["shares"].first_valid_index() == ret.index[36 + 120 - 2]
