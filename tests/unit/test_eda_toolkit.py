"""EDA toolkit (UP-21, DX42): panels, checks, report, predictive looks, gate, scaffold."""

from __future__ import annotations

import json
import types

import numpy as np
import pandas as pd
import pytest

from alpha_research.quant_data.pit import as_of
from alpha_research.signals.ledger import EDA_LOOK_VERDICT, SignalLedger
from knowledge.shared.eda import checks as C
from knowledge.shared.eda import panels as P
from knowledge.shared.eda import predictive as PR
from knowledge.shared.eda import report as R
from knowledge.shared.eda.__main__ import main as eda_main
from knowledge.shared.eda.blank_rows import blank_row_lines, scan
from knowledge.shared.eda.data import (
    CutoffError,
    check_clock,
    cutoff,
    load_cash,
    load_fred,
    train_end,
)
from knowledge.shared.eda.events import load_events
from knowledge.shared.eda.gate import REPO, eda_required, failure_conditions
from knowledge.shared.eda.stats import mean_nw, ols_hac, row_spearman

pytestmark = pytest.mark.unit


@pytest.fixture
def panel():
    rng = np.random.default_rng(0)
    idx = pd.bdate_range("2015-01-01", "2020-12-31")
    ret = pd.DataFrame(
        rng.normal(0, 0.01, (len(idx), 6)), index=idx, columns=list("ABCDEF")
    )
    close = 100 * (1 + ret).cumprod()
    return ret, close


# ------------------------------------------------------------------ data / cutoff


def test_cutoff_is_fixed_2025_09_30():
    assert cutoff() == pd.Timestamp("2025-09-30")


def test_clock_past_cutoff_refused():
    with pytest.raises(CutoffError):
        check_clock("2025-10-15")
    assert check_clock("2025-06-30") == pd.Timestamp("2025-06-30")


def test_train_end_is_the_fixed_split_date():
    # DX52: a P7 look stops at the train end of the DX43 split, inside the cutoff
    assert train_end() == pd.Timestamp("2021-12-31")
    assert train_end() < cutoff()


# ------------------------------------------------------------------ FRED values on trading days (G129)

#: Fri 5 Jan 2024 to Wed 10 Jan
SESSIONS = pd.DatetimeIndex(["2024-01-05", "2024-01-08", "2024-01-09", "2024-01-10"])
#: The bill rate and the VIX as the lake dates them, one day after the close: Friday's values
#: on Saturday the 6th, and on Monday the 8th only the VIX is published (dated the 9th).
FRED = pd.DataFrame(
    {"DTB3": [5.0, 5.2, np.nan, 5.3], "VIXCLS": [13.0, 14.0, 15.0, 16.0]},
    index=pd.DatetimeIndex(["2024-01-05", "2024-01-06", "2024-01-09", "2024-01-10"]),
)
KNOWN = [5.0, 5.2, 5.2, 5.3]  # the bill rate an investor knew on each session

#: Closed EDAs with such a line: their recorded numbers stay, and the sizes are in
#: STRATEGY_TRACKER.md, 2026-12-13, G129. The last file repeats the line to count the days.
KNOWN_WITH_BLANKS = {
    "knowledge/studies/2026-12-09_eda_etf_yield_carry/checks.py",  # IDEA-083
    "knowledge/studies/2026-12-11_eda_tail-hedge/checks.py",  # IDEA-085
    "knowledge/studies/2026-12-11_eda_vol_scale_6040/checks.py",  # IDEA-087
    "scripts/g129_blank_rate_days.py",
}


@pytest.fixture
def lake(monkeypatch):
    """``load_fred`` reads FRED above, only the series it asks for."""

    def load_bundle(inputs, research_clock, start):
        rows = FRED[inputs[0].ids].dropna(how="all")
        return types.SimpleNamespace(data={"fred": {"value": rows}})

    monkeypatch.setattr("alpha_research.signals.bundle.load_bundle", load_bundle)


def test_as_of_gives_the_last_published_value_where_both_short_forms_lose_one():
    seen = as_of(FRED, SESSIONS)
    assert seen["DTB3"].tolist() == KNOWN
    assert seen["VIXCLS"].tolist() == [13.0, 14.0, 15.0, 16.0]
    assert as_of(FRED["DTB3"], SESSIONS).tolist() == KNOWN
    # by label: Tuesday is blank, so fillna(0) pays no interest
    by_label = FRED["DTB3"].reindex(SESSIONS, method="ffill")
    assert by_label.isna().tolist() == [False, False, True, False]
    # sessions first: Friday's 5.2 is lost, Monday and Tuesday show Thursday's 5.0
    assert FRED["DTB3"].reindex(SESSIONS).ffill().tolist() == [5.0, 5.0, 5.0, 5.3]


