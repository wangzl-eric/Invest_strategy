"""Research pack part 2 (WP-2.8, DX14): trace prefixes, the native diagnostic, conditional
screen packs, the native replay of a screen PASS, review-run selection and dispatch."""

import json

import numpy as np
import pandas as pd
import pytest
import yaml

from alpha_research.research_pack.build import spec_kind
from alpha_research.research_pack.check import check_condition
from alpha_research.research_pack.condition_pack import (
    condition_report,
    condition_run_dir,
    replay_condition,
    rule_text,
)
from alpha_research.research_pack.native import native_book
from alpha_research.research_pack.stages import StageStore
from alpha_research.signals import trace
from alpha_research.signals.condition import ConditionSpec, condition
from alpha_research.signals.ledger import SignalLedger
from alpha_research.signals.screen import screen
from alpha_research.signals.spec import SignalManifest
from alpha_research.signals.store import SIGNAL_RUNS_ENV, run_dir
from tests.unit.signal_fixtures import TICKERS, cleared, market

pytestmark = pytest.mark.unit

CLOCK = "2013-12-31"


@pytest.fixture
def ledger(test_db):
    return SignalLedger(session=test_db)


@pytest.fixture
def runs(tmp_path, monkeypatch):
    root = tmp_path / "signal_runs"
    monkeypatch.setenv(SIGNAL_RUNS_ENV, str(root))
    return root


# -- trace prefixes --------------------------------------------------------------


def test_trace_prefix_namespaces_and_nests():
    with trace.capture() as got:
        trace.record("a", 1)
        with trace.prefix("x0.sig"):
            trace.record("a", 2)  # same name, no collision
            with trace.prefix("inner"):
                trace.record("b", 3)
        trace.record("c", 4)  # the prefix is gone after the block
    assert got == {"a": 1, "x0.sig.a": 2, "x0.sig.inner.b": 3, "c": 4}


# -- native diagnostic -----------------------------------------------------------


def test_native_book_follows_the_engines_nan_rule_and_never_shorts_long_only():
    b = market()
    close = b.etf("tr_index")[TICKERS[:3]] * 100  # ~$100 shares
    op = b.etf("open")[TICKERS[:3]] / b.etf("close")[TICKERS[:3]] * close
    idx = close.index
    w = pd.DataFrame(np.nan, idx, TICKERS[:3])
    w.iloc[0] = [0.5, 0.5, np.nan]  # NaN cell inside an issued row = no position
    w.iloc[800] = [-0.3, 0.3, 0.3]  # a short the long-only replay must not take
    out = native_book(w, close, open_=op, capital=50_000, allow_short=False)
    held = out["weights"]
    assert held.loc[idx[100], TICKERS[2]] == 0.0  # the NaN cell held nothing
    assert held.loc[idx[400], TICKERS[0]] > 0.3  # all-NaN rows held the target
    assert (held >= -1e-12).all().all()  # no short, ever
    s = out["summary"]
    assert s["capital"] == 50_000 and s["allow_short"] is False
    assert s["n_orders"] > 0 and s["short_weight_mean"] == 0.0
    assert 0.0 <= s["mean_cash_weight"] < 1.0


def test_native_book_tracks_the_vectorized_book_monthly():
    from alpha_research.review.engine import run_weights_backtest

    b = market()
    close = b.etf("tr_index")[TICKERS[:4]] * 100
    w = pd.DataFrame(0.25, close.index, TICKERS[:4])
    vec = run_weights_backtest(w, close, shift_bars=1, cost_bps=5.0)
    out = native_book(w, close, capital=100_000, vectorized_excess=vec.excess_returns)
    vs = out["summary"]["vs_vectorized"]
    assert vs["monthly_correlation"] > 0.95
    assert abs(vs["sharpe_gap"]) < 0.1


# -- conditional screen pack -----------------------------------------------------


def _book_spec() -> ConditionSpec:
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
            "description": "A synthetic trend gate on a risk-parity book.",
        }
    )


def _recorded_condition(tmp_path, ledger):
    spec = _book_spec()
    spec_dir = tmp_path / "cond_trend_book"
    spec_dir.mkdir()
    path = spec_dir / "condition.yaml"
    path.write_text(yaml.safe_dump(spec.model_dump(mode="json")))
    out = condition(
        path,
        clock=CLOCK,
        ledger=ledger,
        bundle=market(),
        require_commit=False,
        precheck=cleared(path),
    )
    return spec, spec_dir, out


def test_condition_run_writes_stages_a_replay_reproduces(ledger, runs, tmp_path):
    spec, _, out = _recorded_condition(tmp_path, ledger)
    store = StageStore(condition_run_dir(spec))
    rec = store.manifest()
    assert rec["test_type"] == "conditional_screen" and rec["provenance"] == "condition"
    stages = {e["stage"] for e in rec["entries"]}
    assert {"02_features", "03_scores", "05b_native", "06_verdict"} <= stages
    names = {e["name"] for e in store.entries("02_features")}
    # the conditioner's legs are namespaced; the forecast and the gate are kept
    assert {"conditioner_forecast", "gate", "x0.ewmac_multi.ewmac_8"} <= names
    assert store.get("06_verdict", "verdict")["verdict"] == out["verdict"]

    r = replay_condition(spec, CLOCK, bundle=market())
    for e in rec["entries"]:
        if e["stage"] in ("02_features", "03_scores", "05_portfolio"):
            assert "✓" in store.check(e["stage"], e["name"], r.traced[e["name"]])
    from alpha_research.research_pack.condition_pack import battery_of

    assert "✓" in store.check("04_eval", "battery", battery_of(r.result))
    nat = store.get("05b_native", "native")
    assert set(nat) == {"ungated", "gated"} and nat["gated"]["allow_short"] is False


