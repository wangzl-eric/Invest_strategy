"""Shared ML-backtest deliverable builder (G51, G51b, G51c): known answers for the statistics and the matched
baselines, the run-folder schema, the intuition requirement (DX85), the pages, G50's rebuild and the lead's backtest
check; the fixed base-rate reference, noise draws, reference notes, control and cross-run tables, per-book model outputs
and large inputs kept outside git with a manifest (G51b); packed curves within their stated step, weekly sampling and a
page at G55's real size under the cap (G51c); every page says whether its numbers come from a real run or made-up
data, a real page cites real rows of its look log, every section, table and chart declares real or control, and
G49's and G50's pages of 2026-12-04 keep every byte and only gain the real-run mark (G51e)."""

import hashlib
import json
import shutil
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from alpha_research.backtests.reporting.ml_deliverable import events as ev
from alpha_research.backtests.reporting.ml_deliverable import intuition as it
from alpha_research.backtests.reporting.ml_deliverable import ml_metrics as mm
from alpha_research.backtests.reporting.ml_deliverable import pack as pk
from alpha_research.backtests.reporting.ml_deliverable import page as pg
from alpha_research.backtests.reporting.ml_deliverable import schema as sc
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


def _page_text(path: Path) -> str:
    """The page as written, followed by each run's packed text (tables, model figures, case notes) inflated."""
    text = path.read_text(encoding="utf-8")
    start = text.index("const PAGE=") + len("const PAGE=")
    page = json.JSONDecoder().raw_decode(text[start:])[0]
    return text + "".join(pk.unpacked(p["text"]).decode() for p in page.values())


def _copy(folder: Path, tmp_path: Path) -> Path:
    target = tmp_path / "copy"
    shutil.copytree(folder, target)
    (target / "deliverable.html").unlink(missing_ok=True)
    return target


def test_ml_page_follows_the_rules(built):
    folder, done = built
    text = _page_text(done.path)
    assert done.size_kb <= pg.MAX_KB
    assert text.count("const PLOTLY=") == 1 and "<script src" not in text
    assert "回测，不是持仓，不是建议" in text and "backtest, not holdings, not advice" in text
    assert "低于检出能力" in text  # the control's mark reaches the page
    stamp = json.loads(text.split('id="build-stamp">')[1].split("</script>")[0])
    assert set(stamp["panels"]) == set(
        pg.page_panels("ml", compare=True, controls=True)
    )
    assert stamp["inputs_sha256"] == done.inputs_sha256
    assert set(done.numbers["label_a"]) == {"stats", "baselines", "normal", "cases"}
    # DX93: raw Sharpe against cash opens the page, right under the title
    after_h1 = text.split("</h1>", 1)[1]
    assert after_h1.lstrip().startswith('<div class="scroll"><table data-basis="real">')
    assert "对现金的原始夏普（DX93）" in after_h1.split("</table>", 1)[0]
    assert "同贝塔持有：" in after_h1.split("</table>", 1)[0]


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
# G51b: what the G55 wiring found the schema and the page could not carry
# ---------------------------------------------------------------------------


def _random_strata(seed=3, per=50):
    rng = np.random.default_rng(seed)
    rows = []
    for asset in "ABCD":
        for year in (2015, 2016, 2017):
            y = rng.choice([-1, 0, 1], p=[0.35, 0.2, 0.45], size=per)
            for i in range(per):
                past = y[:i]
                share = [
                    np.mean(past == c) if i else p
                    for c, p in zip((-1, 0, 1), (0.35, 0.2, 0.45))
                ]
                rows.append(
                    {"asset": asset, "test_year": year, "y": int(y[i]), "weight": 1.0}
                    | {f"ref_base__{c}": v for c, v in zip((-1, 0, 1), share)}
                )
    return pd.DataFrame(rows)


def test_running_share_reference_is_biased_and_refused(tmp_path):
    frame = _random_strata()
    running = mm.auc_within(frame, [-1, 0, 1], prefix="ref_base__")["auc"]
    fixed = frame.copy()
    for c in (-1, 0, 1):
        fixed[f"ref_base__{c}"] = fixed.groupby(["asset", "test_year"])[
            f"ref_base__{c}"
        ].transform("first")
    # a share of the labels seen so far moves against the labels still to come in the stratum: 0.38, not 0.5
    assert running < 0.42
    assert mm.auc_within(fixed, [-1, 0, 1], prefix="ref_base__")["auc"] == 0.5
    path = tmp_path / "oos.parquet"
    with pytest.raises(SchemaError, match="varies inside the AUC stratum"):
        sc._reference_fixed(frame, path, [-1, 0, 1])
    sc._reference_fixed(fixed, path, [-1, 0, 1])
    with pytest.raises(SchemaError, match="cover every class"):
        sc._reference_fixed(fixed.drop(columns="ref_base__0"), path, [-1, 0, 1])


def test_synthetic_reference_is_the_dx82_share(built, tmp_path):
    folder, done = built
    frame = pd.read_parquet(folder / "label_a" / "oos_m1_logistic.parquet")
    spread = frame.groupby(["asset", "test_year"])["ref_base__1"].agg(
        lambda v: v.max() - v.min()
    )
    assert spread.max() == 0.0
    text = _page_text(done.path)
    assert "测试年开始前已结束标签的类别份额" in text and "按构造读 0.5" in text
    target = _copy(folder, tmp_path)
    path = target / "label_a" / "oos_m1_hgb.parquet"
    f = pd.read_parquet(path)
    f.loc[f.index[1], "ref_base__1"] += 0.01
    f.to_parquet(path, index=False)
    with pytest.raises(SchemaError, match="ref_base__1 varies"):
        load_deliverable(target)


