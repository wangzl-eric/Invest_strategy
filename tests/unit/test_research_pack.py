"""Research pack (WP-2.8, DX14): trace hook, stage store, replay, notebook, report, check."""

import json

import numpy as np
import pandas as pd
import pytest

from alpha_research.research_pack import notebook as nbk
from alpha_research.research_pack.capture import replay_screen
from alpha_research.research_pack.check import check_screen
from alpha_research.research_pack.report import screen_report
from alpha_research.research_pack.stages import StageMismatch, StageStore, content_hash
from alpha_research.signals import trace
from alpha_research.signals.ledger import SignalLedger
from alpha_research.signals.screen import screen
from alpha_research.signals.spec import SignalManifest
from alpha_research.signals.store import SIGNAL_RUNS_ENV, run_dir
from tests.unit.signal_fixtures import TICKERS, cleared, market

pytestmark = pytest.mark.unit

CLOCK = "2013-12-31"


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
            "description": "A planted signal for tests.",
            **over,
        }
    )


@pytest.fixture
def ledger(test_db):
    return SignalLedger(session=test_db)


@pytest.fixture
def runs(tmp_path, monkeypatch):
    root = tmp_path / "signal_runs"
    monkeypatch.setenv(SIGNAL_RUNS_ENV, str(root))
    return root


# -- trace ---------------------------------------------------------------------


def test_trace_is_a_noop_outside_capture_and_copies_inside():
    frame = pd.DataFrame({"a": [1.0, 2.0]})
    trace.record("x", frame)  # no capture: nothing happens, nothing raises
    assert not trace.active()
    with trace.capture() as got:
        trace.record("x", frame)
        frame.iloc[0, 0] = 99.0  # a later in-place edit must not reach the capture
    assert got["x"].iloc[0, 0] == 1.0 and not trace.active()


def test_trace_rejects_a_duplicate_name():
    with trace.capture():
        trace.record("x", 1)
        with pytest.raises(KeyError):
            trace.record("x", 2)


# -- stage store ---------------------------------------------------------------


def test_stage_store_round_trips_and_checks(tmp_path):
    idx = pd.date_range("2020-01-01", periods=5, freq="B")
    frame = pd.DataFrame({"A": np.arange(5.0), "B": np.ones(5)}, index=idx)
    series = pd.Series(np.arange(5.0), index=idx, name="rf")
    store = StageStore(tmp_path)
    fp = store.write(
        [
            ("03_scores", "scores", frame),
            ("04_eval", "rf", series),
            ("06_verdict", "verdict", {"v": "PASS", "p": 0.01}),
        ],
        meta={
            "spec_hash": "abc",
            "research_clock": "2020-01-07",
            "code": {"commit": "c0ffee"},
        },
    )
    assert len(fp["id"]) == 16
    pd.testing.assert_frame_equal(
        store.get("03_scores", "scores"), frame, check_freq=False
    )
    pd.testing.assert_series_equal(store.get("04_eval", "rf"), series, check_freq=False)
    assert store.get("06_verdict", "verdict") == {"v": "PASS", "p": 0.01}
    assert "identical" in store.check("03_scores", "scores", frame)
    assert "within" in store.check("03_scores", "scores", frame * (1 + 1e-12))
    with pytest.raises(StageMismatch):
        store.check("03_scores", "scores", frame + 1.0)
    with pytest.raises(StageMismatch):
        store.check("06_verdict", "verdict", {"v": "FAIL", "p": 0.01})
    # an ignored key is compared apart: a difference there is reported, never hidden,
    # and it never excuses a difference anywhere else
    drifted = {"v": "PASS", "p": 0.01, "env": {"unknown": ["XLE"]}}
    store2 = StageStore(tmp_path / "env")
    store2.write([("06_verdict", "verdict", drifted)], meta={})
    msg = store2.check(
        "06_verdict",
        "verdict",
        {**drifted, "env": {"unknown": []}},
        ignore=("unknown",),
    )
    assert "environment differs at verdict.env.unknown" in msg
    with pytest.raises(StageMismatch):
        store2.check(
            "06_verdict",
            "verdict",
            {**drifted, "p": 0.02, "env": {"unknown": []}},
            ignore=("unknown",),
        )


