"""A run that records nothing never writes into the folder of a recorded run.

The saved files of a recorded run are what its research pack and the audit replay. A
dry run (``record=False``), or a run whose ledger write failed, with no ``root`` of its
own writes under ``<signal runs>/_dry/`` when the spec has a recorded run.
"""

import json

import pytest
import yaml

from alpha_research.signals.__main__ import _note_dry_run
from alpha_research.signals.condition import condition
from alpha_research.signals.ledger import SignalLedger
from alpha_research.signals.screen import screen
from alpha_research.signals.spec import SignalManifest
from alpha_research.signals.store import DRY_DIR, dry_run_root, holds_recorded_run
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


@pytest.fixture
def runs(tmp_path, monkeypatch):
    """The default signal-runs folder, pointed at a scratch directory."""
    root = tmp_path / "runs"
    monkeypatch.setenv("SIGNAL_RUNS_ROOT", str(root))
    return root


def _spec_file(tmp_path, manifest=None):
    m = manifest or _manifest()
    path = tmp_path / m.signal_id / "signal.yaml"
    path.parent.mkdir(exist_ok=True)
    path.write_text(m.to_yaml())
    return path


def _record(path, ledger, clock=RECORDED):
    """A recorded screen into the default folder (no ``root``), as the CLI runs it."""
    return screen(
        path, clock=clock, ledger=ledger, bundle=market(), precheck=cleared(path)
    )


def _dry(path, ledger, clock=LATER):
    """A dry run with no ``root``, as ``signals screen --no-ledger`` runs it."""
    return screen(path, clock=clock, ledger=ledger, record=False, bundle=market())


def _files(folder):
    return {
        str(p.relative_to(folder)): p.read_bytes()
        for p in sorted(folder.rglob("*"))
        if p.is_file()
    }


# ------------------------------------------------------------------ quick screen


def test_dry_run_of_a_recorded_spec_leaves_its_files_alone(ledger, runs, tmp_path):
    path = _spec_file(tmp_path)
    first = _record(path, ledger)
    assert first["verdict"] == "PASS" and first["ledger"]["recorded"]
    spec_hash = first["spec_hash"]
    run = runs / "planted" / spec_hash
    assert first["artifacts"] == str(run) and "kept_apart" not in first
    before, ledger_before = _files(run), ledger.family_summary()
    assert any(k.startswith("stages/") for k in before)

    out = _dry(path, ledger)

    assert _files(run) == before  # byte for byte, the stages included
    assert ledger.family_summary().equals(ledger_before)
    apart = runs / DRY_DIR / "planted" / spec_hash
    assert out["artifacts"] == str(apart) and out["verdict"] == "PROVISIONAL"
    assert out["kept_apart"]["written_under"] == DRY_DIR
    assert "signal ledger row" in out["kept_apart"]["reason"]
    assert (
        "PASS" in out["kept_apart"]["reason"]
        and RECORDED in out["kept_apart"]["reason"]
    )
    # the dry run's own files are complete, and say where they are and why
    saved = json.loads((apart / "signal_eval.json").read_text())
    assert saved["verdict"] == "PROVISIONAL"
    assert saved["kept_apart"] == out["kept_apart"]
    assert json.loads((apart / "spec.json").read_text())["research_clock"] == LATER
    assert json.loads((run / "spec.json").read_text())["research_clock"] == RECORDED
    assert (apart / "scores.parquet").exists() and (apart / "verdict.md").exists()
    assert json.loads((run / "signal_eval.json").read_text())["verdict"] == "PASS"

    # a second dry run overwrites the scratch copy only
    _dry(path, ledger, clock=RECORDED)
    assert _files(run) == before


def test_dry_run_of_a_recorded_fail_is_kept_apart_too(ledger, runs, tmp_path):
    bad = _manifest(signal_id="planted_bad", params={"sign": -1.0})
    path = _spec_file(tmp_path, bad)
    first = _record(path, ledger)
    assert first["verdict"] == "FAIL"
    run = runs / "planted_bad" / first["spec_hash"]
    before = _files(run)

    out = _dry(path, ledger)

    assert _files(run) == before
    assert out["artifacts"] == str(runs / DRY_DIR / "planted_bad" / first["spec_hash"])
    assert "FAIL" in out["kept_apart"]["reason"]


def test_dry_run_of_an_unrecorded_spec_uses_the_default_folder(ledger, runs, tmp_path):
    path = _spec_file(tmp_path)

    out = _dry(path, ledger, clock=RECORDED)

    run = runs / "planted" / out["spec_hash"]
    assert out["artifacts"] == str(run) and "kept_apart" not in out
    assert not (runs / DRY_DIR).exists()
    assert (
        json.loads((run / "signal_eval.json").read_text())["verdict"] == "PROVISIONAL"
    )

    # the recorded run that follows takes the folder over, as before
    first = _record(path, ledger)
    assert first["artifacts"] == str(run) and first["verdict"] == "PASS"
    assert json.loads((run / "signal_eval.json").read_text())["ledger"]["recorded"]