def test_as_of_is_blank_before_the_first_value():
    days = pd.DatetimeIndex(["2024-01-03", "2024-01-08"])
    seen = as_of(FRED["DTB3"], days)
    assert np.isnan(seen.iloc[0]) and seen.iloc[1] == 5.2


def test_load_fred_on_trading_days_and_load_cash(lake):
    both = ["DTB3", "VIXCLS"]
    assert load_fred(both)["DTB3"].isna().sum() == 1  # one row a date, as stored
    assert load_fred(both, on=SESSIONS)["DTB3"].tolist() == KNOWN
    np.testing.assert_allclose(load_cash(SESSIONS), np.array(KNOWN) / 100 / 252)
    with pytest.raises(CutoffError, match="after the clock 2024-01-09"):
        load_cash(SESSIONS, clock="2024-01-09")


@pytest.mark.parametrize(
    "source, lines",
    [
        # IDEA-085: no interest on 126 sessions
        (
            'fred = load_fred(["VIXCLS", "DTB3"])\n'
            'cash = (fred["DTB3"].reindex(days, method="ffill") / 100 / 252).fillna(0.0)',
            [2],
        ),
        ('b = D.load_fred(IDS)["DTB3"]\nx = b.reindex(days, method="pad")', [2]),
        ('x = ctx.fred["VIXCLS"].reindex(days, method="ffill")', [1]),
        ('x = bundle.macro()["DTB3"].reindex(days, method="ffill")', [1]),
        # no blank rows: one series, aligned by the loader, blanks dropped, not FRED
        ('f = load_fred(["DTB3"])\nx = f["DTB3"].reindex(days, method="ffill")', []),
        ("f = load_fred(IDS, on=days)\nx = f.reindex(me, method='ffill')", []),
        ('x = ctx.fred["DTB3"].dropna().reindex(days, method="ffill")', []),
        ('x = prices.reindex(days, method="ffill")', []),
    ],
)
def test_blank_rows_are_found_in_a_script(source, lines):
    assert blank_row_lines(source) == lines


def test_eda_run_refuses_a_folder_that_copies_blank_rows(tmp_path, capsys):
    (tmp_path / "checks.py").write_text(
        "raise AssertionError('the checks ran')\n"
        'x = ctx.fred["DTB3"].reindex(days, method="ffill")\n'
    )
    assert eda_main(["run", str(tmp_path)]) == 2
    err = capsys.readouterr().err
    assert "checks.py: line 2" in err and "load_cash(days)" in err


def test_no_other_script_copies_blank_rows():
    roots = ("alpha_research", "core", "dashboard", "knowledge", "scripts")
    found = scan(f for root in roots for f in sorted((REPO / root).rglob("*.py")))
    assert {f.relative_to(REPO).as_posix() for f in found} == KNOWN_WITH_BLANKS


def test_events_before_cutoff():
    ev = load_events()
    assert len(ev) >= 15 and (pd.to_datetime(ev["date"]) <= cutoff()).all()


# ------------------------------------------------------------------ stats


def test_ols_hac_recovers_slope():
    rng = np.random.default_rng(1)
    x = rng.normal(size=2000)
    y = 0.5 * x + rng.normal(scale=0.5, size=2000)
    fit = ols_hac(y, np.column_stack([np.ones_like(x), x]), lags=5)
    assert abs(fit["beta"][1] - 0.5) < 0.05 and fit["se"][1] > 0


def test_mean_nw_and_row_spearman(panel):
    ret, _ = panel
    ic = row_spearman(ret, ret)
    assert np.allclose(ic.dropna(), 1.0)
    r = mean_nw(
        pd.Series(np.full(500, 0.1) + np.random.default_rng(2).normal(0, 0.01, 500)),
        lags=5,
    )
    assert r["t"] > 10


# ------------------------------------------------------------------ panels


def test_p1_audit_flags_gap_and_duplicate(panel):
    ret, close = panel
    bad = close.copy()
    bad.iloc[100:130, 0] = np.nan
    bad["F"] = bad["E"]
    out = P.audit({"close": bad}, score=ret.rolling(21).mean())
    cov = out["inputs"]["close"]["coverage"]
    assert (
        cov.loc["A", "interior_missing"] == 30 and cov.loc["B", "interior_missing"] == 0
    )
    assert ("E", "F") in [
        tuple(sorted(d)) for d in out["inputs"]["close"]["duplicates"]
    ]
    acf = P.acf(ret["A"])
    assert set(acf.index) == {1, 5, 21, 63}