def test_noise_draws_and_reference_notes_reach_the_page(built, tmp_path):
    folder, done = built
    text = _page_text(done.path)
    noise = pd.read_csv(folder / "label_a" / "importance_noise.csv")
    one = noise[(noise["model"] == "hgb") & (noise["name"] == "B 波动")]["value"]
    assert len(one) == 20
    assert "噪声带背后的原值" in text and f"{sorted(one)[0]:.4f}" in text
    assert "噪声中位数" in text and '"scattermode":"group"' in text
    assert (
        'class=\\"note\\">（只作参照，不设线）' in text
    )  # beside its reference, in the run's payload
    target = _copy(folder, tmp_path)
    imp_path = target / "label_a" / "importance.csv"
    imp = pd.read_csv(imp_path)
    fam = imp["level"] == "family"
    imp.loc[
        fam, ["noise_median", "noise_p95"]
    ] = np.nan  # empty band: filled from the draws
    imp.to_csv(imp_path, index=False)
    got = load_deliverable(target).runs[0].ml["importance"]
    row = got[(got["model"] == "hgb") & (got["name"] == "B 波动")].iloc[0]
    assert (
        row["noise_p95"] == pytest.approx(np.quantile(one, 0.95))
        and row["noise_n"] == 20
    )
    assert row["noise_median"] == pytest.approx(np.median(one))
    imp.loc[fam, "noise_p95"] = 0.5
    imp.to_csv(imp_path, index=False)
    with pytest.raises(SchemaError, match="noise_p95 of .* its draws give"):
        load_deliverable(target)


def test_control_table_decides_pass_from_the_line(built, tmp_path):
    folder, _ = built
    run = load_deliverable(folder).runs[0]
    assert list(run.controls["passed"]) == [True, False, None]
    html = pg.controls_html(run)
    assert (
        "<b>过</b>" in html
        and "没过" in html
        and "不设线（只作参照）" in html
        and "低于 0.250" in html
    )
    target = _copy(folder, tmp_path)
    path = target / "label_a" / "controls.csv"
    c = pd.read_csv(path)
    c.loc[0, "pass"] = False  # a pass column that disagrees with value against line
    c.to_csv(path, index=False)
    with pytest.raises(SchemaError, match="the pass column says False"):
        load_deliverable(target)
    c = c.drop(columns="pass")
    c.loc[0, "pass_if"] = np.nan
    c.to_csv(path, index=False)
    with pytest.raises(SchemaError, match="pass_if must be"):
        load_deliverable(target)


def test_cross_run_table_puts_labels_side_by_side(tmp_path):
    pytest.importorskip("quantstats")
    pytest.importorskip("plotly")
    folder = synthetic.make(tmp_path / "two", days=420, labels=("label_a", "label_b"))
    done = pg.build(folder, normal_paths=20)
    text = _page_text(done.path)
    assert "各次运行并排" in text and "合成标签 A" in text and "合成标签 B" in text
    for rid in ("label_a", "label_b"):  # a book + stat row is the builder's own number
        sharpe = done.numbers[rid]["stats"].set_index("book").loc["gate", "sharpe"]
        assert f"{sharpe:.2f}†" in text
    cmp = pd.read_csv(folder / "compare.csv")
    bad = cmp.copy()
    bad.loc[0, "run"] = "label_c"
    bad.to_csv(folder / "compare.csv", index=False)
    with pytest.raises(SchemaError, match="not on this page"):
        load_deliverable(folder)
    bad = cmp.copy()
    bad.loc[1, "value"] = 1.0
    bad.to_csv(folder / "compare.csv", index=False)
    with pytest.raises(SchemaError, match="not both"):
        load_deliverable(folder)
    bad = cmp.copy()
    bad.loc[1, "stat"] = "no_such_stat"
    bad.to_csv(folder / "compare.csv", index=False)
    with pytest.raises(pg.BuildError, match="not a statistic"):
        pg.build(folder, normal_paths=20)


def test_model_outputs_shown_for_the_books_that_have_them(built, tmp_path):
    folder, _ = built
    run = load_deliverable(folder).runs[0]
    tickers, _ = pg.asset_order(run)
    under = pg.under_payload(run, tickers)
    assert under["extra"] == {"primary": [], "gate": ["p_m1", "q", "size"]}
    assert under["listed"] == ["p_m1", "q", "size"]
    target = _copy(folder, tmp_path)
    meta = json.loads((target / "label_a" / "run.json").read_text())
    meta["position_fields"] = ["q", "sigma"]
    (target / "label_a" / "run.json").write_text(json.dumps(meta, ensure_ascii=False))
    with pytest.raises(SchemaError, match="'sigma' is in no book"):
        load_deliverable(target)
    # a field with no scale on the page is refused before the build (G51d)
    meta["position_fields"] = ["q", "conviction"]
    (target / "label_a" / "run.json").write_text(json.dumps(meta, ensure_ascii=False))
    with pytest.raises(SchemaError, match="'conviction' has no panel"):
        load_deliverable(target)


