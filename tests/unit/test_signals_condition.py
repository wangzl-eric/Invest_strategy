"""WP-2.2c: conditional screen — gate rules, truncation invariance of the gated output,
multiplicity counting in Y's family, vol matching, pre-registration."""

import numpy as np
import pandas as pd
import pytest
import yaml

from alpha_research.signals.condition import (
    ConditionSpec,
    GateRule,
    MissingData,
    SpecNotCommitted,
    book_metrics,
    book_weights,
    committed,
    condition,
    gate_frame,
    gate_from,
    gated_scores,
    load_condition_spec,
    vol_match,
)
from alpha_research.signals.ledger import RecordedPass, SignalLedger
from alpha_research.signals.registry import compute_scores
from alpha_research.signals.screen import screen
from alpha_research.signals.spec import SignalManifest
from tests.unit.signal_fixtures import TICKERS, cleared, market, regime_market

pytestmark = pytest.mark.unit

CLOCK = "2013-12-31"
FIX = "tests.unit.signal_fixtures"


def _y(**over):
    return {
        "signal_id": "regime_y",
        "family": "test_family",
        "scope": "cross_sectional",
        "primary_horizon": 21,
        "rebalance_days": 5,
        "signal_fn": f"{FIX}:curve_field",
        "inputs": [{"kind": "etf_bars", "ids": TICKERS}],
        "target_universe": TICKERS,
        **over,
    }


def _x(**rule):
    return {
        "signals": [{"signal": f"{FIX}:curve_field", "params": {"field": "slope"}}],
        "combine": "raw",
        "rule": {
            "type": "threshold",
            "level": 0.5,
            "when_true": 1.0,
            "when_false": 0.0,
            **rule,
        },
    }


def _write_spec(tmp_path, y=None, x=None, **over):
    ypath = tmp_path / "signal.yaml"
    ypath.write_text(yaml.safe_dump(y or _y()))
    spec = {
        "condition_id": "cond_regime_gate",
        "base": {"kind": "signal", "manifest": str(ypath)},
        "conditioner": x or _x(),
        "primary_metric": "delta_ic",
        **over,
    }
    path = tmp_path / "condition.yaml"
    path.write_text(yaml.safe_dump(spec))
    return path


@pytest.fixture
def ledger(test_db):
    return SignalLedger(session=test_db)


def _run(path, ledger, tmp_path, bundle=None, **kw):
    return condition(
        path,
        clock=CLOCK,
        ledger=ledger,
        root=tmp_path / "runs",
        bundle=bundle if bundle is not None else regime_market(),
        require_commit=False,
        precheck=kw.pop("precheck", None) or cleared(path),
        **kw,
    )


# --------------------------------------------------------------------- rules


def test_gate_rules():
    x = pd.DataFrame({"A": [-1.0, 0.5, 1.0, 3.0, np.nan]})
    scale = gate_from(x, GateRule(type="scale", cap=2.0))
    assert scale["A"].tolist()[:4] == [0.0, 0.25, 0.5, 1.0] and np.isnan(scale["A"][4])
    thr = gate_from(x, GateRule(type="threshold", level=1.10))
    assert thr["A"].tolist()[:4] == [1.0, 1.0, 1.0, 0.0] and np.isnan(thr["A"][4])
    below = gate_from(x, GateRule(type="threshold", level=0.0, direction="below"))
    assert below["A"].tolist()[:4] == [0.0, 1.0, 1.0, 1.0]
    with pytest.raises(ValueError):
        GateRule(type="threshold")
    with pytest.raises(ValueError):
        GateRule(type="scale", floor=1.0, cap=1.0)


def test_spec_validation_and_hash(tmp_path):
    path = _write_spec(tmp_path)
    raw = yaml.safe_load(path.read_text())
    spec = ConditionSpec.model_validate(raw)
    assert spec.family == "test_family"  # Y's family, not X's
    with pytest.raises(ValueError, match="cond_"):
        ConditionSpec.model_validate({**raw, "condition_id": "regime_gate"})
    with pytest.raises(ValueError, match="primary_metric"):
        ConditionSpec.model_validate({**raw, "primary_metric": "sharpe"})
    renamed = ConditionSpec.model_validate(
        {**raw, "description": "prose", "author": "x"}
    )
    assert renamed.spec_hash() == spec.spec_hash()
    moved = ConditionSpec.model_validate({**raw, "conditioner": _x(level=0.4)})
    assert moved.spec_hash() != spec.spec_hash()