def test_p4_breaks_find_a_mean_shift():
    rng = np.random.default_rng(3)
    s = pd.Series(
        np.r_[rng.normal(0, 1, 800), rng.normal(1.5, 1, 800)],
        index=pd.bdate_range("2010-01-01", periods=1600),
    )
    out = P.mean_breaks(s, max_breaks=2, min_size=252)
    assert out["breaks"], out
    assert abs((pd.Timestamp(out["breaks"][0]) - s.index[800]).days) < 120


def test_p5_rank_persistence_high_for_slow_score(panel):
    ret, _ = panel
    slow = ret.rolling(252).mean()
    rp = P.rank_persistence(slow, lags=(1, 21))
    assert rp.iloc[0].mean() > 0.9


def test_p8_redundancy_detects_copy(panel):
    ret, close = panel
    vol = P.trailing_vol(ret, 63)
    out = P.redundancy(vol * 2 + 0.0, {"vol": vol, "mom": P.momentum_12_1(close)})
    tab = out["table"]
    assert tab.loc["vol"].iloc[0] > 0.99
    assert out["residual_share_mean"] < 0.05


# ------------------------------------------------------------------ checks + report


def _module():
    mod = types.ModuleType("card_checks")

    @C.eda_check(
        link="who", implication="leaders persist", refuted_if="rank corr < 0.2"
    )
    def persist(ctx):
        return C.Outcome("holds", {"rho": 0.61}, "stable")

    @C.eda_check(
        link="failure:vix_high",
        implication="breaks in stress",
        refuted_if="no difference",
    )
    def stress(ctx):
        return C.Outcome("refuted", {"diff": 0.0})

    @C.eda_check(link="trace", implication="boom", refuted_if="-", post_hoc=True)
    def boom(ctx):
        raise RuntimeError("bad data")

    mod.persist, mod.stress, mod.boom = persist, stress, boom
    return mod


def test_eda_check_rejects_bad_link():
    with pytest.raises(ValueError):
        C.eda_check(link="vibes", implication="x", refuted_if="y")


def test_run_checks_and_table(tmp_path):
    results = C.run_checks(_module(), ctx=None)
    assert [r.status for r in results] == ["holds", "refuted", "error"]
    table = R.implication_table(results)
    assert (
        "**Failure rows refuted by their own line (read each row for which way it was asked):** stress (vix_high)"
        in table
    )
    assert "Post hoc" in table and "`persist`" in table
    (tmp_path / "eda.md").write_text(f"x\n{R.START}\nPLACEHOLDER\n{R.END}\ny\n")
    R.write_results(results, tmp_path)
    assert "PLACEHOLDER" not in (tmp_path / "eda.md").read_text()
    assert json.loads((tmp_path / R.RESULTS_FILE).read_text())[2]["status"] == "error"


def test_plan_rows_reads_template():
    from knowledge.shared.eda.scaffold import TEMPLATES

    rows = R.plan_rows(TEMPLATES / "eda_plan.md")
    assert [r["link"] for r in rows][:4] == ["who", "pressure", "trace", "returns"]


# ------------------------------------------------------------------ predictive (P7)


def _plan(
    tmp_path,
    looks=(
        "P7-1: does skew rank predict 21d return, horizon 21 sessions, cross_sectional",
    ),
):
    p = tmp_path / "eda_plan.md"
    p.write_text(
        "# plan\n\n## 4. P7 predictive looks\n\n"
        + "\n".join(f"- {x}" for x in looks)
        + "\n"
    )
    return p


def _look(i=1, h=21):
    return PR.Look(
        card="IDEA-999",
        look_id=f"P7-{i}",
        family="test_family_eda",
        evidence_tier="novel",
        horizon=h,
        question="q",
    )


def test_declared_looks(tmp_path):
    assert PR.declared_looks(_plan(tmp_path)) == {
        "P7-1": "does skew rank predict 21d return, horizon 21 sessions, cross_sectional"
    }


def test_forward_returns_start_next_session():
    r = pd.DataFrame(
        {"A": [0.1, 0.2, 0.3, 0.4]}, index=pd.bdate_range("2020-01-01", periods=4)
    )
    f = PR.forward_returns(r, 2)
    assert f.iloc[0, 0] == pytest.approx(1.2 * 1.3 - 1)