def test_content_hash_sees_values_index_and_columns():
    idx = pd.date_range("2020-01-01", periods=3, freq="B")
    a = pd.DataFrame({"A": [1.0, 2.0, 3.0]}, index=idx)
    assert content_hash(a) == content_hash(a.copy())
    assert content_hash(a) != content_hash(a + 1e-9)
    assert content_hash(a) != content_hash(a.rename(columns={"A": "B"}))
    assert content_hash(a) != content_hash(a.shift(1, freq="B"))


# -- screen → stages → replay → notebook → report → check ----------------------


def _screened(ledger, runs):
    m = _manifest()
    out = screen(m, clock=CLOCK, ledger=ledger, bundle=market(), precheck=cleared(m))
    return m, out


def test_screen_writes_stages_that_a_replay_reproduces(ledger, runs):
    m, out = _screened(ledger, runs)
    store = StageStore(run_dir(m))
    rec = store.manifest()
    assert rec["provenance"] == "screen" and rec["research_clock"] == CLOCK
    r = replay_screen(m, CLOCK, bundle=market())
    assert "✓" in store.check("03_scores", "scores", r.scores)
    assert "✓" in store.check("04_eval", "battery", r.battery)
    for name, value in r.eval_frames.items():
        stage = (
            "05_portfolio"
            if name.startswith(("portfolio_", "baseline_portfolio_"))
            else "04_eval"
        )
        assert "✓" in store.check(stage, name, value)
    assert store.get("06_verdict", "verdict")["verdict"] == out["verdict"]


def test_notebook_is_clean_relative_and_fingerprinted(ledger, runs):
    m, _ = _screened(ledger, runs)
    rec = StageStore(run_dir(m)).manifest()
    nb = nbk.clean(
        nbk.screen_notebook(
            "alpha_research/research/signals/planted/signal.yaml", m, rec
        )
    )
    meta = nb.metadata["research_pack"]
    assert (
        meta["fingerprint"] == rec["fingerprint"]["id"]
        and meta["spec_hash"] == m.spec_hash()
    )
    text = json.dumps(nb)
    assert "/Users/" not in text and "/private/" not in text  # the repo is public
    code = [c for c in nb.cells if c.cell_type == "code"]
    assert all(not c.outputs for c in code)
    joined = "\n".join(c.source for c in code)
    for step in (
        "bundle_for(",
        "compute_scores(",
        "daily_ic(",
        "evaluate(",
        "screen_checks(",
        "store.check(",
    ):
        assert step in joined


def test_report_carries_the_fingerprint_and_check_flags_drift(ledger, runs, tmp_path):
    m, _ = _screened(ledger, runs)
    store = StageStore(run_dir(m))
    spec_dir = tmp_path / "spec"
    spec_dir.mkdir()
    (spec_dir / "signal.yaml").write_text(m.to_yaml())
    report = screen_report(m, store, spec_dir=spec_dir)
    fp = store.manifest()["fingerprint"]["id"]
    text = report.read_text()
    assert text.splitlines()[0].startswith(f"<!-- research-pack fingerprint: {fp}")
    assert (spec_dir / "report_assets" / "ic.png").exists()

    nb = nbk.clean(nbk.screen_notebook("spec/signal.yaml", m, store.manifest()))
    import nbformat

    nbformat.write(nb, spec_dir / "notebook.ipynb")
    executed = nbk.clean(nb)
    executed.metadata["research_pack"]["replay_verified"] = True
    nbformat.write(executed, store.run_dir / "notebook.executed.ipynb")
    ok = check_screen(spec_dir / "signal.yaml", ledger=ledger)
    assert ok["ok"], ok["problems"]

    (spec_dir / "report.md").write_text(text.replace(fp, "0" * 16, 1))
    drift = check_screen(spec_dir / "signal.yaml", ledger=ledger)
    assert not drift["ok"] and any(
        "report.md fingerprint" in p for p in drift["problems"]
    )


