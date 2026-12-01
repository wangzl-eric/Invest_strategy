"""DX52: the re-run of a recorded PASS at a later research clock is a diagnostic.

One ``signal_diagnostics`` row of kind ``clock_rerun``; no ledger row, no change to the
recorded p-value, the family's BH pass or the recorded run's files.
"""

import json

import pandas as pd
import pytest
import yaml

from alpha_research.signals.__main__ import main
from alpha_research.signals.condition import condition
from alpha_research.signals.diagnostics.clock_rerun import (
    KIND,
    RERUN_DIR,
    ClockRerunRefused,
    clock_rerun,
)
from alpha_research.signals.ledger import SignalLedger
from alpha_research.signals.screen import screen
from alpha_research.signals.spec import SignalManifest
from tests.unit.signal_fixtures import TICKERS, cleared, market, regime_market

pytestmark = pytest.mark.unit

RECORDED = "2012-12-31"  # the recorded run's research clock
LATER = "2013-12-31"  # still inside the synthetic market (ends 2014-02)
FIX = "tests.unit.signal_fixtures"


def _manifest(**over):
    return SignalManifest.model_validate(
        {
            "signal_id": "planted",
            "family": "test_family",
            "scope": "cross_sectional",
            "primary_horizon": 21,
            "rebalance_days": 5,
            "signal_fn": f"{FIX}:planted_signal",
            "inputs": [{"kind": "etf_bars", "ids": TICKERS}],
            "target_universe": TICKERS,
            **over,
        }
    )


@pytest.fixture
def ledger(test_db):
    return SignalLedger(session=test_db)


def _spec_file(tmp_path, manifest=None):
    m = manifest or _manifest()
    path = tmp_path / m.signal_id / "signal.yaml"
    path.parent.mkdir(exist_ok=True)
    path.write_text(m.to_yaml())
    return path


def _record(path, ledger, tmp_path, clock=RECORDED):
    return screen(
        path,
        clock=clock,
        ledger=ledger,
        root=tmp_path / "runs",
        bundle=market(),
        precheck=cleared(path),
    )


def _rerun(path, ledger, tmp_path, **kw):
    kw.setdefault("clock", LATER)
    kw.setdefault("root", tmp_path / "reruns")
    kw.setdefault("bundle", market())
    return clock_rerun(path, ledger=ledger, **kw)


def _files(folder):
    return {
        str(p.relative_to(folder)): p.read_bytes()
        for p in sorted(folder.rglob("*"))
        if p.is_file()
    }


def _clock_rows(ledger, spec_hash=None):
    rows = ledger.diagnostics(spec_hash)
    return rows[rows["kind"] == KIND] if len(rows) else rows


# ------------------------------------------------------------------ the diagnostic


def test_clock_rerun_is_one_diagnostic_row_and_never_a_trial(ledger, tmp_path):
    path = _spec_file(tmp_path)
    first = _record(path, ledger, tmp_path)
    assert first["verdict"] == "PASS"
    spec_hash = first["spec_hash"]
    run = tmp_path / "runs" / "planted" / spec_hash
    files_before = _files(run)
    ledger_before = ledger.family_summary()
    row = ledger_before.iloc[0]

    out = _rerun(path, ledger, tmp_path)

    # the ledger, the family and the recorded run are exactly as they were
    pd.testing.assert_frame_equal(ledger.family_summary(), ledger_before)
    assert ledger.bh_adjust("test_family", "probe", 0.5)["n_ledger_specs"] == 2
    assert ledger.latest(spec_hash)["research_clock"] == RECORDED
    assert _files(run) == files_before

    # one diagnostics row, beside the three the recorded screen wrote
    kinds = sorted(ledger.diagnostics(spec_hash)["kind"])
    assert kinds == [KIND, "family_stats", "placebo", "shifted_windows"]
    diag = _clock_rows(ledger, spec_hash).iloc[0]
    assert out["diagnostic_row"] == {"id": int(diag["id"]), "kind": KIND}
    assert diag["signal_id"] == "planted" and diag["family"] == "test_family"
    assert diag["research_clock"] == LATER
    assert diag["headline"] == pytest.approx(out["rerun"]["statistic"])
    assert "not a trial" in diag["summary"] and "unchanged" in diag["summary"]

    detail = json.loads(diag["detail_json"])
    assert detail["decision"] == "DX52" and detail["is_trial"] is False
    assert detail["spec_kind"] == "signal" and detail["metric"] == "rank_ic"
    assert detail["recorded"] == {
        "ledger_id": int(row["id"]),
        "research_clock": RECORDED,
        "ic_mean": pytest.approx(row["ic_mean"]),
        "ic_tstat": pytest.approx(row["ic_tstat"]),
        "p_value": pytest.approx(row["p_value"]),
        "bh_adjusted_p": pytest.approx(row["bh_adjusted_p"]),
        "n_family_specs": int(row["n_family_specs"]),
        "verdict": "PASS",
    }
    rerun = detail["rerun"]
    assert rerun["research_clock"] == LATER and rerun["would_pass"] is True
    assert rerun["failed_checks"] == [] and detail["verdict_differs"] is False
    assert rerun["n_family_specs"] == 1 and set(rerun["checks"]) == set(first["checks"])
    # a year more data: the statistic is a different number, and it is the re-run's own
    assert rerun["statistic"] != pytest.approx(row["ic_mean"], rel=1e-9)

    # the re-run's files live apart from the recorded run
    rerun_dir = tmp_path / "reruns" / "planted" / spec_hash
    assert out["artifact"] == str(rerun_dir)
    assert json.loads((rerun_dir / "clock_rerun.json").read_text())["rerun"] == rerun
    dry = json.loads((rerun_dir / "signal_eval.json").read_text())
    assert dry["verdict"] == "PROVISIONAL" and not dry["ledger"]["recorded"]
    assert dry["sample"]["research_clock"] == LATER