def test_run_look_records_once_and_caps(tmp_path, panel, test_db):
    ret, _ = panel
    ledger = SignalLedger(session=test_db)
    plan = _plan(tmp_path, [f"P7-{i}: q{i}" for i in range(1, 5)])
    score = ret.rolling(63).mean()
    kw = dict(
        plan_path=plan, ledger=ledger, require_committed=False, clock="2020-12-31"
    )

    with pytest.raises(PR.LookRefused):
        PR.run_look(_look(9), score, ret, **kw)  # not declared
    out = PR.run_look(_look(1), score, ret, **kw)
    assert out["recorded"] and out["n_family_specs"] == 1
    with pytest.raises(PR.LookRefused):
        PR.run_look(_look(1), score, ret, **kw)  # never repeated
    PR.run_look(_look(2, 5), score, ret, **kw)
    PR.run_look(_look(3, 63), score, ret, **kw)
    with pytest.raises(PR.LookRefused):
        PR.run_look(_look(4), score, ret, **kw)  # cap of three
    rows = PR.card_looks("IDEA-999", ledger)
    assert len(rows) == 3 and set(rows["verdict"]) == {EDA_LOOK_VERDICT}
    assert len(json.loads((tmp_path / PR.LOOKS_FILE).read_text())) == 3


def test_run_look_refuses_uncommitted_plan(tmp_path, panel, test_db):
    ret, _ = panel
    with pytest.raises(PR.LookRefused, match="must be committed"):
        PR.run_look(
            _look(1),
            ret,
            ret,
            plan_path=_plan(tmp_path),
            ledger=SignalLedger(session=test_db),
        )


# ---- DX52: a look reads the training period only


@pytest.fixture
def long_panel():
    """Returns from 2015 to 2023: two years past the train end."""
    rng = np.random.default_rng(5)
    idx = pd.bdate_range("2015-01-01", "2023-12-29")
    return pd.DataFrame(
        rng.normal(0, 0.01, (len(idx), 6)), index=idx, columns=list("ABCDEF")
    )


def test_look_clock_is_the_train_end_and_never_later():
    assert PR.look_clock() == pd.Timestamp("2021-12-31")
    assert PR.look_clock("2020-06-30") == pd.Timestamp("2020-06-30")
    assert PR.look_clock("2021-12-31") == pd.Timestamp("2021-12-31")
    # inside the exploratory cutoff, but past the training period
    for later in ("2022-01-03", "2025-09-30"):
        with pytest.raises(PR.LookRefused, match="training period only"):
            PR.look_clock(later)


def test_run_look_refuses_a_later_clock_recorded_or_dry(tmp_path, long_panel, test_db):
    ledger = SignalLedger(session=test_db)
    score = long_panel.rolling(63).mean()
    for record in (True, False):
        with pytest.raises(PR.LookRefused, match="training period only"):
            PR.run_look(
                _look(1),
                score,
                long_panel,
                plan_path=_plan(tmp_path),
                ledger=ledger,
                require_committed=False,
                clock="2023-12-29",
                record=record,
            )
    assert ledger.family_summary().empty  # refused before anything was written
    assert not (tmp_path / PR.LOOKS_FILE).exists()
    assert "override" not in PR.run_look.__kwdefaults__  # no way round the window


def test_run_look_never_reads_past_the_train_end(tmp_path, long_panel, test_db):
    ret = long_panel
    after = ret.index > train_end()
    assert after.sum() > 400
    # the same history to 2021-12-31, a different one after it
    other = ret.copy()
    other.loc[after] = -3.0 * ret.loc[after].to_numpy()[::-1]
    kw = dict(plan_path=_plan(tmp_path), require_committed=False)

    a = PR.run_look(_look(1), ret.rolling(63).mean(), ret, record=False, **kw)
    b = PR.run_look(_look(1), other.rolling(63).mean(), other, record=False, **kw)
    assert a["research_clock"] == "2021-12-31" and a["sample"] == "train"
    assert a["train_end"] == "2021-12-31"
    assert (a["ic_mean"], a["t"], a["n"]) == (b["ic_mean"], b["t"], b["n"])
    # the last label ends on or before the train end: h sessions short of it
    assert a["n"] == len(ret.index[~after]) - _look(1).horizon - 62

    ledger = SignalLedger(session=test_db)
    out = PR.run_look(_look(1), ret.rolling(63).mean(), ret, ledger=ledger, **kw)
    rows = PR.card_looks("IDEA-999", ledger)
    assert out["recorded"] and list(rows["research_clock"]) == ["2021-12-31"]
    assert PR.late_looks(rows).empty
    saved = json.loads((tmp_path / PR.LOOKS_FILE).read_text())
    assert saved[0]["sample"] == "train" and saved[0]["train_end"] == "2021-12-31"