def test_model_outputs_read_on_their_own_scale(built):
    """PP-127: below the weights, one sub-panel per scale (probabilities and the bet size 0 to 1, direction -1/0/+1,
    annual volatility); a weight-like field shares the held weight's axis. Each sub-panel's intuition line (DX85) is
    on the page, and the lead's check asks for it."""
    folder, done = built
    assert set(sc.POSITION_FIELDS) <= set(pg.UNDER_PANEL)
    assert {f for f, p in pg.UNDER_PANEL.items() if p == "weight"} == {
        "target_weight",
        "trade",
    }
    assert set(pg.UNDER_PANEL.values()) - {"weight"} == set(pg.UNDER_SUBPANELS)
    run = load_deliverable(folder).runs[0]
    tickers, _ = pg.asset_order(run)
    panel = pg.under_payload(run, tickers)["panel"]
    assert panel == {"p_m1": "prob", "q": "prob", "size": "prob"}
    text = done.path.read_text(encoding="utf-8")
    stamp = json.loads(text.split('id="build-stamp">')[1].split("</script>")[0])
    for sub, (key, name) in pg.UNDER_SUBPANELS.items():
        line = stamp["panels"][key]
        assert key in pg.page_panels("ml") and len(line) >= 10
        assert f'data-panel="{sub}"><b>{name}：</b>{line}</p>' in text


LARGE = (
    "daily.csv.gz",
    "asset_returns.parquet",
    "weights_primary.parquet",
    "weights_gate.parquet",
    "oos_m1_logistic.parquet",
    "oos_m1_hgb.parquet",
    "oos_m2_logistic.parquet",
    "oos_m2_hgb.parquet",
)


def test_large_inputs_live_outside_git_with_a_manifest(built, tmp_path, monkeypatch):
    from alpha_research.lead import deliverables as d

    monkeypatch.setattr(sc, "input_roots", lambda: [tmp_path / "checkout"])
    monkeypatch.setattr(
        d, "_first_commit", lambda path, repo: 1 if path.name == "events.json" else None
    )
    target = _copy(built[0], tmp_path / "git")
    outside = tmp_path / "checkout" / "data" / "ml_deliverables" / "syn" / "label_a"
    outside.mkdir(parents=True)
    for name in LARGE:
        shutil.move(str(target / "label_a" / name), str(outside / name))
    meta_path = target / "label_a" / "run.json"
    meta = json.loads(meta_path.read_text())
    for bad in (
        "/abs/data/ml_deliverables/x",
        "data/ml_deliverables/../../x",
        "data/other/syn/label_a",
    ):
        meta_path.write_text(json.dumps(meta | {"inputs_dir": bad}, ensure_ascii=False))
        with pytest.raises(SchemaError, match="inputs_dir must be"):
            load_deliverable(target)
    meta_path.write_text(
        json.dumps(
            meta | {"inputs_dir": "data/ml_deliverables/syn/label_a"},
            ensure_ascii=False,
        )
    )
    done = pg.build(target, normal_paths=20)
    manifest = json.loads((target / sc.MANIFEST).read_text())
    listed = {e["file"]: e for e in manifest["inputs"]}
    assert set(listed) == set(LARGE)
    assert listed["weights_gate.parquet"]["rows"] == len(
        pd.read_parquet(outside / "weights_gate.parquet")
    )
    assert listed["daily.csv.gz"]["rows"] == len(pd.read_csv(outside / "daily.csv.gz"))
    assert "/Users/" not in json.dumps(manifest) and str(tmp_path) not in json.dumps(
        manifest
    )
    full = d.check("backtest", folder=target)
    assert full.ok, full.lines()
    item = {i.name: i.detail for i in full.items}
    assert (
        item["large inputs"].startswith("checked against the full files")
        and done.inputs_sha256
    )
    shutil.move(
        str(outside), str(tmp_path / "away")
    )  # the large inputs are not on this machine
    thin = d.check("backtest", folder=target)
    assert thin.ok, thin.lines()
    item = {i.name: i.detail for i in thin.items}
    assert item["large inputs"].startswith("checked against the manifest only: 8 of 8")
    assert (
        "were not read" in item["saved outputs"]
        and "as the manifest lists them" in item["page up to date"]
    )
    # a table in git counts through the page's input hash, also without the large inputs
    controls = target / "label_a" / "controls.csv"
    kept = controls.read_bytes()
    edited = pd.read_csv(controls)
    edited.loc[0, "value"] += 1.0
    edited.to_csv(controls, index=False)
    stale = [i.name for i in d.check("backtest", folder=target).items if not i.ok]
    assert stale == ["page up to date"]
    controls.write_bytes(kept)
    with pytest.raises(
        SchemaError, match="inputs_manifest.json lists the large inputs"
    ):
        load_deliverable(target)
    shutil.move(str(tmp_path / "away"), str(outside))
    w = pd.read_parquet(outside / "weights_gate.parquet")
    w.loc[w.index[0], "q"] = 0.9
    w.to_parquet(outside / "weights_gate.parquet", index=False)
    changed = {
        i.name: i.detail for i in d.check("backtest", folder=target).items if not i.ok
    }
    assert (
        "differs from inputs_manifest.json: label_a/weights_gate.parquet"
        in changed["large inputs"]
    )
    assert "page up to date" in changed
    # a listed input moved into the run folder is still read and compared, not taken from the manifest
    before = sc.verify_inputs(target).stamp
    moved = target / "label_a" / "oos_m2_hgb.parquet"
    shutil.move(str(outside / "oos_m2_hgb.parquet"), str(moved))
    here = sc.verify_inputs(target)
    assert here.stamp == before and "label_a/oos_m2_hgb.parquet" not in here.missing
    pd.read_parquet(moved).iloc[1:].to_parquet(moved, index=False)
    assert sc.verify_inputs(target).differ == [
        "label_a/oos_m2_hgb.parquet",
        "label_a/weights_gate.parquet",
    ]
    shutil.move(str(moved), str(outside / "oos_m2_hgb.parquet"))
    shutil.copy(
        outside / "assets.csv"
        if (outside / "assets.csv").exists()
        else target / "label_a" / "assets.csv",
        outside / "assets.csv",
    )
    with pytest.raises(SchemaError, match="keep one copy"):
        sc.verify_inputs(target)


