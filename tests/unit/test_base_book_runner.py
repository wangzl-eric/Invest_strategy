"""Base-book runner (G101, DX107) on synthetic data only: no lake read, no review run."""

from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from alpha_research.backtests.runners import base_book as bb
from alpha_research.signals.library.rates import duration_carry_rolldown

CORE = {
    "equity": ["SPY", "IWM", "EFA", "EEM", "EWJ"],
    "rates": ["SHY", "IEF", "TLT"],
    "inflation": ["TIP"],
    "credit": ["LQD", "HYG", "EMB"],
    "commodity": ["GLD", "SLV", "USO", "CPER", "DBA", "GSG"],
}
LADDER = ["IEI", "ZROZ"]
CASH = ["SGOV", "BIL"]


def _prices(n=1600, seed=7, late=("CPER", "ZROZ", "SGOV")):
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range("2012-01-02", periods=n)
    tickers = sorted({t for ts in CORE.values() for t in ts}) + LADDER + CASH
    vols = {
        t: (
            0.01
            if t in ("SHY", "BIL", "SGOV")
            else 0.06
            if t in ("IEF", "IEI", "TIP", "LQD")
            else 0.18
        )
        for t in tickers
    }
    out = {}
    for t in tickers:
        r = rng.normal(0.03 / 252, vols[t] / np.sqrt(252), n)
        if t in CASH:
            r = np.full(n, 0.01 / 252)
        out[t] = 100 * np.cumprod(1 + r)
    px = pd.DataFrame(out, index=idx)
    for t in late:  # ETFs that list later
        px.loc[px.index[: n // 4], t] = np.nan
    return px


def _macro(index, slope=1.0, seed=3):
    rng = np.random.default_rng(seed)
    level = 1.0 + np.cumsum(rng.normal(0, 0.01, len(index)))
    tenors = {"DTB3": 0.25, "DGS2": 2.0, "DGS5": 5.0, "DGS10": 10.0, "DGS30": 30.0}
    return {
        s: pd.Series(level + slope * np.log1p(m), index=index)
        for s, m in tenors.items()
    }


PARAMS = {
    "sleeves": CORE,
    "cash_instruments": CASH,
    "vol_target": 0.021,
    "gross_max": 1.5,
    "drawdown_rules": {"recover_above": -0.05, "flat_days": 21, "probation_days": 21},
}


def test_tsmom_signs_and_warmup():
    idx = pd.bdate_range("2015-01-01", periods=400)
    up = 100 * np.exp(np.linspace(0, 0.5, 400)) * (1 + 0.002 * np.sin(np.arange(400)))
    down = (
        100 * np.exp(np.linspace(0, -0.5, 400)) * (1 + 0.002 * np.cos(np.arange(400)))
    )
    px = pd.DataFrame({"UP": up, "DOWN": down}, index=idx)
    w = bb.tsmom_sleeve(px, None, ["UP", "DOWN"])
    assert w.iloc[:252].isna().all().all()  # the 12-month lookback is not defined yet
    tail = w.iloc[300:]
    assert (tail["UP"] > 0).all() and (tail["DOWN"] < 0).all()
    # each ETF at 10% ex-ante vol / live count when all three lookbacks agree
    vol = px.pct_change().ewm(com=60, min_periods=60).std() * np.sqrt(252)
    expected = 0.10 / vol["UP"].iloc[-1] / 2
    assert w["UP"].iloc[-1] == pytest.approx(expected)


def test_tsmom_uses_excess_return():
    idx = pd.bdate_range("2015-01-01", periods=300)
    px = pd.DataFrame(
        {"A": 100 * (1 + 0.02 / 252) ** np.arange(300)}, index=idx
    )  # earns 2% a year
    px["A"] *= 1 + 1e-4 * np.sin(np.arange(300))
    hi_rate = {
        "DTB3": pd.Series(5.0, index=idx)
    }  # cash earns 5%: the excess return is negative
    assert (bb.tsmom_sleeve(px, hi_rate, ["A"])["A"].iloc[260:] < 0).all()
    assert (bb.tsmom_sleeve(px, None, ["A"])["A"].iloc[260:] > 0).all()


def test_cash_earns_the_whole_yearly_rate():
    idx = pd.bdate_range("2015-01-01", periods=300)
    bills = {"DTB3": pd.Series(5.0, index=idx)}
    year = bb.cash_index(bills, idx)
    assert year.iloc[260] / year.iloc[260 - 252] - 1 == pytest.approx(
        (1 + 0.05 / 252) ** 252 - 1
    )
    # 4% a year trails bills at 5%: down against cash at every lookback
    px = pd.DataFrame({"A": 100 * (1 + 0.04 / 252) ** np.arange(300)}, index=idx)
    px["A"] *= 1 + 1e-5 * np.sin(np.arange(300))
    assert (bb.tsmom_sleeve(px, bills, ["A"])["A"].iloc[260:] < 0).all()


def test_carry_scores_match_the_recorded_signal():
    px = _prices()
    macro = _macro(px.index)
    mine = bb.duration_carry_scores(macro, px.index)
    stub = SimpleNamespace(
        macro=lambda: pd.DataFrame(macro),
        calendar=px.index,
        etf=lambda field: px,
    )
    params = {
        "knots": bb.CARRY_KNOTS,
        "etfs": bb.CARRY_ETFS,
        "per_duration": True,
        "ffill_limit": 5,
    }
    recorded = duration_carry_rolldown(stub, params)
    pd.testing.assert_frame_equal(
        mine.where(px[list(bb.CARRY_ETFS)].notna()),
        recorded[list(bb.CARRY_ETFS)],
        check_names=False,
    )


@pytest.mark.parametrize("slope,sign", [(1.0, 1), (-1.0, -1), (0.0, 0)])
def test_carry_sleeve_follows_the_curve(slope, sign):
    px = _prices(late=())
    w = bb.duration_carry_sleeve(px, _macro(px.index, slope=slope))
    last = w.iloc[-1]
    assert np.sign(last).eq(sign).all() if sign else np.allclose(last, 0.0, atol=1e-12)


def test_build_weights_contract_and_limits():
    px = _prices()
    w = bb.build_weights(px, _macro(px.index), PARAMS)
    assert list(w.columns) == list(px.columns)
    rows = w.dropna(how="all")
    assert len(rows) > 20
    risky = rows.drop(columns=CASH)
    assert (risky.abs() <= 0.25 + 1e-9).all().all()
    assert (risky.abs().sum(axis=1) <= 1.5 + 1e-9).all()
    trend = bb.tsmom_sleeve(
        px.drop(columns=CASH), _macro(px.index), sorted(risky.columns)
    )
    assert (trend < 0).any().any() and (
        trend > 0
    ).any().any()  # the trend sleeve goes both ways
    diag = w.attrs["allocator"]["diagnostics"]
    assert diag["gated"] is False
    assert set(w.attrs["allocator"]["sleeve_returns"].columns) == set(CORE) | {
        "trend",
        "carry",
    }


def test_build_weights_no_look_ahead():
    px = _prices()
    macro = _macro(px.index)
    cut = px.index[1200]
    w = bb.build_weights(px, macro, PARAMS)
    shocked = px.copy()
    shocked.loc[shocked.index > cut] *= 0.5  # the future halves
    shocked_macro = {k: v.where(v.index <= cut, v + 3.0) for k, v in macro.items()}
    w2 = bb.build_weights(shocked, shocked_macro, PARAMS)
    pd.testing.assert_frame_equal(w.loc[:cut], w2.loc[:cut])


def test_vol_target_only_tightens(caplog):
    px = _prices()
    w = bb.build_weights(px, _macro(px.index), {**PARAMS, "vol_target": 0.50})
    assert "clamped" in caplog.text
    assert w.dropna(how="all").shape[0] > 0


def test_needs_core_sleeves():
    px = _prices()
    with pytest.raises(ValueError, match="sleeves"):
        bb.build_weights(px, _macro(px.index), {"cash_instruments": CASH})