def test_run_look_refuses_a_card_with_no_training_data(tmp_path, long_panel, test_db):
    late = long_panel.loc["2022-01-03":]
    ledger = SignalLedger(session=test_db)
    with pytest.raises(PR.LookRefused, match="no data on or before 2021-12-31"):
        PR.run_look(
            _look(1),
            late.rolling(63).mean(),
            late,
            plan_path=_plan(tmp_path),
            ledger=ledger,
            require_committed=False,
        )
    assert ledger.family_summary().empty


def _ledger_look(ledger, look_id, clock):
    ledger.record(
        signal_id=f"eda:IDEA-070:{look_id}",
        family="defensive_vol",
        spec_hash=(look_id[-1] * 64),
        evidence_tier="novel",
        primary_horizon=21,
        research_clock=clock,
        ic_mean=0.01,
        ic_tstat=0.5,
        p_value=0.31,
        verdict=EDA_LOOK_VERDICT,
        idea_ids="IDEA-070",
    )


def test_late_looks_names_the_rows_past_the_train_end(test_db):
    ledger = SignalLedger(session=test_db)
    assert PR.late_looks(PR.card_looks("IDEA-070", ledger)).empty
    _ledger_look(ledger, "P7-1", "2021-12-31")
    _ledger_look(ledger, "P7-2", "2025-09-30")
    _ledger_look(ledger, "P7-3", "not a date")
    late = PR.late_looks(PR.card_looks("IDEA-070", ledger))
    assert sorted(late["signal_id"]) == ["eda:IDEA-070:P7-2", "eda:IDEA-070:P7-3"]


def test_audit_ignores_eda_looks(test_db):
    from alpha_research.audit import sources

    SignalLedger(session=test_db).record(
        signal_id="eda:IDEA-999:P7-1",
        family="f",
        spec_hash="h" * 64,
        evidence_tier="novel",
        primary_horizon=21,
        research_clock="2020-12-31",
        verdict=EDA_LOOK_VERDICT,
        idea_ids="IDEA-999",
    )
    import inspect

    assert "EDA_LOOK_VERDICT" in inspect.getsource(sources.read_ledger)


# ------------------------------------------------------------------ gate


CARD = """### IDEA-070 — Test card
*card:* tradable via `SPY` · evidence tier `novel` · family `defensive_vol` · role `alpha`
**Thesis.**
*When it fails:*
  - vol spikes — proxy `vix_high`
  - crowding — unmeasurable
"""


def test_gate_rules_from_card():
    assert eda_required("IDEA-070", CARD)
    assert not eda_required("IDEA-058", CARD.replace("IDEA-070", "IDEA-058"))
    assert not eda_required("IDEA-070", CARD.replace("role `alpha`", "role `method`"))
    # DX106 (2026-12-11): risk cards from IDEA-063 on need an EDA too
    assert eda_required("IDEA-070", CARD.replace("role `alpha`", "role `risk`"))
    assert eda_required("IDEA-070", CARD.replace("role `alpha`", "role `conditioner`"))
    assert not eda_required(
        "IDEA-058",
        CARD.replace("IDEA-070", "IDEA-058").replace("role `alpha`", "role `risk`"),
    )
    assert failure_conditions(CARD) == 2


def test_gate_holds_a_risk_card_without_eda_line(tmp_path):
    from knowledge.shared.eda.gate import gate

    ideas = tmp_path / "IDEAS.md"
    ideas.write_text(CARD.replace("role `alpha`", "role `risk`"))
    res = gate("IDEA-070", ideas=ideas)
    assert res["required"] and res["status"] == "hold"
    ideas.write_text(CARD.replace("role `alpha`", "role `method`"))
    res = gate("IDEA-070", ideas=ideas)
    assert not res["required"] and res["status"] == "ok"


def test_gate_holds_without_eda_line(tmp_path):
    from knowledge.shared.eda.gate import gate

    ideas = tmp_path / "IDEAS.md"
    ideas.write_text(CARD)
    res = gate("IDEA-070", ideas=ideas)
    assert res["status"] == "hold" and "no *eda:* line" in res["findings"][0]["detail"]