# ------------------------------------------------------- truncation invariance


def test_gated_signal_output_is_truncation_invariant(tmp_path):
    spec = ConditionSpec.model_validate(
        yaml.safe_load(_write_spec(tmp_path).read_text())
    )
    manifest = spec.base_manifest()
    full = regime_market()

    def gated(bundle):
        y = compute_scores(manifest, bundle)
        g = gate_frame(spec.conditioner, bundle, TICKERS)
        return gated_scores(y, g)["gated"]

    whole = gated(full)
    for cut in (full.calendar[400], full.calendar[900]):
        trunc = gated(full.truncate(cut))
        common = trunc.index
        assert trunc.notna().sum().sum() > 0
        pd.testing.assert_frame_equal(whole.loc[common], trunc, check_freq=False)


def _book_spec(**construct):
    return ConditionSpec.model_validate(
        {
            "condition_id": "cond_trend_book",
            "base": {
                "kind": "book",
                "family": "test_book",
                "universe": TICKERS[:4],
                "construct": {
                    "method": "risk_parity",
                    "vol_target": 0.10,
                    "asset_classes": {t: t for t in TICKERS[:4]},
                    "max_weight": 0.5,
                    **construct,
                },
                "crisis_benchmark": {"AAA": 0.6, "BBB": 0.4},
            },
            "conditioner": {
                "signals": [
                    {"signal": "ewmac_multi", "params": {"speeds": [8, 16]}},
                    {"signal": "breakout_multi", "params": {"lookbacks": [20, 40]}},
                ],
                "rule": {"type": "scale", "cap": 2.0},
            },
            "primary_metric": "crisis_month_mean",
        }
    )


def test_gated_book_weights_are_truncation_invariant():
    spec, full = _book_spec(), market()
    whole = book_weights(spec, full)
    assert whole["gated"].dropna(how="all").shape[0] > 10
    # the gate only ever removes risk
    risky = TICKERS[:4]
    both = whole["gated"].dropna(how="all").index
    assert (
        whole["gated"].loc[both, risky].sum(axis=1)
        <= whole["ungated"].loc[both, risky].sum(axis=1) + 1e-12
    ).all()
    for cut in (full.calendar[900], full.calendar[1300]):
        trunc = book_weights(spec, full.truncate(cut))
        for name in ("ungated", "gated"):
            a = whole[name].loc[trunc[name].index].dropna(how="all")
            b = trunc[name].dropna(how="all")
            # as in the composite runner's own test: the truncated run may add one row
            # at the cut (the partial month's last day) — a calendar artefact, not data
            b = b.loc[b.index.isin(a.index) | (b.index < b.index.max())]
            assert len(b) > 0
            pd.testing.assert_frame_equal(a, b, check_freq=False)


# --------------------------------------------------------------- multiplicity


def test_condition_is_one_trial_in_y_family(ledger, tmp_path):
    path = _write_spec(tmp_path)
    y = SignalManifest.model_validate(_y())
    screen(
        y,
        clock=CLOCK,
        ledger=ledger,
        root=tmp_path / "runs",
        bundle=regime_market(),
        precheck=cleared(y),
    )
    assert ledger.bh_adjust("test_family", "probe", 0.5)["n_ledger_specs"] == 2

    out = _run(path, ledger, tmp_path)
    assert out["family"] == "test_family" and out["mode"] == "conditional"
    assert out["fdr"]["n_family_specs"] == 2  # Y's own screen + this condition
    rows = ledger.family_summary("test_family")
    cond = rows[rows["signal_id"] == "cond_regime_gate"]
    assert len(cond) == 1 and cond.iloc[0]["spec_hash"] == out["spec_hash"]

    # the gate removes exactly the wrong-signed months: a real, positive delta IC
    assert (
        out["primary"]["delta"] > 0
        and out["primary"]["ic_gated"] > out["primary"]["ic_ungated"]
    )
    assert out["verdict"] == "PASS", out["checks"]

    # DX52: a recorded PASS is never tested again as a trial, whatever the clock
    saved = (tmp_path / "runs" / "cond_regime_gate" / out["spec_hash"]).joinpath(
        "condition_eval.json"
    )
    before = saved.read_bytes()
    for clock in (CLOCK, "2013-06-28"):
        with pytest.raises(RecordedPass, match="clock-rerun"):
            condition(
                path,
                clock=clock,
                ledger=ledger,
                root=tmp_path / "runs",
                bundle=regime_market(),
                require_commit=False,
                precheck=cleared(path),
            )
    assert saved.read_bytes() == before
    assert len(ledger.family_summary("test_family")) == 2  # Y's screen + one condition
    assert (
        ledger.bh_adjust("test_family", "probe", 0.5)["n_ledger_specs"] == 3
    )  # + probe
    # n_trials is outside the spec hash: the same spec, so only a dry run shows the padding
    padded = _run(
        _write_spec(tmp_path, n_trials=12), ledger, tmp_path / "dry", record=False
    )
    assert padded["fdr"]["n_family_specs"] == 12