def test_default_folder_is_apart_from_the_recorded_runs(ledger, tmp_path, monkeypatch):
    monkeypatch.setenv("SIGNAL_RUNS_ROOT", str(tmp_path / "runs"))
    path = _spec_file(tmp_path)
    spec_hash = _record(path, ledger, tmp_path)["spec_hash"]
    run = tmp_path / "runs" / "planted" / spec_hash
    before = _files(run)
    out = clock_rerun(path, clock=LATER, ledger=ledger, bundle=market())
    assert _files(run) == before
    rel = f"{RERUN_DIR}/{LATER}/planted/{spec_hash}"
    assert out["artifacts"] == rel and out["artifact"] == str(tmp_path / "runs" / rel)
    assert (tmp_path / "runs" / rel / "clock_rerun.json").exists()


def test_no_ledger_writes_the_files_only(ledger, tmp_path):
    path = _spec_file(tmp_path)
    _record(path, ledger, tmp_path)
    out = _rerun(path, ledger, tmp_path, record=False)
    assert out["diagnostic_row"] is None and _clock_rows(ledger).empty
    assert (tmp_path / "reruns" / "planted" / out["spec_hash"]).is_dir()


def test_a_rerun_that_would_not_pass_changes_no_verdict(ledger, tmp_path, monkeypatch):
    import alpha_research.signals.screen as screen_mod

    path = _spec_file(tmp_path)
    first = _record(path, ledger, tmp_path)
    real = screen_mod.screen

    def weaker(*a, **kw):  # the same dry run, with one check failing at the new clock
        res = real(*a, **kw)
        res["checks"]["fdr"]["passed"] = False
        return res

    monkeypatch.setattr(screen_mod, "screen", weaker)
    out = _rerun(path, ledger, tmp_path)
    assert out["verdict_differs"] and out["rerun"]["failed_checks"] == ["fdr"]
    assert "would NOT pass at this clock (failed: fdr)" in out["summary"]
    assert "recorded PASS and its p-value are unchanged" in out["summary"]
    row = ledger.latest(first["spec_hash"])
    assert row["verdict"] == "PASS" and row["research_clock"] == RECORDED
    assert row["p_value"] == pytest.approx(first["primary"]["p_one_sided"])
    assert len(ledger.family_summary()) == 1
    detail = json.loads(_clock_rows(ledger).iloc[0]["detail_json"])
    assert detail["verdict_differs"] is True and detail["recorded"]["verdict"] == "PASS"


# ------------------------------------------------------------------ refusals


def test_only_a_recorded_pass_has_a_clock_rerun(ledger, tmp_path):
    never = _spec_file(tmp_path)
    with pytest.raises(ClockRerunRefused, match="no recorded PASS \\(no ledger row\\)"):
        _rerun(never, ledger, tmp_path)

    bad = _spec_file(tmp_path, _manifest(signal_id="inverted", params={"sign": -1.0}))
    assert _record(bad, ledger, tmp_path)["verdict"] == "FAIL"
    with pytest.raises(ClockRerunRefused, match="latest verdict FAIL"):
        _rerun(bad, ledger, tmp_path)  # a failed spec gets no free second look

    assert _clock_rows(ledger).empty and not (tmp_path / "reruns").exists()
    assert len(ledger.family_summary()) == 1


def test_the_clock_must_read_something_new_and_stay_inside_the_cutoff(ledger, tmp_path):
    path = _spec_file(tmp_path)
    _record(path, ledger, tmp_path)
    for clock in (RECORDED, "2012-06-29"):
        with pytest.raises(ClockRerunRefused, match="not later than the recorded"):
            _rerun(path, ledger, tmp_path, clock=clock)
    with pytest.raises(ClockRerunRefused, match="past the exploratory cutoff"):
        _rerun(path, ledger, tmp_path, clock="2025-10-01")
    assert _clock_rows(ledger).empty and not (tmp_path / "reruns").exists()