def _eda_folder(tmp_path, monkeypatch, n_looks):
    """A card with an EDA folder under a stand-in repo root (nothing is committed)."""
    from knowledge.shared.eda import gate as G

    monkeypatch.setattr(G, "REPO", tmp_path)
    name = "2026-12-01_eda_test_topic"
    folder = tmp_path / "knowledge" / "studies" / name
    folder.mkdir(parents=True)
    (folder / "study.yaml").write_text("kind: eda\ncard: IDEA-070\n")
    (folder / "eda_plan.md").write_text("# plan\n")
    (folder / "eda.md").write_text(
        f"## 7. Predictive looks\n\nPredictive looks: {n_looks}\n"
    )
    (folder / PR.LOOKS_FILE).write_text(json.dumps([{}] * n_looks))
    ideas = tmp_path / "IDEAS.md"
    ideas.write_text(CARD + f"*eda:* 2026-12-01 · [EDA folder](../studies/{name}/)\n")
    return G.gate, ideas


def test_gate_holds_a_look_past_the_train_end(tmp_path, monkeypatch, test_db):
    # DX52: the looks are counted correctly, and one of them read past 2021-12-31
    gate, ideas = _eda_folder(tmp_path, monkeypatch, n_looks=2)
    ledger = SignalLedger(session=test_db)
    _ledger_look(ledger, "P7-1", "2021-12-31")
    _ledger_look(ledger, "P7-2", "2025-09-30")
    res = gate("IDEA-070", ledger=ledger, ideas=ideas)
    holds = [f["detail"] for f in res["findings"] if f["result"] == "hold"]
    late = [d for d in holds if "training period only" in d]
    assert res["status"] == "hold" and len(late) == 1
    assert "eda:IDEA-070:P7-2 (clock 2025-09-30)" in late[0]
    assert "P7-1" not in late[0] and "2021-12-31" in late[0]


def test_gate_accepts_looks_inside_the_training_period(tmp_path, monkeypatch, test_db):
    gate, ideas = _eda_folder(tmp_path, monkeypatch, n_looks=2)
    ledger = SignalLedger(session=test_db)
    _ledger_look(ledger, "P7-1", "2021-12-31")
    _ledger_look(ledger, "P7-2", "2019-06-28")
    res = gate("IDEA-070", ledger=ledger, ideas=ideas)
    details = {f["detail"]: f["result"] for f in res["findings"]}
    assert not any("training period only" in d for d in details)
    assert details["every P7 look stops at the train end 2021-12-31 or earlier"] == "ok"
    assert details[f"2 predictive look(s), ledger = {PR.LOOKS_FILE} = eda.md"] == "ok"


def test_gate_holds_a_look_recorded_under_another_family(
    tmp_path, monkeypatch, test_db
):
    # 2026-12-28: both looks of IDEA-120 went into the ledger as macro_regime, the card says ts_momentum
    gate, ideas = _eda_folder(tmp_path, monkeypatch, n_looks=1)
    ledger = SignalLedger(session=test_db)
    _ledger_look(ledger, "P7-1", "2021-12-31")  # defensive_vol

    def family_lines():
        found = gate("IDEA-070", ledger=ledger, ideas=ideas)["findings"]
        return [
            (f["result"], f["detail"]) for f in found if "card's family" in f["detail"]
        ]

    right = ideas.read_text()
    assert "family `defensive_vol`" in right
    assert [r for r, _ in family_lines()] == ["ok"]
    ideas.write_text(right.replace("family `defensive_vol`", "family `ts_momentum`"))
    ((result, detail),) = family_lines()
    assert result == "hold"
    assert "(ts_momentum)" in detail and "eda:IDEA-070:P7-1 (defensive_vol)" in detail
    ideas.write_text(right.replace("family `defensive_vol`", ""))  # no family at all
    assert [r for r, _ in family_lines()] == ["hold"]


def test_only_the_two_recorded_rows_of_idea_120_are_let_through():
    ids = ["eda:IDEA-120:P7-1", "eda:IDEA-120:P7-2", "eda:IDEA-120:P7-3"]
    rows = pd.DataFrame({"signal_id": ids, "family": "macro_regime"})
    assert list(PR.wrong_family(rows, "ts_momentum")["signal_id"]) == ids[2:]
    # the exception holds the word it was given for, not any other
    rows["family"] = "carry"
    assert list(PR.wrong_family(rows, "ts_momentum")["signal_id"]) == ids
    assert sorted(PR.KNOWN_FAMILY) == ids[:2]


# ------------------------------------------------------------------ scaffold + registry


