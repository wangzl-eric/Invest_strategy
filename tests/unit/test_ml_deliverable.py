"""Shared ML-backtest deliverable builder (G51): known answers for the statistics and the matched baselines, the
run-folder schema, the intuition requirement (DX85), the pages, G50's rebuild and the lead's backtest check."""

import json
import shutil
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from alpha_research.backtests.reporting.ml_deliverable import events as ev
from alpha_research.backtests.reporting.ml_deliverable import intuition as it
from alpha_research.backtests.reporting.ml_deliverable import ml_metrics as mm
from alpha_research.backtests.reporting.ml_deliverable import page as pg
from alpha_research.backtests.reporting.ml_deliverable import stats as st
from alpha_research.backtests.reporting.ml_deliverable import synthetic
from alpha_research.backtests.reporting.ml_deliverable.schema import (
    SchemaError,
    load_deliverable,
)

pytestmark = pytest.mark.unit

REPO = Path(__file__).resolve().parents[2]
G50 = REPO / "knowledge" / "studies" / "2026-12-04_afml_walkthrough"


# ---------------------------------------------------------------------------
# The shared matched-book function (PP-117, PP-119)
# ---------------------------------------------------------------------------


def test_matched_book_keeps_freed_capital_in_cash():
    ref = np.array([0.01, -0.02, 0.0003])
    rf = np.array([0.0001, 0.0001, 0.0003])
    got = st.matched_book(ref, rf, 0.5)
    assert np.allclose(got, [0.00505, -0.00995, 0.0003])
    assert np.allclose(
        st.matched_book(ref, rf, 0.0), rf
    )  # all cash earns the T-bill exactly
    assert np.allclose(st.matched_book(ref, rf, 1.0), ref)
    # a flat day of the reference (it earned rf) stays rf at any k: the cash yield is not scaled
    assert got[2] == pytest.approx(0.0003, abs=1e-15)
    # the lead's 2026-12-04 error (PP-119): scaling the whole return loses (1 - k) * rf every day
    assert np.allclose(got - 0.5 * ref, 0.5 * rf)


def test_matched_book_negative_beta_and_daily_k():
    ref, rf = np.array([0.02, -0.01]), np.array([0.0002, 0.0002])
    assert np.allclose(
        st.matched_book(ref, rf, -0.5), [0.0002 - 0.5 * 0.0198, 0.0002 + 0.5 * 0.0102]
    )
    assert np.allclose(st.matched_book(ref, rf, np.array([1.0, 0.0])), [0.02, 0.0002])


def test_exposure_ratio():
    assert st.exposure_ratio([0.5, 0.7], [1.0, 1.0]) == pytest.approx(0.6)
    with pytest.raises(ValueError):
        st.exposure_ratio([0.5], [0.0])


# ---------------------------------------------------------------------------
# Statistics: known answers
# ---------------------------------------------------------------------------


def test_sharpe_sortino_hit_rate():
    x = np.array([0.01, -0.01, 0.02, 0.0])
    assert st.sharpe(x) == pytest.approx(x.mean() / x.std(ddof=1) * np.sqrt(252))
    assert st.sortino(x) == pytest.approx(0.005 / np.sqrt(0.0001 / 4) * np.sqrt(252))
    assert st.hit_rate(x) == pytest.approx(2 / 3)  # the flat day is not counted
    assert (
        st.excess_returns([0.0001 + 1e-15], [0.0001])[0] == 0.0
    )  # float noise on a flat day


def test_annual_return_volatility_calmar():
    total = np.full(252, 0.001)
    assert st.annual_return(total) == pytest.approx(1.001**252 - 1)
    assert st.volatility(np.array([0.01, -0.01])) == pytest.approx(
        np.std([0.01, -0.01], ddof=1) * np.sqrt(252)
    )
    path = np.array([0.1, -0.2, 0.05])
    assert st.calmar(path) == pytest.approx(st.annual_return(path) / 0.2)