def test_no_row_when_the_family_cannot_be_read(test_db, tmp_path):
    class NoFamily(SignalLedger):
        broken = False

        def bh_adjust(self, *a, **k):
            if self.broken:
                raise RuntimeError("db locked")
            return super().bh_adjust(*a, **k)

    ledger = NoFamily(session=test_db)
    path = _spec_file(tmp_path)
    _record(path, ledger, tmp_path)
    ledger.broken = True
    with pytest.raises(ClockRerunRefused, match="could not be read"):
        _rerun(path, ledger, tmp_path)
    assert _clock_rows(ledger).empty


# ------------------------------------------------------------------ conditional test


def _condition_file(tmp_path):
    ypath = tmp_path / "signal.yaml"
    ypath.write_text(
        yaml.safe_dump(
            {
                "signal_id": "regime_y",
                "family": "test_family",
                "scope": "cross_sectional",
                "primary_horizon": 21,
                "rebalance_days": 5,
                "signal_fn": f"{FIX}:curve_field",
                "inputs": [{"kind": "etf_bars", "ids": TICKERS}],
                "target_universe": TICKERS,
            }
        )
    )
    path = tmp_path / "condition.yaml"
    path.write_text(
        yaml.safe_dump(
            {
                "condition_id": "cond_regime_gate",
                "base": {"kind": "signal", "manifest": str(ypath)},
                "conditioner": {
                    "signals": [
                        {"signal": f"{FIX}:curve_field", "params": {"field": "slope"}}
                    ],
                    "combine": "raw",
                    "rule": {
                        "type": "threshold",
                        "level": 0.5,
                        "when_true": 1.0,
                        "when_false": 0.0,
                    },
                },
                "primary_metric": "delta_ic",
            }
        )
    )
    return path


def test_clock_rerun_of_a_recorded_conditional_pass(ledger, tmp_path):
    path = _condition_file(tmp_path)
    first = condition(
        path,
        clock=RECORDED,
        ledger=ledger,
        root=tmp_path / "runs",
        bundle=regime_market(),
        require_commit=False,
        precheck=cleared(path),
    )
    assert first["verdict"] == "PASS", first["checks"]
    run = tmp_path / "runs" / "cond_regime_gate" / first["spec_hash"]
    files_before, ledger_before = _files(run), ledger.family_summary()

    out = _rerun(path, ledger, tmp_path, bundle=regime_market())

    pd.testing.assert_frame_equal(ledger.family_summary(), ledger_before)
    assert _files(run) == files_before
    rows = _clock_rows(ledger, first["spec_hash"])
    assert len(rows) == 1 and rows.iloc[0]["signal_id"] == "cond_regime_gate"
    assert rows.iloc[0]["family"] == "test_family"
    assert out["spec_kind"] == "condition" and out["metric"] == "delta_ic"
    assert out["recorded"]["research_clock"] == RECORDED
    assert out["rerun"]["research_clock"] == LATER and out["rerun"]["would_pass"]
    assert rows.iloc[0]["headline"] == pytest.approx(out["rerun"]["statistic"])
    assert out["rerun"]["statistic"] > 0
    rerun_dir = tmp_path / "reruns" / "cond_regime_gate" / first["spec_hash"]
    assert (rerun_dir / "condition_eval.json").exists()
    assert (rerun_dir / "clock_rerun.json").exists()


# ------------------------------------------------------------------ CLI


def test_cli_clock_rerun(ledger, tmp_path, monkeypatch, capsys):
    import alpha_research.signals.__main__ as cli
    import alpha_research.signals.diagnostics.clock_rerun as cr_mod

    path = _spec_file(tmp_path)
    monkeypatch.setattr(cli, "_signal_ledger", lambda: ledger)
    real = cr_mod.clock_rerun
    monkeypatch.setattr(
        cr_mod,
        "clock_rerun",
        lambda spec, **kw: real(spec, **kw, root=tmp_path / "reruns", bundle=market()),
    )
    with pytest.raises(SystemExit, match="refused: planted has no recorded PASS"):
        main(["clock-rerun", str(path), "--clock", LATER])

    _record(path, ledger, tmp_path)
    capsys.readouterr()
    assert main(["clock-rerun", str(path), "--clock", LATER]) == 0
    text = capsys.readouterr().out
    assert text.startswith(f"Clock re-run of planted, {RECORDED} → {LATER}")
    assert "  pass  fdr" in text and "not a trial" in text.splitlines()[-1]
    assert "WOULD NOT PASS" not in text
    assert len(_clock_rows(ledger)) == 1 and len(ledger.family_summary()) == 1

    assert main(["clock-rerun", str(path), "--clock", LATER, "--no-ledger"]) == 0
    assert "no signal_diagnostics row" in capsys.readouterr().out
    assert len(_clock_rows(ledger)) == 1