def test_scaffold_creates_valid_eda_study(tmp_path):
    import yaml

    from knowledge.shared import study_registry as reg
    from knowledge.shared.eda.scaffold import new_eda

    folder = new_eda(
        "IDEA-070", "test_topic", root=tmp_path, date=pd.Timestamp("2026-11-30").date()
    )
    assert {p.name for p in folder.iterdir()} >= {
        "study.yaml",
        "eda_plan.md",
        "checks.py",
        "eda.ipynb",
    }
    meta = yaml.safe_load((folder / "study.yaml").read_text())
    assert meta["kind"] == "eda" and meta["card"] == "IDEA-070"
    assert str(meta["data_cutoff"]) == "2025-09-30"
    plan_text = (folder / "eda_plan.md").read_text()
    assert "{" not in plan_text.split("## 2.")[0]
    compile((folder / "checks.py").read_text(), "checks.py", "exec")
    assert "kind" in reg.OPTIONAL and "eda" in reg.KINDS

    # DX52: both windows are written where the author reads them
    import nbformat as nbf

    from knowledge.shared.eda.gate import _looks_in_md
    from knowledge.shared.eda.scaffold import write_summary_template

    assert "to the exploratory cutoff 2025-09-30" in plan_text
    assert plan_text.count("2021-12-31") == 2 and "{train_end}" not in plan_text
    first_cell = nbf.read(folder / "eda.ipynb", as_version=4).cells[0].source
    assert "2025-09-30" in first_cell and "to 2021-12-31 (DX52)" in first_cell
    md = write_summary_template(folder, "IDEA-070", "test topic")
    assert "P7 looks to 2021-12-31" in md.read_text() and "{" not in md.read_text()
    assert _looks_in_md(md) == 0  # the count line is still the one the gate reads


# ------------------------------------------------------------------ G7: the table from saved results


def _template_md(folder):
    from knowledge.shared.eda.scaffold import TEMPLATES

    fill = {
        "card": "IDEA-070",
        "title": "t",
        "date": "2026-12-11",
        "cutoff": "2025-09-30",
        "train_end": "2021-12-31",
    }
    (folder / "eda.md").write_text((TEMPLATES / "eda.md").read_text().format(**fill))
    return folder / "eda.md"


def _tripwire_module():
    """The same checks as :func:`_module`, each failing the test if it is ever called."""
    mod = _module()
    for name in ("persist", "stress", "boom"):
        fn = getattr(mod, name)

        def called(ctx, _name=name):
            raise AssertionError(f"{_name} was run again")

        called.__eda_check__ = fn.__eda_check__
        setattr(mod, name, called)
    return mod


def test_template_placeholder_is_the_one_the_gate_reads(tmp_path):
    md = _template_md(tmp_path)
    assert R.PLACEHOLDER in md.read_text() and R.table_unfilled(md.read_text())


def test_fill_writes_the_run_table_from_saved_results(tmp_path):
    results = C.run_checks(_module(), ctx=None)
    R.write_results(results, tmp_path)  # no eda.md yet: only the json is written
    md = _template_md(tmp_path)
    R.fill_table(tmp_path)
    assert R.table_text(md.read_text()) == R.implication_table(results)
    assert not R.table_unfilled(md.read_text())
    # writing again gives the same file
    before = md.read_text()
    R.fill_table(tmp_path)
    assert md.read_text() == before


def test_fill_reads_old_results_without_running_a_check(tmp_path):
    # results saved before G7 carry no implication text: it comes from checks.py's
    # declarations, and no check function is called
    results = C.run_checks(_module(), ctx=None)
    R.write_results(results, tmp_path)
    path = tmp_path / R.RESULTS_FILE
    rows = json.loads(path.read_text())
    for r in rows:
        r.pop("implication"), r.pop("refuted_if")
    path.write_text(json.dumps(rows))
    md = _template_md(tmp_path)
    R.fill_table(tmp_path, module=_tripwire_module())
    assert R.table_text(md.read_text()) == R.implication_table(results)
    with pytest.raises(R.FillError, match="cannot be rebuilt"):
        R.fill_table(tmp_path, module=types.ModuleType("empty"))


def test_fill_refuses_without_results_or_markers(tmp_path):
    with pytest.raises(R.FillError, match="does not exist"):
        R.fill_table(tmp_path)
    (tmp_path / "eda.md").write_text("no markers\n")
    R.write_results(C.run_checks(_module(), ctx=None), tmp_path)
    with pytest.raises(R.FillError, match="markers"):
        R.fill_table(tmp_path)