# ---------------------------------------------------------------------------
# G50's page rebuilt from its saved outputs: the statistics equal the committed ones
# ---------------------------------------------------------------------------


# ---------------------------------------------------------------------------
# Packed curves (G51c): each value within its stated step, weekly points, G55's real size under the cap
# ---------------------------------------------------------------------------


def _const(text: str, name: str):
    start = text.index(f"const {name}=") + len(f"const {name}=")
    return json.JSONDecoder().raw_decode(text[start:])[0]


def _within(got: np.ndarray, want: np.ndarray, kind: str) -> None:
    """Blank where the saved output is blank, else within half a step (a whole step where a non-zero value is kept
    away from zero)."""
    k = pk.KINDS[kind]
    assert (np.isnan(got) == np.isnan(want)).all(), kind
    ok = ~np.isnan(want)
    gap = np.abs(np.log(got[ok] / want[ok])) if k.log else np.abs(got[ok] - want[ok])
    assert gap.max(initial=0.0) <= (1.0 if k.keep else 0.5) / k.per + 1e-12, kind


def test_packed_series_come_back_within_their_step():
    rng = np.random.default_rng(7)
    for n in range(12):
        raw = rng.integers(0, 256, n, dtype=np.uint8).tobytes()
        assert pk.unb85(pk.b85(raw)) == raw
    # no @ either, so packed text can never read as an @import
    assert len(set(pk.ALPHABET)) == 85 and not set(pk.ALPHABET) & set("\"'\\<>&`@")
    m = 60
    held = np.where(rng.random(m) < 0.4, 0.0, rng.normal(0, 0.01, m))
    held[5] = 3e-6  # far below one step: still a position
    target = np.where(held != 0, held, np.nan)
    target[0] = 0.0123  # the target differs from the held weight at one close
    price = np.exp(np.cumsum(rng.normal(0, 0.02, m)))
    prob = np.where(held != 0, rng.uniform(0.3, 0.9, m), np.nan)
    # a weekly cumulative contribution: weight held times the price change, less cash, plus a little noise
    contrib = np.concatenate(
        [[0.0], np.cumsum(held[:-1] * (np.diff(price) / price[:-1] - 4e-4))]
    )
    shown = (
        (price, "price"),
        (held, "weight"),
        (contrib, "contrib"),
        (target, "target_weight"),
        (prob, "p_m1"),
    )
    u = pk.Underlying(list(pk.KINDS))
    u.run()  # a run whose book has no model outputs
    u.add(price, "price")
    u.add(None)
    for _ in range(2):
        u.run()
        for values, kind in shown:
            u.add(values, kind, (1, 0) if kind == "contrib" else None)
    slots, values = pk.unpack(u.blob(), list(pk.KINDS))
    assert slots == u.slots and slots[0] == [0, -1] and slots[1] == slots[2]
    assert len(values) == 5  # the price once for three runs, a repeated series once
    assert [s[2] for s in u.series] == [
        0,
        0,
        2,
        1,
        0,
    ]  # contribution from weight and price, target against weight
    assert u.series[3][3] == (1,)
    for k, (want, kind) in enumerate(shown):
        _within(values[slots[1][k]], want, kind)
    assert values[slots[1][1]][5] == pytest.approx(
        1e-4
    )  # never rounded to zero: the entry stays on the chart
    z = rng.integers(-100, 101, (40, 3)).astype(np.int8)
    assert (pk.unpack_heat(pk.heat_blob(z), 3) == z).all()
    days = list(pd.bdate_range("2019-12-20", "2020-03-31").strftime("%Y-%m-%d"))
    assert isinstance(pk.dates(days), dict) and pk.unpack_dates(pk.dates(days)) == days
    assert pk.dates(["2020-01-01", "2020-03-01"]) == ["2020-01-01", "2020-03-01"]
    e = np.cumprod(1 + rng.normal(0, 0.01, 300))
    _within(pk.unpack_series(pk.series_blob(e, "equity"), "equity"), e, "equity")


def test_weekly_points_keep_every_weekly_trade():
    closes = list(pd.bdate_range("2024-12-23", "2025-01-31").strftime("%Y-%m-%d"))
    closes.remove("2024-12-25")
    closes.remove("2025-01-01")  # two holiday weeks: each still ends on its last close
    idx = pg.sample_points(closes, "week")
    assert [closes[k] for k in idx] == [
        "2024-12-23",
        "2024-12-27",
        "2025-01-03",
        "2025-01-10",
        "2025-01-17",
        "2025-01-24",
        "2025-01-31",
    ]
    target = np.random.default_rng(3).normal(0, 0.01, (len(closes), 2))
    weekly = synthetic._weekly(target, pd.DatetimeIndex(closes))
    assert pg.hidden_changes(weekly, idx) == 0
    assert pg.hidden_changes(weekly, pg.sample_points(closes, 5)) > 0
    assert (
        pg.hidden_changes(target, idx) > 0
    )  # a daily book's trades between the points are counted
    assert pg.sample_points(closes, "day") == list(range(len(closes)))
    for bad in (0, "month", 2.5, True):
        with pytest.raises(pg.BuildError, match="sample_every"):
            pg.sample_points(closes, bad)


