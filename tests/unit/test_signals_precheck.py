"""UP-15 Check A (DX29): a recorded trial needs a clear pre-check for the spec as it is now."""

import json

import pytest
import yaml

from alpha_research.signals.__main__ import main
from alpha_research.signals.ledger import SignalLedger
from alpha_research.signals.precheck import (
    CHECKLIST,
    PrecheckMissing,
    PrecheckRefused,
    make_precheck,
    precheck_path,
    require_clear,
    write_precheck,
)
from alpha_research.signals.screen import screen
from alpha_research.signals.spec import SignalManifest
from tests.unit.signal_fixtures import TICKERS, cleared, market
from tests.unit.test_signals_condition import _run as run_condition
from tests.unit.test_signals_condition import _write_spec
from tests.unit.test_strategy_thesis import GOOD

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
            "thesis": GOOD,
            **over,
        }
    )


@pytest.fixture
def ledger(test_db):
    return SignalLedger(session=test_db)


@pytest.fixture
def spec(tmp_path):
    path = tmp_path / "planted" / "signal.yaml"
    path.parent.mkdir()
    path.write_text(_manifest().to_yaml())
    return path


def _screen(target, ledger, tmp_path, **kw):
    return screen(
        target,
        clock=CLOCK,
        ledger=ledger,
        root=tmp_path / "runs",
        bundle=market(),
        **kw,
    )


def _save(pc, spec_path):
    precheck_path(spec_path).write_text(pc.model_dump_json())


def _untouched(ledger):
    assert ledger.family_summary().empty  # refused before any ledger row


# ------------------------------------------------------------------- the gate


def test_recorded_screen_without_a_precheck_is_refused(spec, ledger, tmp_path):
    with pytest.raises(PrecheckMissing):
        _screen(spec, ledger, tmp_path)
    with pytest.raises(PrecheckMissing, match="in-memory"):
        _screen(_manifest(), ledger, tmp_path)
    _untouched(ledger)
    assert not (tmp_path / "runs").exists()  # nothing computed or written


def test_recorded_screen_on_hold_is_refused(spec, ledger, tmp_path):
    _save(cleared(spec, hold=["look_ahead"]), spec)
    with pytest.raises(PrecheckRefused, match="on hold.*look_ahead"):
        _screen(spec, ledger, tmp_path)
    _untouched(ledger)


def test_clear_for_another_spec_hash_is_refused(spec, ledger, tmp_path):
    other = _manifest(params={"sign": -1.0})
    assert other.spec_hash() != _manifest().spec_hash()
    _save(cleared(other), spec)
    with pytest.raises(PrecheckRefused, match="spec is now"):
        _screen(spec, ledger, tmp_path)
    with pytest.raises(PrecheckRefused, match="spec is now"):
        _screen(_manifest(), ledger, tmp_path, precheck=cleared(other))
    _untouched(ledger)


def test_edits_outside_the_hash_still_need_a_new_check(spec, ledger, tmp_path):
    _save(cleared(spec), spec)
    # n_trials is outside the spec hash but the checker judged it
    spec.write_text(_manifest(n_trials=2).to_yaml())
    assert _manifest(n_trials=2).spec_hash() == _manifest().spec_hash()
    with pytest.raises(PrecheckRefused, match="n_trials"):
        _screen(spec, ledger, tmp_path)
    # a prose edit (header comment) changes the file the checker read
    spec.write_text("# edited after the check\n" + _manifest().to_yaml())
    with pytest.raises(PrecheckRefused, match="file changed"):
        _screen(spec, ledger, tmp_path)
    _untouched(ledger)


def test_matching_clear_runs_and_is_recorded(spec, ledger, tmp_path):
    _save(cleared(spec), spec)
    out = _screen(spec, ledger, tmp_path)
    assert out["verdict"] == "PASS" and out["ledger"]["recorded"]
    assert out["precheck"]["status"] == "clear"
    assert out["precheck"]["checker_session"] == "test-checker"
    assert len(ledger.family_summary()) == 1


def test_unrecorded_run_needs_no_precheck(spec, ledger, tmp_path):
    out = _screen(spec, ledger, tmp_path, record=False)
    assert out["verdict"] == "PROVISIONAL" and out["precheck"] is None
    _untouched(ledger)


# ------------------------------------------------------- conditional screen


def test_recorded_condition_needs_a_clear_precheck(ledger, tmp_path):
    path = _write_spec(tmp_path)
    from alpha_research.signals.condition import condition

    kw = dict(clock=CLOCK, ledger=ledger, require_commit=False)
    with pytest.raises(PrecheckMissing):
        condition(path, **kw)
    _save(cleared(path, hold=["n_trials"]), path)
    with pytest.raises(PrecheckRefused, match="on hold"):
        condition(path, **kw)
    stale = cleared(path)
    _write_spec(tmp_path, x={**_x_rule(), "rule": {**_x_rule()["rule"], "level": 0.7}})
    with pytest.raises(PrecheckRefused, match="spec is now"):
        condition(path, precheck=stale, **kw)
    _untouched(ledger)

    _save(cleared(path), path)  # beside the spec: picked up without precheck=
    out = run_condition(path, ledger, tmp_path, precheck=None)
    assert out["ledger"]["recorded"] and out["precheck"]["status"] == "clear"
    dry = run_condition(path, ledger, tmp_path, record=False)
    assert dry["precheck"] is None