def test_inverted_gate_fails_and_dry_run_is_provisional(ledger, tmp_path):
    bad = _write_spec(tmp_path, x=_x(when_true=0.0, when_false=1.0))
    out = _run(bad, ledger, tmp_path)
    assert out["primary"]["delta"] < 0 and out["verdict"] == "FAIL"
    dry = _run(bad, ledger, tmp_path, record=False)
    assert dry["verdict"] == "PROVISIONAL" and not dry["ledger"]["recorded"]
    # a failed spec recorded again is the same trial, not a new one (the PASS rule of
    # DX52 does not cover it)
    assert _run(bad, ledger, tmp_path)["ledger"]["recorded"]
    assert len(ledger.family_summary("test_family")) == 2
    assert ledger.bh_adjust("test_family", "probe", 0.5)["n_ledger_specs"] == 2
    v = (
        tmp_path / "runs" / "cond_regime_gate" / out["spec_hash"] / "verdict.md"
    ).read_text()
    # DX93: the raw-Sharpe line opens the verdict; a signal base has no book to price
    assert "(DX93)" in v.splitlines()[2] and "reads IC, not a book" in v.splitlines()[2]


def test_embargo_and_missing_inputs(ledger, tmp_path):
    path = _write_spec(tmp_path)
    with pytest.raises(ValueError, match="embargo"):
        condition(
            path,
            clock="2099-01-01",
            ledger=ledger,
            require_commit=False,
            precheck=cleared(path),
        )
    gap = _write_spec(
        tmp_path, x={**_x(), "inputs": [{"kind": "fred", "ids": ["VXVCLS"]}]}
    )
    with pytest.raises(MissingData, match="VXVCLS"):
        _run(gap, ledger, tmp_path)


def test_a_base_signal_trading_a_name_without_prices_spends_no_trial(ledger, tmp_path):
    """G184: UVXY is traded and no declared input names it, so only the price check sees it."""
    path = _write_spec(tmp_path, y=_y(target_universe=TICKERS + ["UVXY"]))
    with pytest.raises(MissingData, match=r"no prices for \['UVXY'\]"):
        _run(path, ledger, tmp_path)
    assert ledger.latest(load_condition_spec(path).spec_hash()) is None


def test_recorded_run_requires_a_committed_spec(ledger, tmp_path):
    path = _write_spec(tmp_path)
    with pytest.raises(SpecNotCommitted):
        condition(
            path,
            clock=CLOCK,
            ledger=ledger,
            bundle=regime_market(),
            precheck=cleared(path),
        )
    info = committed("alpha_research/signals/spec.py")
    assert len(info["commit"]) == 40 and len(info["file_sha256"]) == 64


# --------------------------------------------------------------- vol matching


def test_vol_match_delevers_the_riskier_book():
    rng = np.random.default_rng(1)
    idx = pd.bdate_range("2010-01-01", periods=500)
    a = pd.Series(rng.normal(0.0004, 0.02, 500), idx)
    b = pd.Series(rng.normal(0.0002, 0.01, 500), idx)
    rf = pd.Series(0.0001, idx)
    vm = vol_match(a, b, rf)
    assert vm["scaled"] == "a" and vm["k"] == pytest.approx(b.std() / a.std())
    assert vm["a"].std() == pytest.approx(vm["b"].std())