def test_page_carries_each_underlying_within_its_step(built):
    folder, done = built
    text = _page_text(done.path)
    page, under = _const(text, "PAGE"), _const(text, "UNDER")
    for p in page.values():
        p.update(json.loads(pk.unpacked(p.pop("text"))))
    assert [k[0] for k in _const(text, "KINDS")] == list(pk.KINDS)
    run = load_deliverable(folder).runs[0]
    P, d = page[run.run_id], run.daily
    U, idx = P["under"], P["under"]["idx"]
    assert pk.unpack_dates(P["closes"]) == run.closes
    for (
        sid
    ) in (
        run.series
    ):  # the book-level curves; the statistics come from the unrounded outputs
        e, _ = st.equity(d[f"{sid}__total"].to_numpy(float))
        _within(
            pk.unpack_series(P["eq"][sid], "equity"),
            np.concatenate([[1.0], e]),
            "equity",
        )
    asset = pg.asset_order(run)[0][1]
    slots, values = pk.unpack(under[asset], list(pk.KINDS))
    got = {tuple(n): values[s] for n, s in zip(U["names"], slots[U["run"]])}

    def column(frame, rows, value="weight", fill=0.0):
        m = frame.pivot(index="date", columns="asset", values=value).reindex(rows)
        return (
            m[asset].fillna(fill).to_numpy(float)
            if asset in m
            else np.full(len(rows), fill)
        )

    rets = column(run.asset_returns, list(d["date"]), "ret")
    _within(
        got[("", "price")], np.concatenate([[1.0], np.cumprod(1 + rets)])[idx], "price"
    )
    for b in run.books:
        w = column(run.weights[b.id], list(d["position_date"]))
        held = np.concatenate([w, w[-1:]])[idx]
        _within(got[(b.id, "weight")], held, "weight")
        assert (
            (got[(b.id, "weight")] != 0) == (held != 0)
        ).all()  # no entry or exit lost to rounding
        c = w * (rets - d["rf"].to_numpy(float))
        _within(
            got[(b.id, "contrib")],
            np.concatenate([[0.0], np.cumsum(c)])[idx],
            "contrib",
        )
        for f in U["extra"][b.id]:
            v = column(run.weights[b.id], list(d["position_date"]), f, np.nan)
            _within(got[(b.id, f)], np.concatenate([v, v[-1:]])[idx], f)
    assert "统计量和案例表都用没取整的保存输出算" in P["html"]["sampled"]


@pytest.mark.slow
def test_page_at_g55_size_stays_under_the_cap(tmp_path):
    """G55's real size (104 ETFs, 2005-2025, two labels, five books, six model outputs) with the per-underlying view
    at weekly points and every field: the page must stay under the cap (G51c)."""
    pytest.importorskip("quantstats")
    pytest.importorskip("plotly")
    # model one's events on 2% of the asset-days: the page's size does not depend on their number
    folder = synthetic.scale(tmp_path / "g55", event_share=0.02)
    done = pg.build(folder, normal_paths=20)
    assert done.size_kb <= pg.MAX_KB, f"{done.size_kb:,.0f} KB"
    page = _const(done.path.read_text(encoding="utf-8"), "PAGE")
    for P in page.values():
        U = P["under"]
        assert U["every"] == "week" and len(U["idx"]) > 1000
        assert U["listed"] == synthetic.SCALE_FIELDS
        assert not any(
            U["hidden"].values()
        )  # weekly books: every trade falls on a weekly point
        assert all(len(U["extra"][b["id"]]) >= 2 for b in P["books"])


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


@pytest.mark.skipif(
    not (G50 / "data" / "trend" / "positions.npz").exists(),
    reason="G50's saved outputs",
)
def test_rebuilt_folders_keep_their_input_hash(tmp_path, monkeypatch):
    """PP-126: a gzip header carries the time it was written unless told not to, so a rebuilt G50 folder (and a
    regenerated fixture) moved the page's input hash with no change in the data. The second build runs an hour later.
    """
    import time

    from alpha_research.backtests.reporting.ml_deliverable import legacy

    real = time.time
    first = legacy.g50(tmp_path / "a")
    small = synthetic.make(tmp_path / "s1", days=120)
    monkeypatch.setattr(time, "time", lambda: real() + 3600)
    second = legacy.g50(tmp_path / "b")
    again = synthetic.make(tmp_path / "s2", days=120)
    monkeypatch.undo()
    for one, two in ((first, second), (small, again)):
        assert sc.verify_inputs(one).stamp == sc.verify_inputs(two).stamp
        for gz in sorted(Path(one).rglob("*.csv.gz")):
            twin = Path(two) / gz.relative_to(one)
            assert gz.read_bytes() == twin.read_bytes(), gz.name


# ---------------------------------------------------------------------------
# G51e: every page says whether its numbers come from a real run or made-up data
# ---------------------------------------------------------------------------


def _edit(path: Path, change) -> None:
    obj = json.loads(path.read_text(encoding="utf-8"))
    change(obj)
    path.write_text(json.dumps(obj, ensure_ascii=False), encoding="utf-8")


def _real(folder: Path, look, rows) -> str:
    """Turn the synthetic copy into a real page citing ``look``; ``rows`` go to the study's ../data/looks.json.
    Returns the run's last return date (a row's ``data_to`` of None becomes it)."""
    end = str(pd.read_csv(folder / "label_a" / "daily.csv.gz")["date"].iloc[-1])
    log = folder.parent / "data" / "looks.json"
    log.parent.mkdir(parents=True, exist_ok=True)
    log.write_text(
        json.dumps([dict(r, data_to=r.get("data_to") or end) for r in rows]),
        encoding="utf-8",
    )

    def change(cfg):
        cfg.update(data_source="real", look=look, title="一次真实运行（测试）")

    _edit(folder / "deliverable.json", change)
    return end


