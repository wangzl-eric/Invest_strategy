"""The parameter-sensitivity read (G183). Made-up prices and returns here only check code against known answers (DX156)."""

from __future__ import annotations

import json

import numpy as np
import pandas as pd
import pytest

from alpha_research.backtests.strategies.manifest import StrategyManifest
from alpha_research.review import param_read as M
from alpha_research.review import pipeline as P
from alpha_research.signals.library import trend

pytestmark = pytest.mark.unit

PARAMS = {
    "sleeves": {"eq": ["E1", "E2"]},
    "window": 63,
    "cap": 2.0,
    "floor": -0.05,
    "legs": 0,
    "on": True,
    "gate": {"signals": [{"signal": "ewmac_multi", "params": {"speeds": [8, 16]}}]},
}
SPEEDS = "gate.signals.0.params.speeds"


def test_every_number_is_found_and_the_rest_is_listed():
    moved, left = M.tunables(PARAMS)
    assert moved == {"window": 63, "cap": 2.0, "floor": -0.05, SPEEDS: [8, 16]}
    assert left == ["sleeves.eq", "legs", "on", "gate.signals.0.signal"] or set(
        left
    ) == {"sleeves.eq.0", "sleeves.eq.1", "legs", "on", "gate.signals.0.signal"}


def test_a_move_changes_only_its_numbers_and_never_the_original():
    out = M.move(PARAMS, ["window", SPEEDS], 0.5)
    assert out["window"] == 32 and isinstance(out["window"], int)
    assert out["gate"]["signals"][0]["params"]["speeds"] == [4, 8]
    assert out["cap"] == 2.0 and PARAMS["window"] == 63
    assert PARAMS["gate"]["signals"][0]["params"]["speeds"] == [8, 16]
    assert M._scaled(1, 0.5) == 1 and M._scaled(-4, 0.5) == -2  # a count never hits 0


def test_groups_join_paths_and_refuse_unknown_ones():
    g = M.groups_of(PARAMS, {"trend": [SPEEDS, "window"]})
    assert g == {"cap": ["cap"], "floor": ["floor"], "trend": [SPEEDS, "window"]}
    with pytest.raises(ValueError, match="unknown"):
        M.groups_of(PARAMS, {"trend": ["nope"]})


# ---- the trend code is as it was ----------------------------------------------------------------


def test_unprinted_speeds_work_inside_the_block_only():
    px = pd.DataFrame({"A": 100 + np.arange(400.0) % 37}, index=pd.bdate_range("2015-01-01", periods=400))  # fmt: skip
    tables = trend.EWMAC_SCALARS, trend.BREAKOUT_SCALARS
    before = trend.ewmac(px, 8), trend.breakout(px, 20)
    with M.any_speed():
        pd.testing.assert_frame_equal(trend.ewmac(px, 8), before[0])
        pd.testing.assert_frame_equal(trend.breakout(px, 20), before[1])
        assert 5.3 < trend.EWMAC_SCALARS[24] < 7.5
        assert trend.ewmac(px, 10).notna().any().all()
    assert (trend.EWMAC_SCALARS, trend.BREAKOUT_SCALARS) == tables
    assert trend.EWMAC_SCALARS is tables[0] and trend.BREAKOUT_SCALARS is tables[1]
    with pytest.raises(KeyError):  # the recorded code still refuses them
        trend.ewmac(px, 10)
    with pytest.raises(ZeroDivisionError), M.any_speed():
        1 / 0
    assert trend.EWMAC_SCALARS is tables[0]  # put back after an error too


# ---- the arithmetic, on series with a known answer ----------------------------------------------


def _flip(level: float, days: pd.DatetimeIndex, swing: float = 0.01) -> np.ndarray:
    """level + swing, level - swing, ...: mean ``level``, so the Sharpe ratio is known."""
    return level + swing * np.where(np.arange(len(days)) % 2 == 0, 1.0, -1.0)