def test_run_and_summary_work_in_either_order(tmp_path):
    from knowledge.shared.eda.scaffold import write_summary_template

    results = C.run_checks(_module(), ctx=None)
    table = R.implication_table(results)
    # run first, then summary (PP-018, PP-140): summary writes the template and fills it
    a = tmp_path / "a"
    a.mkdir()
    R.write_results(results, a)
    md = write_summary_template(a, "IDEA-070", "t")
    assert R.table_text(md.read_text()) == table
    # summary again never puts the placeholder back
    write_summary_template(a, "IDEA-070", "t")
    assert R.table_text(md.read_text()) == table
    # summary first, then run
    b = tmp_path / "b"
    b.mkdir()
    md = write_summary_template(b, "IDEA-070", "t")
    assert R.table_unfilled(md.read_text())
    R.write_results(results, b)
    write_summary_template(b, "IDEA-070", "t")
    assert R.table_text(md.read_text()) == table


def test_cli_fill(tmp_path, capsys):
    from knowledge.shared.eda.__main__ import main

    R.write_results(C.run_checks(_module(), ctx=None), tmp_path)
    assert main(["fill", str(tmp_path)]) == 1  # no eda.md yet
    _template_md(tmp_path)
    assert main(["fill", str(tmp_path)]) == 0
    assert not R.table_unfilled((tmp_path / "eda.md").read_text())


def test_new_scaffolds_eda_md_with_the_markers(tmp_path):
    from knowledge.shared.eda.scaffold import new_eda

    folder = new_eda(
        "IDEA-070", "test_topic", root=tmp_path, date=pd.Timestamp("2026-11-30").date()
    )
    text = (folder / "eda.md").read_text()
    assert R.START in text and R.END in text and R.table_unfilled(text)
    assert not R.is_concluded(text)
    # the first run fills it
    R.write_results(C.run_checks(_module(), ctx=None), folder)
    assert not R.table_unfilled((folder / "eda.md").read_text())


def test_gate_holds_a_concluded_eda_with_the_placeholder(
    tmp_path, monkeypatch, test_db
):
    gate, ideas = _eda_folder(tmp_path, monkeypatch, n_looks=0)
    folder = next((tmp_path / "knowledge" / "studies").iterdir())
    ledger = SignalLedger(session=test_db)
    body = "## 7. Predictive looks\n\nPredictive looks: 0\n"

    def holds(table: str, concluded: bool):
        md = f"## 2.\n\n{R.START}\n{table}\n{R.END}\n\n{body}"
        if concluded:
            md += "\n## 8. Conclusion\n\nRecommendation: close\nConcluded: 2026-12-11\n"
        (folder / "eda.md").write_text(md)
        res = gate("IDEA-070", ledger=ledger, ideas=ideas)
        return [f["detail"] for f in res["findings"] if "placeholder" in f["detail"]]

    found = holds(R.PLACEHOLDER, concluded=True)
    assert len(found) == 1 and f"eda fill {folder.relative_to(tmp_path)}" in found[0]
    assert holds("", concluded=True)
    assert not holds(R.PLACEHOLDER, concluded=False)  # still running: allowed
    assert not holds("| check |\n|---|", concluded=True)


def test_gate_times_the_data_run_by_the_results_file(tmp_path, monkeypatch, test_db):
    # `eda new` now writes eda.md with the plan: the gate times the data by eda_results.json
    import subprocess

    from knowledge.shared.eda import gate as G

    gate, ideas = _eda_folder(tmp_path, monkeypatch, n_looks=0)
    folder = next((tmp_path / "knowledge" / "studies").iterdir())
    real_git = G._git
    monkeypatch.setattr(G, "_git", lambda *a, cwd=None: real_git(*a, cwd=tmp_path))

    def git(*args):
        subprocess.run(["git", *args], cwd=tmp_path, check=True, capture_output=True)

    git("init", "-q")
    git("config", "user.email", "t@example.com")
    git("config", "user.name", "t")
    git("add", "-A")
    git("commit", "-qm", "plan and the scaffolded eda.md")
    ledger = SignalLedger(session=test_db)

    def timing():
        res = gate("IDEA-070", ledger=ledger, ideas=ideas)
        return [f for f in res["findings"] if "data run" in f["detail"]][0]

    found = timing()  # eda.md came with the plan and no data run is committed: hold
    assert found["result"] == "hold" and "(eda.md " in found["detail"]
    (folder / R.RESULTS_FILE).write_text("[]\n")
    git("add", "-A")
    git("commit", "-qm", "data run")
    found = timing()
    assert found["result"] == "ok" and "(eda_results.json " in found["detail"]