def _html(path: Path) -> str:
    """The page's HTML as the browser gets it: the body, then each run's packed tables and case notes decoded."""
    return "".join(pg._fragments(path.read_text(encoding="utf-8")))


READ = {
    "n": 1,
    "time_sgt": "2026-01-05 10:00",
    "step": "stage_c.py run",
    "commit": "abcdef1",
}


def test_page_without_data_source_is_refused(built, tmp_path):
    target = _copy(built[0], tmp_path)
    _edit(target / "deliverable.json", lambda c: c.pop("data_source"))
    with pytest.raises(SchemaError, match="needs 'data_source'"):
        load_deliverable(target)
    _edit(target / "deliverable.json", lambda c: c.update(data_source="simulated"))
    with pytest.raises(SchemaError, match="needs 'data_source'"):
        load_deliverable(target)


def test_synthetic_page_must_say_so(built, tmp_path):
    """The title starts with the words (validate), the banner says them and every label reads 假数据 (the page)."""
    target = _copy(built[0], tmp_path)
    title = json.loads((target / "deliverable.json").read_text(encoding="utf-8"))[
        "title"
    ]
    _edit(
        target / "deliverable.json",
        lambda c: c.update(title=title.replace(sc.SYNTHETIC_MARK, "")),
    )
    with pytest.raises(SchemaError, match="starts with '【假数据·不是研究结果】'"):
        load_deliverable(target)
    _edit(target / "deliverable.json", lambda c: c.update(title=title, look=[1]))
    with pytest.raises(SchemaError, match="cites no look"):
        load_deliverable(target)
    text = built[1].path.read_text(encoding="utf-8")
    cfg = json.loads((built[0] / "deliverable.json").read_text(encoding="utf-8"))
    assert all(ok for _, ok, _ in pg.check_page(text, cfg, built[0]))
    lost = text.replace(f">{sc.SYNTHETIC_MARK} ", ">", 1)
    bad = {i: d for i, ok, d in pg.check_page(lost, cfg, built[0]) if not ok}
    assert list(bad) == ["banner"] and sc.SYNTHETIC_MARK in bad["banner"]


def test_real_page_cites_real_rows_of_its_look_log(built, tmp_path):
    rows = [
        READ,
        dict(READ, n=2, step="selftest on made-up data"),
        dict(READ, n=3, time_sgt="2099-01-01 09:00"),
        dict(READ, n=4, data_to="2001-01-31"),
        {"n": 5, "time_sgt": "2026-01-05 11:00", "step": "fit"},
    ]
    for look, rule in (
        ([7], "row 7 is not in the look log"),
        ([2], "row 2 says 'selftest'"),
        ([3], "after this build"),
        ([4], "after every cited look's data cutoff"),
        ([5], "row 5 names no commit"),
        ([], "names the looks it shows"),
        (["1"], "names the looks it shows"),
    ):
        target = _copy(built[0], tmp_path / f"case{look}")
        _real(target, look, rows)
        with pytest.raises(SchemaError, match=rule):
            load_deliverable(target)
    target = _copy(built[0], tmp_path / "ok")
    _real(target, [1], rows)
    assert [x.row for x in load_deliverable(target).looks] == [1]
    _edit(target / "deliverable.json", lambda c: c.update(title="合成数据的一页"))
    with pytest.raises(SchemaError, match="a real page's title says '合成'"):
        load_deliverable(target)
    (target.parent / "data" / "looks.json").unlink()
    _edit(target / "deliverable.json", lambda c: c.update(title="一次真实运行"))
    with pytest.raises(SchemaError, match="the look log is missing"):
        load_deliverable(target)


def test_real_page_banner_and_labels(built, tmp_path, monkeypatch):
    from alpha_research.lead import deliverables as d

    target = _copy(built[0], tmp_path)
    end = _real(target, [1], [READ, dict(READ, n=2, commit="1234567fff")])
    _edit(target / "deliverable.json", lambda c: c.update(look=[1, 2]))
    done = pg.build(target, normal_paths=20)
    text = done.path.read_text(encoding="utf-8")
    banner = text.split('<div id="source-banner"', 1)[1].split("</div>", 1)[0]
    assert 'class="banner real"' in banner
    assert (
        f">真实运行 · 查看记录第 1、2 行 · 提交 abcdef1、1234567 · 数据截止 {end} · 回测，不是持仓，不是建议"
        in banner
    )
    assert 'const SOURCE="real"' in text
    full = _html(done.path)
    assert (
        '<span class="basis real">' in full and '<span class="basis fake">' not in full
    )
    # the shuffled-label row of the AUC table and the normal model's columns are rulers, in gray
    assert '<td class="ctl">参照：打乱标签（负对照）</td>' in full
    assert '<th class="ctl">正态模型：中位数</th>' in full
    assert '<h2 data-basis="control">' in full and '<h2 data-basis="mixed">' in full
    monkeypatch.setattr(
        d, "_first_commit", lambda path, repo: 1 if path.name == "events.json" else None
    )
    rep = d.check("backtest", folder=target)
    assert rep.ok, rep.lines()
    assert {i.name for i in rep.items} >= {
        "banner (G51e)",
        "title (G51e)",
        "basis (G51e)",
        "look rows (G51e)",
    }
    # a look row dropped from the log after the build, and a table without its basis, fail the check
    (target.parent / "data" / "looks.json").write_text(
        json.dumps([dict(READ, data_to=end)]), encoding="utf-8"
    )
    page = target / "deliverable.html"
    page.write_text(
        text.replace('<table data-basis="real">', "<table>", 1), encoding="utf-8"
    )
    bad = {
        i.name: i.detail for i in d.check("backtest", folder=target).items if not i.ok
    }
    assert "row 2 is not in the look log" in bad["saved outputs"]
    cfg = json.loads((target / "deliverable.json").read_text(encoding="utf-8"))
    cfg["look"] = [1]
    items = {
        i: (ok, x)
        for i, ok, x in pg.check_page(page.read_text(encoding="utf-8"), cfg, target)
    }
    assert not items["basis"][0] and "1 of" in items["basis"][1]
    # the banner still says what the page was built from; the page now cites rows the spec no longer names
    assert items["banner"][0] and not items["look rows"][0]
    assert "rebuild" in items["look rows"][1]