def test_max_drawdown_with_dates():
    total = np.array([0.10, -0.20, 0.05])
    closes = ["d0", "d1", "d2", "d3"]
    got = st.max_drawdown(total, closes)
    assert got["max_drawdown"] == pytest.approx(-0.2)
    assert (got["mdd_peak"], got["mdd_trough"]) == ("d1", "d2")
    # the start counts as a peak: a first-day loss is a drawdown
    assert st.max_drawdown(np.array([-0.1, 0.05]))["max_drawdown"] == pytest.approx(
        -0.1
    )
    with pytest.raises(ValueError):
        st.max_drawdown(total, closes[:-1])


def test_beta_alpha_known_line():
    rng = np.random.default_rng(1)
    rf = np.full(500, 0.0001)
    spy = rf + rng.normal(0, 0.01, 500)
    book = rf + 0.0002 + 0.5 * (spy - rf)
    got = st.beta_alpha(book, spy, rf)
    assert got["beta"] == pytest.approx(0.5)
    assert got["alpha"] == pytest.approx(0.0002 * 252)
    assert got["beta_down"] == pytest.approx(0.5) and got["beta_up"] == pytest.approx(
        0.5
    )
    assert got["beta_se"] == pytest.approx(0.0, abs=1e-10)


def test_worst_days_legs_and_months():
    spy = np.array([-0.05, 0.01, 0.02, 0.01, 0.03] * 4)
    book = np.arange(20) / 1000
    assert st.worst_days_mean(book, spy, 0.05) == pytest.approx(
        np.mean([0, 0.005, 0.010, 0.015])
    )
    closes = [f"c{k}" for k in range(4)]
    legs = st.leg_returns(
        np.array([0.1, -0.1, 0.2]), closes, [{"id": 3, "peak": "c1", "trough": "c3"}]
    )
    assert legs[3] == pytest.approx(0.9 * 1.2 - 1)
    dates = ["2020-01-30", "2020-01-31", "2020-02-03", "2020-02-28"]
    m = st.tail_of_month(np.array([0.01, 0.01, -0.05, 0.0]), dates)
    assert (
        m["worst_month"] == pytest.approx(-0.05) and m["worst_month_when"] == "2020-02"
    )


def test_tail_ratios_and_normal_drawdown():
    rng = np.random.default_rng(3)
    normal = np.expm1(rng.normal(0.0002, 0.01, 200_000))
    r = st.tail_ratios(normal)
    assert r["var99_ratio"] == pytest.approx(1.0, abs=0.03) and r[
        "es99_ratio"
    ] == pytest.approx(1.0, abs=0.04)
    calm = np.expm1(rng.normal(0.001, 0.005, 2000))
    crash = calm.copy()
    crash[
        1000:1010
    ] = (
        -0.05
    )  # ten -5% days in a row: a -40% fall a normal model with this vol almost never draws
    a = st.normal_drawdown(calm, paths=400, seed=5)
    b = st.normal_drawdown(crash, paths=400, seed=5)
    assert 0.05 < a["mdd_percentile"] < 0.95 and b["mdd_percentile"] > 0.99
    assert b["mdd_actual"] > 0.4 > b["mdd_normal_p95"]
    assert st.normal_drawdown(calm, paths=400, seed=5) == a  # same seed, same answer


# ---------------------------------------------------------------------------
# Events, cases, model quality
# ---------------------------------------------------------------------------


def test_down_legs_and_event_windows():
    close = pd.Series(
        [100, 90, 80, 85, 100, 110, 99, 120],
        index=pd.bdate_range("2020-01-01", periods=8),
    )
    legs = ev.down_legs(close)
    assert [(str(p.date()), str(t.date()), o) for p, t, o in legs] == [
        ("2020-01-01", "2020-01-03", False)
    ]
    out = ev.make_events(close, before=1, after=2)
    e = out["events"][0]
    assert (
        e["spy_return"] == pytest.approx(-0.2)
        and e["clipped_start"]
        and not e["clipped_end"]
    )
    assert (e["window_start"], e["window_end"]) == ("2020-01-01", "2020-01-07")