DAYS = pd.bdate_range("2006-01-02", "2021-12-31")
DAYS = DAYS[: len(DAYS) // 4 * 4]  # both halves hold whole pairs


def _known(level: float, n: int) -> float:
    return level / (0.01 * np.sqrt(n / (n - 1))) * np.sqrt(252)


def _table(**levels: float) -> pd.DataFrame:
    return pd.DataFrame({k: _flip(v, DAYS) for k, v in levels.items()}, index=DAYS)


def _read(levels: dict, refused=None) -> dict:
    r = _table(**{"x1": 0.0005, **levels})
    knobs = {"w": {s: f"w x{s:g}" for s in M.SCALES if f"w x{s:g}" in r}}
    market = pd.Series(np.tile([0.01, 0.01, -0.01, -0.01], len(DAYS))[: len(DAYS)], DAYS)  # fmt: skip
    return M.read(r, market, knobs, refused)


def test_sharpe_kept_share_and_standard_error():
    out = _read({"w x0.5": 0.0003, "w x2": 0.0004})
    assert out["chosen"]["whole"] == pytest.approx(_known(0.0005, len(DAYS)))
    moved = out["knobs"]["w"]["whole"]["moved"]
    assert moved["0.5"]["kept"] == pytest.approx(0.6)
    assert out["knobs"]["w"]["whole"]["worst"] == "0.5"
    assert moved["0.5"]["se"] == pytest.approx(0.0, abs=1e-6)  # correlation is 1
    assert out["flag"]["state"] == "not lit"
    assert out["knobs"]["w"]["first half"]["moved"]["2"]["kept"] == pytest.approx(0.8)


def test_standard_error_uses_the_correlation():
    a = pd.Series(np.tile([0.01, 0.01, -0.01, -0.01], 252), pd.bdate_range("2010-01-01", periods=1008))  # fmt: skip
    b = pd.Series(np.tile([0.01, -0.01, 0.01, -0.01], 252), a.index)  # correlation 0
    t = M._knob_table(pd.DataFrame({"x1": a + 1e-4, "c": b}), {2.0: "c"}, a)
    assert t["moved"]["2"]["se"] == pytest.approx(np.sqrt(2 / 4))  # 4 years


@pytest.mark.parametrize(
    "levels, refused, state, by",
    [
        ({"w x0.5": 0.00024}, None, "lit", ["w"]),  # keeps 48%
        ({"w x0.5": 0.00026}, None, "not lit", []),  # keeps 52%
        ({"w x2": -0.0001}, None, "lit", ["w"]),  # changes sign
        ({"w x0.8": 0.0005}, {"w x2": "ValueError"}, "incomplete", ["w x2"]),
        ({"w x0.5": 0.0001}, {"w x2": "ValueError"}, "lit", ["w"]),
        ({"x1": 0.0001, "w x2": -0.0001}, None, "not readable", []),
    ],
)
def test_the_one_flag(levels, refused, state, by):
    flag = _read(levels, refused)["flag"]
    assert (flag["state"], flag["by"]) == (state, by)


def test_own_part_takes_the_basket_out():
    basket = pd.Series(np.tile([0.012, 0.012, -0.01, -0.01], 252), pd.bdate_range("2010-01-01", periods=1008))  # fmt: skip
    extra = pd.Series(np.tile([0.003, -0.001, 0.003, -0.001], 252), basket.index)
    got = M.own_part(0.8 * basket + extra, basket)
    assert got["beta"] == pytest.approx(0.8)
    assert got["ratio"] == pytest.approx(float(M.sharpe(extra)))
    assert abs(M.own_part(0.8 * basket + 1e-9 * extra, basket)["beta"] - 0.8) < 1e-6


def test_choose_then_score_uses_only_earlier_years():
    r = _table(x1=0.0005, a=0.0004, b=0.0003)
    r.loc[
        "2016":, "a"
    ] += 0.0004  # a is best from 2016 on: to 2018 not yet visible as the winner
    r.loc["2019":, "b"] -= 0.002
    folds = M.choose_then_score(r)
    assert [f["choose_on"][1][:4] for f in folds] == ["2009", "2012", "2015", "2018"]
    assert [f["score_on"][0][:4] for f in folds] == ["2010", "2013", "2016", "2019"]
    assert folds[2]["winner"] == "x1" and folds[2]["winner_place_out"] == 2
    for f in folds:  # nothing after the choice enters the choice
        cut = r.copy()
        cut.loc[cut.index > f["choose_on"][1]] *= -3
        same = [g for g in M.choose_then_score(cut) if g["choose_on"] == f["choose_on"]]
        assert same[0]["winner"] == f["winner"]
    late = M.choose_then_score(r.loc["2012-07-02":])  # 3.5 years to 2015
    assert [f["choose_on"][1][:4] for f in late] == ["2015", "2018"]


def test_cscv_knows_a_setting_that_always_wins_and_one_that_cannot_last():
    steady = _table(x1=0.0005, a=0.0004, b=0.0003)
    out = M.cscv(steady)
    assert out == {"halves": 70, "share_below_middle": 0.0, "median_place": 0.75}
    blocks = np.array_split(np.arange(len(DAYS)), 8)
    lucky = {}  # setting j earns in block j only and pays for it in the others
    for j, b in enumerate(blocks):
        x = _flip(-0.0005, DAYS)
        x[b] += 0.004
        lucky[f"s{j}"] = x
    assert M.cscv(pd.DataFrame(lucky, index=DAYS))["share_below_middle"] == 1.0


def test_the_same_book_counts_once():
    out = _read({"w x0.5": 0.0005, "w x2": 0.0004})
    assert (out["settings"], out["different_settings"]) == (3, 2)
    assert out["dsr"]["n"] == 2


# ---- one book from end to end, offline ----------------------------------------------------------

UNIVERSE = ["E1", "E2", "B1", "B2", "C1", "CASH"]


def _prices(tickers, start, end):
    rng = np.random.default_rng(7)
    idx = pd.bdate_range("2017-01-02", periods=1200)
    px = pd.DataFrame({t: 100.0 * np.cumprod(1 + rng.normal(0.0003, 0.008, len(idx))) for t in tickers}, index=idx)  # fmt: skip
    px.attrs = {"open": px.shift(1).bfill()}
    return px


def _macro(ids, start, end, index):
    return {i: pd.Series(1.0, index=index) for i in ids}


def _manifest(tmp_path) -> str:
    """An allocator book with a trend gate, the shape of ``rp_trend_book_v1``."""
    trend_gate = {
        "signals": [
            {"signal": "ewmac_multi", "params": {"speeds": [8, 16], "vol_span": 36}},
            {"signal": "breakout_multi", "params": {"lookbacks": [20, 40]}},
        ],
        "cap": 2.0,
    }
    m = StrategyManifest.model_validate(
        {
            "strategy_id": "param_read_test",
            "name": "Param read test",
            "track": "etf_rotation",
            "universe": UNIVERSE,
            "entrypoint": "alpha_research.backtests.runners.allocator_book:build_weights",
            "params": {
                "sleeves": {"eq": ["E1", "E2"], "bd": ["B1", "B2"], "cm": ["C1"]},
                "cash_instruments": ["CASH"],
                "max_weight": 0.25,
                "gate": trend_gate,
            },
            "rebalance": {"frequency": "monthly", "execution_convention": "t+1_open"},
            "benchmark": "E1",
            "n_trials": 1,
            "backtest_start": "2017-01-01",
            "description": "synthetic",
        }
    )
    path = tmp_path / "manifest.yaml"
    path.write_text(m.to_yaml())
    return str(path)


TOGETHER = {"trend": [SPEEDS, "gate.signals.1.params.lookbacks"]}


def test_one_book_end_to_end(tmp_path):
    path = _manifest(tmp_path)
    kw = dict(
        together=TOGETHER, workers=1, price_loader=_prices, macro_loader=_macro
    )  # fmt: skip
    out, daily = M.run(path, **kw)
    assert set(out["knobs"]) == {
        "max_weight",
        "gate.cap",
        "gate.signals.0.params.vol_span",
        "trend",
    }
    assert out["settings"] == 17 and not out["refused"]
    assert out["weights_check"] is None
    assert out["values"]["trend"]["2"] == [[16, 32], [40, 80]]
    assert "rebalance" not in out["knobs"]
    assert daily.index.max() <= pd.Timestamp(M.TRAIN_END)
    json.dumps(out)  # plain numbers only

    # the chosen setting is the review's own book, weight for weight
    from alpha_research.backtests.strategies.manifest import load_manifest
    from alpha_research.review.engine import run_weights_backtest

    m = load_manifest(path)
    px = _prices(UNIVERSE, None, None)
    px.attrs = {}
    direct, uni, _ = P.review_weights(m, px, None)
    rec = tmp_path / "rec1"
    rec.mkdir()
    held = run_weights_backtest(direct, uni, shift_bars=1).weights
    held.rename_axis("date").reset_index().to_parquet(rec / "weights.parquet")
    again, _ = M.run(path, recorded=rec, **kw)
    assert again["weights_check"]["largest_difference"] == 0.0
    assert again["knobs"] == out["knobs"]

    held.iloc[-5:, 0] += 0.01  # a recorded book that does not come back stops the read
    held.rename_axis("date").reset_index().to_parquet(rec / "weights.parquet")
    with pytest.raises(SystemExit, match="not reproduced"):
        M.run(path, recorded=rec, **kw)


def test_a_setting_that_cannot_run_is_shown(tmp_path, monkeypatch):
    real = M._weigh
    monkeypatch.setattr(
        M, "_weigh", lambda t: (t[0], None, "ValueError: no") if t[0] == "trend x2" else real(t)
    )  # fmt: skip
    out, _ = M.run(_manifest(tmp_path), together=TOGETHER, workers=1, price_loader=_prices, macro_loader=_macro)  # fmt: skip
    assert out["refused"] == {"trend x2": "ValueError: no"}
    assert "2" not in out["knobs"]["trend"]["whole"]["moved"]
    assert "refused" in M.summary(out)


def test_years_after_training_are_refused(tmp_path):
    with pytest.raises(ValueError, match="training years only"):
        M.run(_manifest(tmp_path), end="2022-01-31")

    def late(tickers, start, end):
        px = _prices(tickers, start, end)
        px.index = pd.bdate_range("2020-01-01", periods=len(px))
        px.attrs = {}
        px.attrs = {"open": px.shift(1).bfill()}
        return px

    _, daily = M.run(_manifest(tmp_path), together=TOGETHER, workers=1, price_loader=late, macro_loader=_macro)  # fmt: skip
    assert daily.index.max() <= pd.Timestamp(
        M.TRAIN_END
    )  # cut whatever the loader returns


def test_nothing_in_the_review_reads_it():
    """Shown only: no module of the repo imports the tool."""
    from pathlib import Path

    root = Path(M.__file__).resolve().parents[2]
    users = [
        p
        for d in ("alpha_research", "core", "dashboard")
        for p in (root / d).rglob("*.py")
        if p != Path(M.__file__) and "param_read" in p.read_text(encoding="utf-8")
    ]
    assert users == []


def test_an_empty_series_needs_a_recorded_book_that_comes_back(tmp_path):
    m = _manifest(tmp_path)
    text = open(m).read().replace("data_requirements: []", "data_requirements:\n- {id: GONE, kind: macro}")  # fmt: skip
    assert "GONE" in text
    open(m, "w").write(text)

    def macro(ids, start, end, index):
        return {i: s for i, s in _macro(ids, start, end, index).items() if i != "GONE"}

    kw = dict(together=TOGETHER, workers=1, price_loader=_prices, macro_loader=macro)
    with pytest.raises(RuntimeError, match="GONE"):
        M.run(m, **kw)
    rec = tmp_path / "rec1"
    rec.mkdir()
    from alpha_research.backtests.strategies.manifest import load_manifest
    from alpha_research.review.engine import run_weights_backtest

    px = _prices(UNIVERSE, None, None)
    px.attrs = {}
    w, uni, _ = P.review_weights(load_manifest(m), px, None)
    held = run_weights_backtest(w, uni, shift_bars=1).weights
    held.rename_axis("date").reset_index().to_parquet(rec / "weights.parquet")
    out, _ = M.run(m, recorded=rec, **kw)
    assert out["no_data_in_these_years"] == ["GONE"]
    with pytest.raises(RuntimeError, match="no data"):  # cash is never optional
        M.run(m, recorded=rec, **{**kw, "macro_loader": lambda *a: {}})


def test_what_no_strategy_keeps_is_said_beside_the_flag():
    r = _table(**{"x1": 0.0005, "w x2": 0.0004})
    base = {"strategy_id": "t", "weights_check": {}, "no_data_in_these_years": []}
    knobs = {"w": {2.0: "w x2"}}
    for level, words in ((0.0004, "says nothing"), (0.0001, "can be read")):
        basket = pd.Series(_flip(level, DAYS, -0.01), DAYS)
        out = M.read(r, basket, knobs)
        assert out["no_strategy_keeps"] == pytest.approx(level / 0.0005)
        assert out["flag"]["state"] == "not lit"  # the flag itself does not change
        assert words in M.summary({**base, **out})