def test_every_study_table_declares_its_basis(built, tmp_path):
    target = _copy(built[0], tmp_path)
    pd.DataFrame({"模型": ["逻辑回归"], "择时夏普": [-0.27], "打乱 60 次：均值": [0.04]}).to_csv(
        target / "label_a" / "timing.csv", index=False
    )
    run = target / "label_a" / "run.json"
    table = {"file": "timing.csv", "title": "择时项"}
    _edit(run, lambda m: m.update(extra_tables=[table]))
    with pytest.raises(
        SchemaError, match=r"extra_tables\[1\] \(timing.csv\): needs 'basis'"
    ):
        load_deliverable(target)
    _edit(
        run,
        lambda m: m.update(
            extra_tables=[dict(table, basis={"模型": "real", "择时夏普": "real"})]
        ),
    )
    with pytest.raises(SchemaError, match="missing: 打乱 60 次：均值"):
        load_deliverable(target)
    basis = {"模型": "real", "择时夏普": "real", "打乱 60 次：均值": "control"}
    _edit(run, lambda m: m.update(extra_tables=[dict(table, basis=basis)]))
    _edit(
        run,
        lambda m: m.update(
            extra_stats={
                "file": "timing.csv",
                "columns": {"x": {"label": "x", "format": "num"}},
            }
        ),
    )
    with pytest.raises(SchemaError, match="extra_stats column 'x': needs 'basis'"):
        load_deliverable(target)
    _edit(run, lambda m: m.pop("extra_stats"))
    _edit(target / "deliverable.json", lambda c: c.pop("compare_basis"))
    with pytest.raises(SchemaError, match="compare_basis: needs 'basis'"):
        load_deliverable(target)
    _edit(target / "deliverable.json", lambda c: c.update(compare_basis={"模型": "real"}))
    with pytest.raises(SchemaError, match="compare_basis: basis names every column"):
        load_deliverable(target)
    sections = list(
        dict.fromkeys(pd.read_csv(target / "compare.csv")["section"].astype(str))
    )
    _edit(
        target / "deliverable.json",
        lambda c: c.update(
            compare_basis={
                s: "control" if k else "real" for k, s in enumerate(sections)
            }
        ),
    )
    full = _html(pg.build(target, normal_paths=20).path)
    # the compare table's second section is a ruler: its rows are gray
    assert f'<td class="ctl">{sections[1]}</td>' in full
    assert '<th>择时夏普</th><th class="ctl">打乱 60 次：均值</th>' in full
    # a synthetic page relabels everything 假数据, the real/control split stays in the gray cells
    assert '<h3 data-basis="mixed">择时项<span class="basis fake">假数据</span></h3>' in full
    assert '<td class="ctl">0.04</td>' in full


# ---------------------------------------------------------------------------
# G51e: G49's and G50's pages of 2026-12-04 keep every byte and only gain a source mark
# ---------------------------------------------------------------------------

OLD_BANNER = (
    "真实运行 · 查看记录第 2、3 行（c5dab54）· 数据截止 2025-09-30（含看过的 2022-01 至 2025-09）· "
    "回测，不是持仓，不是建议"
)


def _old_root(tmp_path: Path, marked: bool = True) -> Path:
    """A repo-shaped copy with the two old pages (as committed, or as they were before the mark) and their look log."""
    from alpha_research.backtests.reporting.ml_deliverable import legacy

    root = tmp_path / "repo"
    for rel, entry in legacy.OLD_PAGES.items():
        data = (REPO / rel).read_bytes()
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_bytes(data if marked else legacy.strip_mark(data)[0])
        (root / entry.looks_file).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(REPO / entry.looks_file, root / entry.looks_file)
    return root


def test_old_pages_keep_every_byte_and_only_gain_lines(tmp_path):
    from alpha_research.backtests.reporting.ml_deliverable import legacy

    assert sorted(legacy.OLD_PAGES) == [
        f"{G50.relative_to(REPO).as_posix()}/deliverable/deliverable.html",
        f"{G50.relative_to(REPO).as_posix()}/deliverable/tearsheet_reversion_gate_logistic.html",
        f"{G50.relative_to(REPO).as_posix()}/deliverable/tearsheet_trend_gate_hgb.html",
        f"{G50.relative_to(REPO).as_posix()}/page.html",
    ]
    for rel, entry in legacy.OLD_PAGES.items():
        data = (REPO / rel).read_bytes()
        original, block, _ = legacy.strip_mark(data)
        # the committed page is the page of 2026-12-04 with seven whole lines added after the <body> line
        assert block is not None
        assert hashlib.sha256(original).hexdigest() == entry.sha256
        old, new = original.splitlines(keepends=True), data.splitlines(keepends=True)
        k = next(i for i, line in enumerate(old) if b"<body" in line) + 1
        assert len(new) - len(old) == 7
        assert new[:k] == old[:k] and new[k + 7 :] == old[k:]
        assert f">{OLD_BANNER}</div>" in block
        assert '<meta name="data-source" content="real">' in block
    # marking the pages of 2026-12-04 again gives the committed bytes (the mark has no time stamp)
    root = _old_root(tmp_path, marked=False)
    for rel in legacy.OLD_PAGES:
        legacy.mark(rel, root)
        assert (root / rel).read_bytes() == (REPO / rel).read_bytes()
        assert all(ok for _, ok, _ in legacy.check_old_page(rel, root))
        assert "already marked" in legacy.mark(rel, root)
        assert (root / rel).read_bytes() == (REPO / rel).read_bytes()