def test_auc_within_skips_one_class_strata():
    f = pd.DataFrame(
        {
            "asset": ["A"] * 4 + ["B"] * 4 + ["C"] * 2,
            "test_year": [2020] * 10,
            "y": [1, 1, 0, 0, 1, 1, 0, 0, 1, 1],
            "p__1": [0.9, 0.8, 0.2, 0.1, 0.1, 0.2, 0.8, 0.9, 0.5, 0.6],
            "p__0": [0.1, 0.2, 0.8, 0.9, 0.9, 0.8, 0.2, 0.1, 0.5, 0.4],
            "weight": [1, 1, 1, 1, 3, 3, 3, 3, 1, 1],
        }
    )
    got = mm.auc_within(f, [0, 1])
    assert got == {
        "auc": pytest.approx((1.0 * 4 + 0.0 * 12) / 16),
        "strata": 2,
        "skipped": 1,
    }
    assert 0 <= mm.auc_pooled(f, [0, 1]) <= 1


def test_f1_and_calibration_known():
    f = pd.DataFrame(
        {"y": [1, 1, 0, 0], "p__0": [0.2, 0.6, 0.7, 0.4], "p__1": [0.8, 0.4, 0.3, 0.6]}
    )
    block = mm.f1_block(f, [0, 1])
    assert block["confusion"] == [[1, 1], [1, 1]] and block[
        "macro_f1"
    ] == pytest.approx(0.5)
    cal = mm.calibration([0.2, 0.2, 0.8, 0.8], [0, 0, 1, 1], bins=2)
    assert cal["brier"] == pytest.approx(0.04) and [c["hit"] for c in cal["curve"]] == [
        0.0,
        1.0,
    ]


# ---------------------------------------------------------------------------
# Intuition with every method (DX85)
# ---------------------------------------------------------------------------


def test_every_panel_has_a_default_in_the_standing_list():
    entries = it.standing_list()
    text = it.resolve(list(it.PANEL_DEFAULTS), entries=entries)
    assert set(text) == set(it.PANEL_DEFAULTS)


def test_a_panel_without_intuition_fails():
    entries = {"AUC": "随机抽一对样本，模型给对的那个打分更高的概率。"}
    assert it.resolve(["auc"], entries=entries)["auc"].startswith("随机")
    with pytest.raises(it.IntuitionError, match="stats"):
        it.resolve(["auc", "stats"], entries=entries)
    with pytest.raises(it.IntuitionError):
        it.resolve(
            ["auc"], overrides={"auc": "AUC"}, entries=entries
        )  # a bare name is not a sentence
    over = it.resolve(
        ["stats"], overrides={"stats": "这个研究里夏普 0.17、回撤 −23%，要一起看。"}, entries={}
    )
    assert "0.17" in over["stats"]


# ---------------------------------------------------------------------------
# Schema, pages, the lead's check
# ---------------------------------------------------------------------------


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    pytest.importorskip("quantstats")
    pytest.importorskip("plotly")
    folder = synthetic.make(tmp_path_factory.mktemp("syn") / "deliverable", days=700)
    return folder, pg.build(folder, normal_paths=50)


def _copy(folder: Path, tmp_path: Path) -> Path:
    target = tmp_path / "copy"
    shutil.copytree(folder, target)
    (target / "deliverable.html").unlink(missing_ok=True)
    return target


def test_ml_page_follows_the_rules(built):
    folder, done = built
    text = done.path.read_text(encoding="utf-8")
    assert done.size_kb <= pg.MAX_KB
    assert text.count("const PLOTLY=") == 1 and "<script src" not in text
    assert "回测，不是持仓，不是建议" in text and "backtest, not holdings, not advice" in text
    assert "低于检出能力" in text  # the control's mark reaches the page
    stamp = json.loads(text.split('id="build-stamp">')[1].split("</script>")[0])
    assert set(stamp["panels"]) == set(pg.PACK_PANELS + pg.ML_PANELS)
    assert stamp["inputs_sha256"] == done.inputs_sha256
    assert set(done.numbers["label_a"]) == {"stats", "baselines", "normal", "cases"}


@pytest.mark.parametrize(
    "mutate, rule",
    [
        (lambda d: d.drop(columns=["rf"]), "missing column"),
        (lambda d: d.assign(position_date=d["date"]), "earlier than"),
        (lambda d: d.assign(gate__gross=d["gate__gross"] + 0.01), "add up"),
        (lambda d: d.assign(spy__gross=0.9, spy__net=0.9), "benchmark spy"),
    ],
)
def test_schema_names_the_broken_rule(built, tmp_path, mutate, rule):
    target = _copy(built[0], tmp_path)
    path = target / "label_a" / "daily.csv.gz"
    mutate(pd.read_csv(path)).to_csv(path, index=False)
    with pytest.raises(SchemaError, match=rule):
        load_deliverable(target)