def test_a_cash_cut_is_no_improvement_at_matched_vol():
    """The Track A lesson: a gate that only parks half the book in cash looks good raw
    (smaller crisis losses and drawdown) and is worth nothing at matched vol."""
    rng = np.random.default_rng(4)
    idx = pd.bdate_range("2005-01-03", periods=2520)
    bench = pd.Series(rng.normal(0.0003, 0.01, len(idx)), idx)
    rf = pd.Series(0.00008, idx)
    ungated = 0.8 * bench + rng.normal(0, 0.003, len(idx))
    gated = 0.5 * ungated + 0.5 * rf  # pure de-levering into cash
    out = book_metrics(
        ungated,
        gated,
        rf,
        bench,
        crisis_quantile=0.10,
        primary_metric="crisis_month_mean",
    )
    cm = out["crisis_months"]
    assert cm["mean_raw"]["gated"] > cm["mean_raw"]["ungated"]
    assert out["raw"]["gated"]["max_drawdown"] > out["raw"]["ungated"]["max_drawdown"]
    assert out["vol_match"]["de_levered"] == "ungated"
    assert out["primary"]["delta"] == pytest.approx(0.0, abs=1e-9)
    assert out["vol_matched"]["gated"]["max_drawdown"] == pytest.approx(
        out["vol_matched"]["ungated"]["max_drawdown"], abs=1e-9
    )
    sharpe = book_metrics(
        ungated, gated, rf, bench, crisis_quantile=0.1, primary_metric="sharpe"
    )
    assert sharpe["primary"]["delta"] == pytest.approx(0.0, abs=1e-9)


# --------------------------------------------------------- one-leg gating (2026-10-27)


def _leg_spec(**cond):
    return ConditionSpec.model_validate(
        {
            "condition_id": "cond_leg_gate",
            "base": {
                "kind": "book",
                "family": "test_book",
                "universe": TICKERS[:2],
                "construct": {
                    "method": "fixed_weights",
                    "weights": {TICKERS[0]: 0.6, TICKERS[1]: 0.4},
                },
                "crisis_benchmark": {TICKERS[0]: 0.6, TICKERS[1]: 0.4},
            },
            "conditioner": {
                "signals": [{"signal": "ewmac_multi", "params": {"speeds": [8, 16]}}],
                "combine": "raw",
                "rule": {"type": "threshold", "level": 0.0, "direction": "below"},
                **cond,
            },
            "primary_metric": "crisis_month_mean",
        }
    )


def test_gated_instruments_gate_only_that_leg():
    full = market()
    spec = _leg_spec(gated_instruments=[TICKERS[1].lower()])
    assert spec.conditioner.gated_instruments == [TICKERS[1]]
    g = gate_frame(spec.conditioner, full, TICKERS[:2])
    assert (g[TICKERS[0]] == 1.0).all()
    assert set(g[TICKERS[1]].dropna().unique()) <= {0.0, 1.0}
    assert (g[TICKERS[1]] == 0.0).any()
    books = book_weights(spec, full)
    rows = books["gated"].dropna(how="all").index
    assert np.allclose(books["gated"].loc[rows, TICKERS[0]], 0.6)
    assert np.allclose(books["ungated"].loc[rows, TICKERS[1]], 0.4)


def test_gated_instruments_must_be_in_y():
    spec = _leg_spec(gated_instruments=["ZZZ"])
    with pytest.raises(MissingData, match="not in Y"):
        gate_frame(spec.conditioner, market(), TICKERS[:2])


def test_new_field_keeps_recorded_spec_hashes():
    from alpha_research.signals.condition import load_condition_spec

    root = "alpha_research/research/conditions"
    recorded = {
        "cond_trend_gate_equity_rp": "1466c375f901c50297fb15e8958aa84ff4e18843d6cbbc9e06d188da209bf1e6",
        "cond_vix_term_gate_equity_rp": "75f68e9a2edb876f217c7d7e7c16e7ba4cf340078f58c9fc56790d2ea3a04c8f",
        "cond_rv_stress_gate_equity_rp": "c761ce2f5f43e81823367327eea7c1bc34cb9de2acd4147ba3ab79e1c30db04d",
    }
    for cid, h in recorded.items():
        assert load_condition_spec(f"{root}/{cid}/condition.yaml").spec_hash() == h
    assert (
        _leg_spec(gated_instruments=[TICKERS[1]]).spec_hash() != _leg_spec().spec_hash()
    )