def test_an_injected_root_is_used_as_given(ledger, runs, tmp_path):
    path = _spec_file(tmp_path)
    first = _record(path, ledger)

    out = screen(
        path,
        clock=LATER,
        ledger=ledger,
        record=False,
        root=tmp_path / "elsewhere",
        bundle=market(),
    )

    assert out["artifacts"] == str(
        tmp_path / "elsewhere" / "planted" / first["spec_hash"]
    )
    assert "kept_apart" not in out and not (runs / DRY_DIR).exists()


def test_a_run_whose_ledger_write_fails_is_kept_apart(
    ledger, runs, tmp_path, monkeypatch
):
    bad = _manifest(signal_id="planted_bad", params={"sign": -1.0})
    path = _spec_file(tmp_path, bad)
    first = _record(path, ledger)
    run = runs / "planted_bad" / first["spec_hash"]
    before = _files(run)

    def broken(**fields):
        raise RuntimeError("database is locked")

    monkeypatch.setattr(ledger, "record", broken)
    out = _record(path, ledger, clock=LATER)

    assert out["verdict"] == "PROVISIONAL" and not out["ledger"]["recorded"]
    assert _files(run) == before
    assert out["artifacts"] == str(runs / DRY_DIR / "planted_bad" / first["spec_hash"])


def test_dry_run_is_kept_apart_when_the_ledger_cannot_be_read(
    ledger, runs, tmp_path, monkeypatch
):
    path = _spec_file(tmp_path)

    def broken(spec_hash):
        raise RuntimeError("database is locked")

    monkeypatch.setattr(ledger, "latest", broken)
    out = _dry(path, ledger, clock=RECORDED)

    assert out["artifacts"] == str(runs / DRY_DIR / "planted" / out["spec_hash"])
    assert "could not be read (RuntimeError)" in out["kept_apart"]["reason"]
    assert not (runs / "planted").exists()


# ------------------------------------------------------------------ the folder check


class _NoRows:
    def latest(self, spec_hash):
        return None


def test_a_saved_evaluation_marked_recorded_protects_its_folder(runs):
    folder = runs / "sig" / "abc"
    assert dry_run_root("sig", "abc", _NoRows()) == (None, None)  # nothing there yet
    folder.mkdir(parents=True)
    assert not holds_recorded_run(folder)

    (folder / "signal_eval.json").write_text(
        json.dumps({"ledger": {"recorded": False}})
    )
    assert not holds_recorded_run(folder)
    assert dry_run_root("sig", "abc", _NoRows()) == (None, None)

    (folder / "signal_eval.json").write_text(json.dumps({"ledger": {"recorded": True}}))
    assert holds_recorded_run(folder)
    root, reason = dry_run_root("sig", "abc", _NoRows())
    assert root == runs / DRY_DIR and "marked recorded" in reason

    (folder / "signal_eval.json").write_text("{ not json")  # unreadable: left alone
    assert holds_recorded_run(folder)

    (folder / "signal_eval.json").unlink()
    (folder / "condition_eval.json").write_text(
        json.dumps({"ledger": {"recorded": True}})
    )
    assert holds_recorded_run(folder)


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


def test_dry_run_of_a_recorded_conditional_test_leaves_its_files_alone(
    ledger, runs, tmp_path
):
    path = _condition_file(tmp_path)
    first = condition(
        path,
        clock=RECORDED,
        ledger=ledger,
        bundle=regime_market(),
        require_commit=False,
        precheck=cleared(path),
    )
    assert first["verdict"] == "PASS", first["checks"]
    run = runs / "cond_regime_gate" / first["spec_hash"]
    assert first["artifacts"] == str(run) and "kept_apart" not in first
    before, ledger_before = _files(run), ledger.family_summary()

    out = condition(
        path, clock=LATER, ledger=ledger, record=False, bundle=regime_market()
    )

    assert _files(run) == before
    assert ledger.family_summary().equals(ledger_before)
    apart = runs / DRY_DIR / "cond_regime_gate" / first["spec_hash"]
    assert out["artifacts"] == str(apart) and out["verdict"] == "PROVISIONAL"
    assert "signal ledger row" in out["kept_apart"]["reason"]
    saved = json.loads((apart / "condition_eval.json").read_text())
    assert saved["research_clock"] == LATER and saved["kept_apart"] == out["kept_apart"]


def test_dry_run_of_an_unrecorded_conditional_test_uses_the_default_folder(
    ledger, runs, tmp_path
):
    path = _condition_file(tmp_path)

    out = condition(
        path, clock=RECORDED, ledger=ledger, record=False, bundle=regime_market()
    )

    assert out["artifacts"] == str(runs / "cond_regime_gate" / out["spec_hash"])
    assert "kept_apart" not in out and not (runs / DRY_DIR).exists()


# ------------------------------------------------------------------ CLI


def test_cli_says_where_the_files_went(capsys):
    _note_dry_run({"verdict": "PROVISIONAL"})
    assert capsys.readouterr().out == ""

    _note_dry_run(
        {"kept_apart": {"written_under": DRY_DIR, "reason": "signal ledger row 10"}}
    )
    said = capsys.readouterr().out
    assert f"under {DRY_DIR}/" in said and "untouched" in said
    assert "signal ledger row 10" in said and "nothing recorded" in said