def _x_rule():
    from tests.unit.test_signals_condition import _x

    return _x()


# ------------------------------------------------------------ the file itself


def test_precheck_must_answer_every_item_and_agree_with_its_findings():
    m = _manifest()
    ok = [{"item": i, "result": "ok", "detail": "checked"} for i in CHECKLIST]
    kw = dict(checker_session="s", commit="c", pushed=True)
    assert make_precheck(m, ok, **kw).status == "clear"
    assert (
        make_precheck(m, ok[:-1] + [{**ok[-1], "result": "hold"}], **kw).status
        == "hold"
    )
    with pytest.raises(ValueError, match="without a finding"):
        make_precheck(m, ok[1:], **kw)
    with pytest.raises(ValueError, match="detail"):
        make_precheck(m, ok[:-1] + [{**ok[-1], "detail": " "}], **kw)
    with pytest.raises(ValueError, match="checker_session"):
        make_precheck(m, ok, **{**kw, "checker_session": " "})
    pc = make_precheck(m, ok, **kw)
    with pytest.raises(ValueError, match="status 'clear' with hold"):
        type(pc).model_validate(
            {
                **pc.model_dump(),
                "findings": [
                    {**f, "result": "hold"} for f in pc.model_dump()["findings"]
                ],
            }
        )
    assert require_clear(m, precheck=pc) is pc


def test_a_broken_precheck_file_is_refused(spec, ledger, tmp_path):
    precheck_path(spec).write_text(json.dumps({"status": "clear"}))
    with pytest.raises(PrecheckRefused, match="not a valid pre-check"):
        _screen(spec, ledger, tmp_path)
    _untouched(ledger)


def test_writer_never_clears_an_uncommitted_spec_but_records_a_hold(spec):
    before = spec.read_bytes()
    ok = [{"item": i, "result": "ok", "detail": "checked"} for i in CHECKLIST]
    with pytest.raises(PrecheckRefused, match="cannot clear"):
        write_precheck(spec, ok)  # tmp_path is outside the repository
    assert not precheck_path(spec).exists()
    held = [f for f in ok if f["item"] != "committed"] + [
        {"item": "committed", "result": "hold", "detail": "not committed"}
    ]
    out = write_precheck(spec, held, checker_session="checker-1")
    data = json.loads(out.read_text())
    assert data["status"] == "hold" and data["commit"] == "" and not data["pushed"]
    assert data["spec_hash"] == _manifest().spec_hash()
    assert spec.read_bytes() == before  # the checker never edits the spec


def test_cli_refuses_a_recorded_screen_and_shows_status(
    spec, tmp_path, capsys, monkeypatch, ledger
):
    import alpha_research.signals.__main__ as cli

    monkeypatch.setattr(cli, "_signal_ledger", lambda: ledger)
    with pytest.raises(SystemExit, match="(?s)refused: .*spec-check"):
        main(["screen", str(spec)])
    assert main(["precheck", "show", str(spec)]) == 1
    _save(cleared(spec), spec)
    assert main(["precheck", "show", str(spec)]) == 0
    assert capsys.readouterr().out.splitlines()[-1].startswith("CLEAR  signal planted")
    findings = tmp_path / "findings.json"
    findings.write_text(
        json.dumps(
            [
                {"item": i, "result": "ok", "detail": "fine"}
                for i in CHECKLIST
                if i != "committed"
            ]
            + [{"item": "committed", "result": "hold", "detail": "not pushed"}]
        )
    )
    assert main(["precheck", "write", str(spec), "--findings", str(findings)]) == 0
    assert "hold  committed: not pushed" in capsys.readouterr().out
    assert yaml.safe_load(spec.read_text())["signal_id"] == "planted"


def test_schema_2_needs_the_eda_item_and_schema_1_files_still_load():
    """UP-21 (DX42): item 7 ``eda`` from schema 2; older pre-checks keep their six items."""
    from alpha_research.signals.precheck import (
        CHECKLIST_V1,
        SCHEMA_VERSION,
        checklist_for,
    )

    assert SCHEMA_VERSION == 2 and CHECKLIST == CHECKLIST_V1 + ("eda",)
    assert checklist_for(1) == CHECKLIST_V1
    m = _manifest()
    kw = dict(checker_session="s", commit="c", pushed=True)
    six = [{"item": i, "result": "ok", "detail": "checked"} for i in CHECKLIST_V1]
    with pytest.raises(ValueError, match="eda"):
        make_precheck(m, six, **kw)
    pc = make_precheck(
        m, six + [{"item": "eda", "result": "ok", "detail": "not required"}], **kw
    )
    old = {**pc.model_dump(), "schema_version": 1, "findings": six}
    assert type(pc).model_validate(old).status == "clear"
