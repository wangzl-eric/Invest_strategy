"""Quick screen (WP-2.2): ledger + BH-FDR + evidence tier + verdict artifacts."""

import json

import numpy as np
import pandas as pd
import pytest

from alpha_research.signals.__main__ import main
from alpha_research.signals.ledger import EvidenceTierChanged, SignalLedger
from alpha_research.signals.screen import embargo_cutoff, screen
from alpha_research.signals.spec import SignalManifest
from tests.unit.signal_fixtures import TICKERS, cleared, market

pytestmark = pytest.mark.unit

CLOCK = (
    "2013-12-31"  # inside the synthetic market (ends 2014-02), long before the embargo
)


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


@pytest.fixture
def ledger(test_db):
    return SignalLedger(session=test_db)


def _run(m, ledger, tmp_path, **kw):
    kw.setdefault("precheck", cleared(m))
    return screen(m, clock=CLOCK, ledger=ledger, root=tmp_path, bundle=market(), **kw)


def test_planted_signal_passes_and_writes_artifacts(ledger, tmp_path):
    out = _run(_manifest(), ledger, tmp_path)
    assert out["verdict"] == "PASS", out["checks"]
    assert out["sample"]["research_clock"] == CLOCK
    assert out["sample"]["last_score"] <= CLOCK
    run = tmp_path / "planted" / _manifest().spec_hash()
    assert {p.name for p in run.iterdir()} == {
        "scores.parquet",
        "spec.json",
        "signal_eval.json",
        "verdict.md",
        "stages",  # WP-2.8: the research pack's saved stages
        "diagnostics",  # UP-23: placebo, family n_eff/RAS, shifted windows (never a trial)
    }
    assert "## Diagnostics (not trials" in (run / "verdict.md").read_text()
    v = (
        run / "verdict.md"
    ).read_text()  # UP-22: the paper table leads, before the gates
    assert v.index("## Paper-style table (DX43)") < v.index("## Gates")
    assert "**Multiple testing**" in v
    diag = ledger.diagnostics(_manifest().spec_hash())
    assert sorted(diag["kind"]) == ["family_stats", "placebo", "shifted_windows"]
    assert json.loads((run / "signal_eval.json").read_text())["verdict"] == "PASS"
    assert "**PASS**" in (run / "verdict.md").read_text()
    rows = ledger.family_summary("test_family")
    assert len(rows) == 1 and rows.iloc[0]["verdict"] == "PASS"
    stages = json.loads((run / "stages" / "manifest.json").read_text())
    assert (
        stages["provenance"] == "screen"
        and stages["spec_hash"] == _manifest().spec_hash()
    )
    names = {(e["stage"], e["name"]) for e in stages["entries"]}
    assert ("03_scores", "scores") in names and ("06_verdict", "verdict") in names
    assert ("04_eval", "ic_daily_primary") in names and (
        "05_portfolio",
        "portfolio_signal",
    ) in names


def test_inverted_signal_fails(ledger, tmp_path):
    out = _run(_manifest(signal_id="inverted", params={"sign": -1.0}), ledger, tmp_path)
    assert out["verdict"] == "FAIL"
    assert not out["checks"]["fdr"]["passed"]


def test_bh_counts_distinct_specs_once_and_pads_declared_trials(ledger, tmp_path):
    m = _manifest()
    _run(m, ledger, tmp_path)
    _run(m, ledger, tmp_path)  # same spec again: not a new trial
    assert ledger.bh_adjust("test_family", m.spec_hash(), 0.01)["n_family_specs"] == 1
    other = _manifest(signal_id="other", params={"sign": 0.5})
    _run(other, ledger, tmp_path)
    fam = ledger.bh_adjust("test_family", "new_spec", 0.03, n_trials_floor=10)
    assert fam["n_ledger_specs"] == 3 and fam["n_family_specs"] == 10
    assert fam["bh_adjusted_p"] == pytest.approx(min(1.0, 0.03 * 10 / 3), rel=1e-6)


def test_evidence_tier_is_immutable(ledger, tmp_path):
    _run(_manifest(), ledger, tmp_path)
    with pytest.raises(EvidenceTierChanged):
        _run(_manifest(evidence_tier="documented"), ledger, tmp_path)


def test_ledger_failure_is_provisional(tmp_path):
    class Broken(SignalLedger):
        def bh_adjust(self, *a, **k):
            raise RuntimeError("db locked")

        def check_tier(self, *a, **k):
            return None

    out = _run(_manifest(), Broken(), tmp_path)
    assert out["verdict"] == "PROVISIONAL" and "db locked" in out["ledger"]["error"]
    assert not out["checks"]["fdr"]["passed"]


def test_no_ledger_dry_run_is_provisional(ledger, tmp_path):
    out = _run(_manifest(), ledger, tmp_path, record=False)
    assert out["verdict"] == "PROVISIONAL"
    assert ledger.family_summary().empty


def test_clock_inside_embargo_is_refused(ledger, tmp_path):
    late = embargo_cutoff() + pd.Timedelta(days=1)
    with pytest.raises(ValueError, match="embargo"):
        screen(
            _manifest(),
            clock=late,
            ledger=ledger,
            root=tmp_path,
            bundle=market(),
            precheck=cleared(_manifest()),
        )
    assert embargo_cutoff(pd.Timestamp("2026-10-23"), 18) == pd.Timestamp("2025-04-23")


def test_cli_screen_and_list(monkeypatch, tmp_path, capsys, ledger):
    import alpha_research.signals.screen as screen_mod
    from tests.unit.test_strategy_thesis import GOOD

    path = tmp_path / "signal.yaml"
    path.write_text(_manifest().model_copy(update={"thesis": GOOD}).to_yaml())
    (tmp_path / "precheck.json").write_text(cleared(path).model_dump_json())
    real = screen_mod.screen
    monkeypatch.setattr(
        screen_mod,
        "screen",
        lambda m, **kw: real(
            m, **{**kw, "clock": CLOCK}, ledger=ledger, root=tmp_path, bundle=market()
        ),
    )
    assert main(["screen", str(path)]) == 0
    assert capsys.readouterr().out.startswith("PASS  planted")
    assert main(["list"]) == 0
    assert "tsmom_12_1" in capsys.readouterr().out


def test_noise_has_no_edge(ledger, tmp_path, monkeypatch):
    import tests.unit.signal_fixtures as fx

    b = market()
    noise = pd.DataFrame(
        np.random.default_rng(5).normal(size=(len(b.calendar), 6)), b.calendar, TICKERS
    )
    monkeypatch.setattr(
        fx, "planted_signal", lambda bundle, p: noise.loc[: bundle.research_clock]
    )
    out = _run(_manifest(signal_id="noise"), ledger, tmp_path)
    assert out["verdict"] == "FAIL"
