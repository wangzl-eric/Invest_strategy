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


SUPPORTED = "checked. Economically supported: yes, hedgers pay for speed"


def _all_ok(items=CHECKLIST):
    return [
        {
            "item": i,
            "result": "ok",
            "detail": SUPPORTED if i == "economic_case" else "checked",
        }
        for i in items
    ]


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
    ok = _all_ok()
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
    ok = _all_ok()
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
            [f for f in _all_ok() if f["item"] != "committed"]
            + [{"item": "committed", "result": "hold", "detail": "not pushed"}]
        )
    )
    assert main(["precheck", "write", str(spec), "--findings", str(findings)]) == 0
    assert "hold  committed: not pushed" in capsys.readouterr().out
    assert yaml.safe_load(spec.read_text())["signal_id"] == "planted"


def test_each_schema_keeps_its_own_checklist():
    """UP-21 added ``eda`` (schema 2); DX165 put ``economic_case`` in item 4 (schema 3)."""
    from alpha_research.signals.precheck import (
        CHECKLIST_V1,
        CHECKLIST_V2,
        SCHEMA_VERSION,
        checklist_for,
    )

    assert SCHEMA_VERSION == 3
    assert CHECKLIST_V2 == CHECKLIST_V1 + ("eda",)
    assert CHECKLIST_V1[3] == "prior_power" and CHECKLIST[3] == "economic_case"
    # one item was replaced; the other six are the ones of schema 2, in the same order
    assert CHECKLIST[:3] + CHECKLIST[4:] == CHECKLIST_V2[:3] + CHECKLIST_V2[4:]
    assert [checklist_for(v) for v in (1, 2, 3)] == [
        CHECKLIST_V1,
        CHECKLIST_V2,
        CHECKLIST,
    ]
    m = _manifest()
    kw = dict(checker_session="s", commit="c", pushed=True)
    pc = make_precheck(m, _all_ok(), **kw)
    for version, items in ((1, CHECKLIST_V1), (2, CHECKLIST_V2)):
        old = {
            **pc.model_dump(),
            "schema_version": version,
            "findings": _all_ok(items),
        }
        before = type(pc).model_validate(
            {**old, "checked_at": "2026-12-10T21:23:14+00:00"}
        )
        assert require_clear(m, precheck=before) is before
        # a new check cannot be marked with an old schema to skip the economic case
        for late in ("2026-12-21T00:00:00+08:00", "2027-01-05T09:00:00Z", "", "soon"):
            new = type(pc).model_validate({**old, "checked_at": late})
            with pytest.raises(PrecheckRefused, match="without the economic case"):
                require_clear(m, precheck=new)
    for item in ("eda", "economic_case"):
        with pytest.raises(ValueError, match=item):
            make_precheck(m, [f for f in _all_ok() if f["item"] != item], **kw)
    with pytest.raises(ValueError, match="economic_case"):  # an old list in a new file
        make_precheck(m, _all_ok(CHECKLIST_V2), **kw)
    with pytest.raises(ValueError, match="not on the checklist of schema 3"):
        make_precheck(m, _all_ok(CHECKLIST + ("prior_power",)), **kw)


def test_the_economic_case_is_answered_in_one_line_and_no_is_a_hold(
    spec, ledger, tmp_path
):
    def found(detail, result="ok"):
        rest = [f for f in _all_ok() if f["item"] != "economic_case"]
        return rest + [{"item": "economic_case", "result": result, "detail": detail}]

    m = _manifest()
    kw = dict(checker_session="s", commit="c", pushed=True)
    for detail in (
        "the thesis reads well",  # no answer
        "Economically supported: maybe",
        "Economically supported: yes. Economically supported: no",
    ):
        with pytest.raises(ValueError, match="answers one line"):
            make_precheck(m, found(detail), **kw)
    for bare in (
        "Economically supported: yes",
        "Economically supported: yes.",
        "The chain is written and says who pays. Economically supported: yes, ok",
        "Economically supported: no",
    ):
        with pytest.raises(ValueError, match="gives the reason after its answer"):
            make_precheck(m, found(bare, "hold" if "no" in bare[-3:] else "ok"), **kw)
    chinese = "Economically supported: yes，生产商必须锁价，一直付钱"
    assert make_precheck(m, found(chinese), **kw).status == "clear"
    no = "Economically supported: no, nobody is named who would pay"
    with pytest.raises(ValueError, match="is a hold"):
        make_precheck(m, found(no), **kw)
    # a checker may also hold a supported idea, for instance when the chain is not written
    assert make_precheck(m, found(SUPPORTED, "hold"), **kw).status == "hold"

    held = make_precheck(m, found(no, "hold"), spec_path=spec, **kw)
    _save(held, spec)
    with pytest.raises(PrecheckRefused, match="on hold.*economic_case"):
        _screen(spec, ledger, tmp_path)
    _untouched(ledger)


def test_the_other_gates_before_a_trial_are_where_they_were(
    live_factory_config, spec, ledger, tmp_path
):
    """DX165 removes one number. The thesis, the EDA item, honest n_trials, the family bar,
    the weekly cap and the independent pre-check hold as before."""
    from alpha_research.lead import plan as lp

    # the independent pre-check, the EDA item and n_trials
    for item in ("eda", "n_trials", "thesis_match"):
        _save(cleared(spec, hold=[item]), spec)
        with pytest.raises(PrecheckRefused, match=f"on hold.*{item}"):
            _screen(spec, ledger, tmp_path)
    # the thesis
    bare = tmp_path / "bare" / "signal.yaml"
    bare.parent.mkdir()
    bare.write_text(_manifest(thesis=None).to_yaml())
    _save(cleared(bare), bare)
    with pytest.raises(SystemExit, match="no thesis block"):
        main(["screen", str(bare)])
    _untouched(ledger)
    # the family bar and the weekly trial budget
    assert live_factory_config.quick_screen_p_max() == pytest.approx(0.067)
    assert (
        lp.DEFAULT_TRIAL_CAP == 3
    )  # and test_next_goal_skips_trials_once_the_cap_is_used