def test_old_page_mark_refuses_changes_and_unlisted_pages(tmp_path):
    from alpha_research.backtests.reporting.ml_deliverable import legacy
    from alpha_research.lead import deliverables as d

    root = _old_root(tmp_path)
    rel = f"{G50.relative_to(REPO).as_posix()}/deliverable/deliverable.html"
    page, paths = root / rel, d.Paths(repo=root)

    def bad(which=rel):
        return {i: x for i, ok, x in legacy.check_old_page(which, root) if not ok}

    # the lead's check accepts the two listed pages, by name, in their folders
    for folder in (page.parent, page.parent.parent):
        rep = d.check_backtest(folder, paths)
        assert rep.ok, rep.lines()
        assert any(i.name.startswith("original bytes (G51e") for i in rep.items)
    text = page.read_bytes()
    original, block, _ = legacy.strip_mark(text)
    # one byte of the page of 2026-12-04 changed
    page.write_bytes(text.replace("走通演示".encode(), "走通演习".encode(), 1))
    assert "is not the page committed in 6ecf7d0" in bad()["original bytes"]
    # the banner reworded
    page.write_bytes(text.replace("真实运行 ·".encode(), "运行 ·".encode(), 1))
    assert "banner" in bad()
    # the mark moved above the <body> line
    lines = original.splitlines(keepends=True)
    page.write_bytes(lines[0] + block.encode() + b"".join(lines[1:]))
    assert "not right after the <body> line" in bad()["original bytes"]
    # a cited row dropped from the look log, or marked as a self-test
    page.write_bytes(text)
    log = root / legacy.OLD_PAGES[rel].looks_file
    rows = json.loads(log.read_text(encoding="utf-8"))
    log.write_text(json.dumps(rows[:2]), encoding="utf-8")
    assert "row 3 is not in the look log" in bad()["look rows"]
    log.write_text(
        json.dumps([rows[0], rows[1], dict(rows[2], kind="self-test")]),
        encoding="utf-8",
    )
    assert "says 'self-test'" in bad()["look rows"]
    log.write_text(json.dumps(rows), encoding="utf-8")
    assert not bad()
    # a page changed before it was marked is refused, and so is any page not on the list
    page.write_bytes(original.replace(b"</h1>", b" </h1>", 1))
    with pytest.raises(pg.BuildError, match="only the page as committed may be marked"):
        legacy.mark(rel, root)
    other = root / "knowledge" / "studies" / "2099-01-01_new" / "deliverable"
    other.mkdir(parents=True)
    (other / "deliverable.html").write_bytes(text)
    other_rel = (other / "deliverable.html").relative_to(root).as_posix()
    with pytest.raises(pg.BuildError, match="not an old page"):
        legacy.mark(other_rel, root)
    assert "old page" in bad(other_rel)
    # a folder without deliverable.json and without a listed page still fails the lead's check
    rep = d.check_backtest(other, paths)
    assert not rep.ok and [i.name for i in rep.items] == ["saved outputs"]


@pytest.mark.parametrize("sheet", ["trend_gate_hgb", "reversion_gate_logistic"])
def test_g50_tear_sheets_are_stamped_and_refuse_a_changed_byte(tmp_path, sheet):
    """G51e-b: G50's two QuantStats tear sheets carry the same seven-line mark; one changed byte is refused."""
    from alpha_research.backtests.reporting.ml_deliverable import legacy

    rel = f"{G50.relative_to(REPO).as_posix()}/deliverable/tearsheet_{sheet}.html"
    root = _old_root(tmp_path)
    # accepted: the committed sheet is the sheet of 2026-12-04 plus the mark, and every check passes
    data = (REPO / rel).read_bytes()
    original, block, _ = legacy.strip_mark(data)
    assert hashlib.sha256(original).hexdigest() == legacy.OLD_PAGES[rel].sha256
    assert block.count("\n") == 7 and f">{OLD_BANNER}</div>" in block
    assert all(ok for _, ok, _ in legacy.check_old_page(rel, root))
    # the sheets' floated columns leave <body> short, so only their mark adds flow-root (the banner then stays on
    # screen); G49's and G50's pages, merged in #220, keep their mark as it was
    assert "body{display:flow-root}" in block
    assert {p for p, e in legacy.OLD_PAGES.items() if e.flow_root} == {
        f"{G50.relative_to(REPO).as_posix()}/deliverable/tearsheet_{s}.html"
        for s in ("trend_gate_hgb", "reversion_gate_logistic")
    }
    # refused: one byte of the sheet changed, before or after the mark
    page = root / rel
    page.write_bytes(data.replace(b"Tearsheet", b"Tearsheat", 1))
    bad = {i: x for i, ok, x in legacy.check_old_page(rel, root) if not ok}
    assert "is not the page committed in 6ecf7d0" in bad["original bytes"]
    page.write_bytes(original.replace(b"Tearsheet", b"Tearsheat", 1))
    with pytest.raises(pg.BuildError, match="only the page as committed may be marked"):
        legacy.mark(rel, root)