def _spec_file(folder, signal_id, **over):
    path = folder / signal_id / "signal.yaml"
    path.parent.mkdir()
    path.write_text(_manifest(signal_id=signal_id, **over).to_yaml())
    return path


def _ledger_row(ledger, manifest):
    ledger.record(
        signal_id=manifest.signal_id,
        family=manifest.family,
        spec_hash=manifest.spec_hash(),
        evidence_tier="novel",
        primary_horizon=manifest.primary_horizon,
        research_clock=CLOCK,
        ic_mean=0.01,
        ic_tstat=1.0,
        p_value=0.2,
        bh_adjusted_p=0.2,
        n_family_specs=1,
        verdict="FAIL",
        idea_ids="",
    )


def test_check_all_skips_only_the_spec_that_was_never_run(ledger, runs, tmp_path):
    """A spec that waits for its trial is named and skipped; a recorded one without its
    stages stays red, and so does a spec edited after its trial."""
    from alpha_research.research_pack.__main__ import _targets

    waiting = _spec_file(tmp_path, "waiting")
    recorded = _spec_file(tmp_path, "recorded")
    edited = _spec_file(tmp_path, "edited", primary_horizon=5)
    _ledger_row(ledger, _manifest(signal_id="recorded"))
    _ledger_row(ledger, _manifest(signal_id="edited"))  # the trial used another version

    todo, skipped = _targets(
        [waiting, recorded, edited], None, every=True, ledger=ledger
    )
    assert todo == [(recorded, None), (edited, None)]
    assert skipped == [("waiting", "never run: no trial to check")]
    assert not check_screen(recorded, ledger=ledger)["ok"]
    assert not check_screen(edited, ledger=ledger)["ok"]
    # named on the command line, the spec is checked and says what is missing
    assert _targets([waiting], None, ledger=ledger) == ([(waiting, None)], [])
    assert "no saved stages" in check_screen(waiting, ledger=ledger)["problems"][0]


@pytest.mark.parametrize(
    "trace",
    ["report.md", "notebook.ipynb", "failtest.md", "failtest.json"]
    + ["run folder", "old run folder", "dry-run folder"],
)
def test_any_trace_of_a_run_keeps_the_spec_in_the_check(ledger, runs, tmp_path, trace):
    from alpha_research.research_pack.__main__ import never_run

    _ledger_row(ledger, _manifest(signal_id="another"))
    spec = _spec_file(tmp_path, "waiting")
    assert never_run(spec, "screen", ledger=ledger)

    current = run_dir(_manifest(signal_id="waiting"))
    folders = {
        "run folder": current,
        "old run folder": current.parent / "0123abcd",
        "dry-run folder": runs / "_dry" / "waiting" / current.name,
    }
    if trace in folders:
        folders[trace].mkdir(parents=True)
    else:
        (spec.parent / trace).write_text("x")
    assert not never_run(spec, "screen", ledger=ledger)
    assert not check_screen(spec, ledger=ledger)["ok"]


def test_doubt_keeps_the_spec_in_the_check(ledger, runs, tmp_path):
    from alpha_research.research_pack.__main__ import never_run

    class Broken:
        def family_summary(self, family=None):
            raise RuntimeError("locked")

    spec = _spec_file(tmp_path, "waiting")
    assert not never_run(spec, "screen", ledger=Broken())
    assert not never_run(
        spec, "screen", ledger=ledger
    )  # an empty ledger proves nothing
    _ledger_row(ledger, _manifest(signal_id="another"))
    assert never_run(spec, "screen", ledger=ledger)
    spec.write_text("not: a spec")
    assert not never_run(spec, "screen", ledger=ledger)
