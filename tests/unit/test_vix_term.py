"""VIX futures term structure from settles (G117): the n-th contract, the CFE calendar and the index weights."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from alpha_research.quant_data import vix_term as vt

MONTHLY = [
    "2020-01-22",
    "2020-02-19",
    "2020-03-18",
    "2020-04-15",
    "2020-05-20",
    "2020-06-17",
    "2020-07-22",
    "2020-08-19",
    "2020-09-16",
    "2020-10-21",
]


def _wide(jumps: dict[tuple[str, str], float], factor: float = 0.0) -> pd.DataFrame:
    """Settles of ten monthly contracts; a ``jump`` moves one contract on one session, ``factor`` moves them all."""
    sessions = vt.cfe_sessions("2019-12-02", "2020-10-21")
    rng = np.random.default_rng(3)
    common = np.cumprod(1 + factor * rng.normal(0, 1, len(sessions)))
    rows = []
    for j, expiry in enumerate(MONTHLY):
        level = (15 + j) * common.copy()
        for (contract, day), move in jumps.items():
            if contract == expiry:
                level[sessions >= pd.Timestamp(day)] *= 1 + move
        alive = sessions <= pd.Timestamp(expiry)
        rows.append(
            pd.DataFrame(
                {
                    "trade_date": sessions[alive],
                    "expiry": pd.Timestamp(expiry),
                    "duration_type": "M",
                    "settle": level[alive],
                }
            )
        )
    return vt.monthly_settles(pd.concat(rows), sessions)


def test_the_front_contract_is_the_next_one_on_expiry_day():
    wide = _wide({})
    front = vt.nth_contract(wide, 1)
    assert (
        front["2020-02-18"]
        == wide.at[pd.Timestamp("2020-02-18"), pd.Timestamp("2020-02-19")]
    )
    assert (
        front["2020-02-19"]
        == wide.at[pd.Timestamp("2020-02-19"), pd.Timestamp("2020-03-18")]
    )
    assert np.isnan(
        vt.nth_contract(wide, 1).iloc[-1]
    )  # no contract after the last expiry


def test_short_term_weights_count_sessions_to_the_next_roll():
    """Roll period 2020-02-18 to 2020-03-17 has 20 sessions; after 2020-02-28, 11 are left: 11/20 in March."""
    wide = _wide({("2020-03-18", "2020-03-02"): 0.10})
    short = vt.index_returns(wide, vt.SHORT_TERM)
    assert short["2020-03-02"] == pytest.approx(0.55 * 0.10)
    assert short["2020-03-03"] == pytest.approx(0.0)
    wide = _wide(
        {("2020-02-19", "2020-02-19"): 0.50}
    )  # rolled out the session before expiry
    assert vt.index_returns(wide, vt.SHORT_TERM)["2020-02-19"] == pytest.approx(0.0)
    wide = _wide({("2020-04-15", "2020-03-02"): 0.10})
    assert vt.index_returns(wide, vt.SHORT_TERM)["2020-03-02"] == pytest.approx(
        0.45 * 0.10
    )


def test_mid_term_weights_are_thirds_with_the_outer_pair_rolling():
    for expiry, weight in (
        ("2020-06-17", 11 / 20 / 3),
        ("2020-07-22", 1 / 3),
        ("2020-08-19", 1 / 3),
        ("2020-09-16", 9 / 20 / 3),
    ):
        wide = _wide({(expiry, "2020-03-02"): 0.10})
        assert vt.index_returns(wide, vt.MID_TERM)["2020-03-02"] == pytest.approx(
            weight * 0.10
        )


def test_one_common_move_gives_that_move_in_both_indices():
    wide = _wide({}, factor=0.03)
    common = wide[pd.Timestamp("2020-03-18")].pct_change(fill_method=None)
    for kind in (vt.SHORT_TERM, vt.MID_TERM):
        got = vt.index_returns(wide, kind).loc["2020-01-23":"2020-03-17"]
        np.testing.assert_allclose(
            got, common.loc["2020-01-23":"2020-03-17"], rtol=1e-12
        )


def test_a_missing_settle_gives_a_missing_return_not_a_bridge():
    wide = _wide({}, factor=0.03)
    wide.loc[pd.Timestamp("2020-03-03"), pd.Timestamp("2020-03-18")] = np.nan
    short = vt.index_returns(wide, vt.SHORT_TERM)
    assert np.isnan(short["2020-03-03"]) and np.isnan(short["2020-03-04"])
    assert np.isfinite(short["2020-03-05"])