def test_condition_report_and_check(ledger, runs, tmp_path):
    import nbformat

    from alpha_research.research_pack import notebook as nbk
    from alpha_research.research_pack.condition_pack import condition_notebook

    spec, spec_dir, _ = _recorded_condition(tmp_path, ledger)
    store = StageStore(condition_run_dir(spec))
    fp = store.manifest()["fingerprint"]["id"]
    report = condition_report(spec, store, spec_dir=spec_dir)
    text = report.read_text()
    assert text.splitlines()[0].startswith(f"<!-- research-pack fingerprint: {fp}")
    assert "Native replay (diagnostic" in text and "scale: gate =" in text
    assert (spec_dir / "report_assets" / "native.png").exists()

    nb = nbk.clean(
        condition_notebook("cond_trend_book/condition.yaml", spec, store.manifest())
    )
    assert "/Users/" not in json.dumps(nb)  # the repo is public
    nbformat.write(nb, spec_dir / "notebook.ipynb")
    executed = nbk.clean(nb)
    executed.metadata["research_pack"]["replay_verified"] = True
    nbformat.write(executed, store.run_dir / "notebook.executed.ipynb")
    ok = check_condition(spec_dir / "condition.yaml", ledger=ledger)
    assert ok["ok"], ok["problems"]


def test_rule_text_shows_only_the_fields_a_rule_uses():
    spec = _book_spec()
    assert rule_text(spec).startswith("scale: gate = (clip(x, 0, 2)")
    t = spec.model_copy(deep=True)
    t.conditioner.rule = t.conditioner.rule.model_validate(
        {"type": "threshold", "level": 1.1, "when_true": 0.0, "when_false": 1.0}
    )
    assert rule_text(t) == "threshold: gate = 0 where x > 1.1, else 1"


# -- native replay of a screen PASS ----------------------------------------------


def _manifest(**over):
    return SignalManifest.model_validate(
        {
            "signal_id": "planted",
            "family": "test_family",
            "scope": "cross_sectional",
            "primary_horizon": 21,
            "rebalance_days": 5,
            "signal_fn": "tests.unit.signal_fixtures:planted_signal",
            "inputs": [{"kind": "etf_bars", "ids": TICKERS}],
            "target_universe": TICKERS,
            **over,
        }
    )


def test_a_screen_pass_gets_the_native_replay_and_a_fail_does_not(ledger, runs):
    m = _manifest()
    out = screen(m, clock=CLOCK, ledger=ledger, bundle=market(), precheck=cleared(m))
    assert out["verdict"] == "PASS"
    assert set(out["native_replay"]) == {"signal", "top_2"}
    assert out["native_replay"]["top_2"]["short_weight_mean"] == 0.0
    assert out["native_replay"]["signal"]["short_weight_mean"] > 0.0  # dollar-neutral
    store = StageStore(run_dir(m))
    assert {e["name"] for e in store.entries("05b_native")} == {
        "native_returns_signal",
        "native_returns_top_2",
        "native",
    }
    bad = _manifest(signal_id="inverted", params={"sign": -1.0})
    out = screen(
        bad, clock=CLOCK, ledger=ledger, bundle=market(), precheck=cleared(bad)
    )
    assert out["verdict"] == "FAIL" and "native_replay" not in out
    assert not StageStore(run_dir(bad)).entries("05b_native")


# -- review runs: which are packed, and dispatch -----------------------------------


def test_recorded_and_legacy_review_runs(tmp_path, monkeypatch):
    import alpha_research.backtests.run_manager as rm
    from alpha_research.research_pack.review_pack import legacy_runs, recorded_runs

    monkeypatch.setattr(rm, "DEFAULT_RUN_ROOT", str(tmp_path))
    for run, sid, replay in (
        ("aaaa1111", "book_v1", True),
        ("bbbb2222", "book_v1", False),
        ("cccc3333", "other_v1", True),
    ):
        (tmp_path / run).mkdir()
        (tmp_path / run / "manifest_snapshot.yaml").write_text(f"strategy_id: {sid}\n")
        if replay:
            (tmp_path / run / "replay.json").write_text("{}")
    assert recorded_runs("book_v1") == ["aaaa1111"]
    assert legacy_runs("book_v1") == ["bbbb2222"]


def test_spec_kind_dispatch(tmp_path):
    from pathlib import Path

    assert spec_kind(Path("x/signal.yaml")) == "screen"
    assert spec_kind(Path("x/condition.yaml")) == "condition"
    assert (
        spec_kind(Path("alpha_research/research/pool/book_v1/manifest.yaml"))
        == "review"
    )
    with pytest.raises(ValueError):
        spec_kind(Path("x/other.yaml"))