def test_schema_checks_events_and_ml_files(built, tmp_path):
    target = _copy(built[0], tmp_path)
    events = json.loads((target / "events.json").read_text())
    events["events"][0]["spy_return"] += 0.01
    (target / "events.json").write_text(json.dumps(events))
    with pytest.raises(SchemaError, match="SPY return"):
        load_deliverable(target)
    target = _copy(built[0], tmp_path / "b")
    (target / "label_a" / "derivation.json").unlink()
    with pytest.raises(SchemaError, match="derivation"):
        load_deliverable(target)


def test_build_fails_without_intuition(built, tmp_path, monkeypatch):
    target = _copy(built[0], tmp_path)
    monkeypatch.setattr(
        it,
        "PANEL_DEFAULTS",
        {k: v for k, v in it.PANEL_DEFAULTS.items() if k != "calibration"},
    )
    with pytest.raises(it.IntuitionError, match="calibration"):
        pg.build(target, normal_paths=20)


def test_lead_check_covers_a_backtest_pack(built, tmp_path, monkeypatch):
    from alpha_research.lead import deliverables as d

    folder, _ = built
    monkeypatch.setattr(
        d, "_first_commit", lambda path, repo: 1 if path.name == "events.json" else None
    )
    rep = d.check("backtest", folder=folder)
    assert rep.ok, rep.lines()
    target = _copy(folder, tmp_path)
    pg.build(target, normal_paths=20)
    (target / "label_a" / "references.csv").write_text(
        (target / "label_a" / "references.csv").read_text()
        + "hgb,auc_within,noise,0.5,,,\n"
    )
    stale = d.check("backtest", folder=target)
    assert not stale.ok and [i.name for i in stale.items if not i.ok] == [
        "page up to date"
    ]
    page = target / "deliverable.html"
    page.write_text(
        page.read_text(encoding="utf-8").replace(d.BACKTEST_LABEL, "回测")
        + '<script src="https://cdn.example.org/x.js"></script>',
        encoding="utf-8",
    )
    bad = {
        i.name: i.detail for i in d.check("backtest", folder=target).items if not i.ok
    }
    assert "loads from outside" in bad["self-contained"] and "missing" in bad["label"]
    monkeypatch.setattr(d, "_first_commit", lambda path, repo: None)
    assert "events first (DX69)" in [
        i.name for i in d.check("backtest", folder=folder).items if not i.ok
    ]
    with pytest.raises(ValueError):
        d.check("backtest")


# ---------------------------------------------------------------------------
# G50's page rebuilt from its saved outputs: the statistics equal the committed ones
# ---------------------------------------------------------------------------


@pytest.mark.skipif(
    not (G50 / "data" / "trend" / "positions.npz").exists(),
    reason="G50's saved outputs",
)
def test_g50_rebuild_matches_committed_tables(tmp_path):
    pytest.importorskip("quantstats")
    from alpha_research.backtests.reporting.ml_deliverable import legacy

    folder = legacy.g50(tmp_path / "g50")
    done = pg.build(folder, normal_paths=50)
    cols = [
        "sharpe",
        "sortino",
        "annual_return",
        "volatility",
        "max_drawdown",
        "calmar",
        "hit_rate_days",
        "avg_gross",
        "avg_net",
        "final_equity",
        "total_return",
    ]
    for primary in ("trend", "reversion"):
        old = pd.read_csv(G50 / "deliverable" / primary / "stats.csv").set_index("book")
        new = (
            done.numbers[primary]["stats"]
            .set_index("book")
            .loc[old.index, cols]
            .astype(float)
        )
        # G50 wrote its tables with 8 significant digits: equal to that precision
        assert np.allclose(new, old[cols], rtol=2e-7, atol=1e-7), primary
        oc = pd.read_csv(G50 / "deliverable" / primary / "cases.csv").set_index(
            ["event", "book"]
        )
        nc = (
            done.numbers[primary]["cases"]
            .set_index(["event", "book"])
            .loc[oc.index, oc.columns]
        )
        assert np.allclose(nc.astype(float), oc.astype(float), atol=1e-7), primary
