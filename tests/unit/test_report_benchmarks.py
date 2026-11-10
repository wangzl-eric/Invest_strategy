"""Tests for the report benchmarks (RF-REPORT-1, 2026-11-09).

Covers the cumulative-excess series, the fixed-mix benchmark rebalanced on the strategy
calendar, the cash line, the manifest's ``report_benchmark`` default, and both reports
picking the new lines up from a run bundle. Presentation only — no gate or statistic.
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from pydantic import ValidationError

from alpha_research.backtests.reporting.benchmarks import (
    VOL_SCALE_CAP,
    VOL_WINDOW,
    ReportBenchmark,
    buy_and_hold_equity,
    cash_equity,
    cumulative_excess,
    excess_summary,
    fixed_mix_returns,
    growth_of_one,
    load_cash,
    parse_mix,
    resolve_benchmark,
    vol_match_scale,
    vol_matched_benchmark,
    vol_matched_returns,
)
from alpha_research.backtests.strategies.manifest import StrategyManifest, load_manifest
from alpha_research.review.ledger import manifest_spec_hash

REPO_ROOT = Path(__file__).resolve().parents[2]


def _prices(n=300, seed=3):
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range("2020-01-01", periods=n)
    return pd.DataFrame(
        100 * (1 + rng.normal(0.0003, 0.01, (n, 2))).cumprod(axis=0),
        index=idx,
        columns=["SHY", "TLT"],
    )


def _manual_fixed_mix(prices, mix, resets):
    """Independent reference: hold units between resets, reset at the close."""
    tickers = list(mix)
    units = {t: mix[t] / prices[t].iloc[0] for t in tickers}
    values = []
    for dt in prices.index:
        v = sum(units[t] * prices.at[dt, t] for t in tickers)
        values.append(v)
        if dt in resets:
            units = {t: mix[t] * v / prices.at[dt, t] for t in tickers}
    return pd.Series(values, index=prices.index)


# ---------------------------------------------------------------------------
# Excess series
# ---------------------------------------------------------------------------


@pytest.mark.unit
class TestCumulativeExcess:
    def test_zero_when_identical(self):
        eq = growth_of_one(pd.Series(0.001, index=pd.bdate_range("2021", periods=50)))
        ex = cumulative_excess(eq * 100_000, eq)  # scale does not matter
        assert np.allclose(ex.values, 0.0)

    def test_difference_of_growth_curves(self):
        idx = pd.bdate_range("2021-01-01", periods=3)
        s = pd.Series([100.0, 110.0, 121.0], index=idx)
        b = pd.Series([50.0, 50.0, 45.0], index=idx)
        ex = cumulative_excess(s, b)
        assert ex.tolist() == pytest.approx([0.0, 0.10, 0.31])

    def test_sign_flips_when_strategy_falls_behind(self):
        idx = pd.bdate_range("2021-01-01", periods=4)
        s = pd.Series([1.0, 1.05, 0.95, 0.90], index=idx)
        b = pd.Series([1.0, 1.00, 1.00, 1.00], index=idx)
        ex = cumulative_excess(s, b)
        assert ex.iloc[1] > 0 and ex.iloc[2] < 0 and ex.iloc[3] < 0

    def test_benchmark_forward_filled_onto_strategy_dates(self):
        idx = pd.bdate_range("2021-01-01", periods=5)
        s = pd.Series(1.0, index=idx)
        b = pd.Series([1.0, 1.2], index=idx[[0, 2]])  # sparse benchmark
        ex = cumulative_excess(s, b)
        assert list(ex.index) == list(idx)
        assert ex.tolist() == pytest.approx([0.0, 0.0, -0.2, -0.2, -0.2])

    def test_summary_numbers(self):
        idx = pd.bdate_range("2021-01-01", periods=600)
        s = growth_of_one(pd.Series(0.0004, index=idx))
        b = growth_of_one(pd.Series(0.0002, index=idx))
        from alpha_research.backtests.reporting.benchmarks import ReportBenchmark

        out = excess_summary(s, ReportBenchmark("B", b, "ticker", "test"), None)
        raw = out["raw"]
        assert raw["final_excess"] == pytest.approx(s.iloc[-1] - b.iloc[-1], rel=1e-12)
        assert raw["cagr_excess"] > 0
        assert raw["monthly_hit_rate"] == pytest.approx(1.0)
        assert "cash" not in out
        # constant returns have zero vol: no vol-matched view, raw still reported
        assert "vol_matched" not in out


# ---------------------------------------------------------------------------
# Vol-matched benchmark
# ---------------------------------------------------------------------------


def _rets(n=400, seed=9):
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range("2019-01-01", periods=n)
    b = pd.Series(rng.normal(0.0004, 0.012, n), index=idx)
    return idx, b


@pytest.mark.unit
class TestVolMatch:
    def test_scale_uses_window_ending_at_t_minus_1(self):
        idx, b = _rets()
        s = 0.5 * b + pd.Series(np.random.default_rng(1).normal(0, 0.002, len(b)), idx)
        k = vol_match_scale(s, b)
        t = 200
        win = slice(t - VOL_WINDOW, t)  # rows t-63 … t-1
        expected = s.iloc[win].std() / b.iloc[win].std()
        assert k.iloc[t] == pytest.approx(expected, rel=1e-12)

    def test_warm_up_is_nan(self):
        idx, b = _rets()
        k = vol_match_scale(b * 0.5, b)
        assert k.iloc[:VOL_WINDOW].isna().all()
        assert k.iloc[VOL_WINDOW:].notna().all()

    def test_no_look_ahead(self):
        """Changing day t's (and later) returns never moves k at t or before."""
        idx, b = _rets()
        s = 0.4 * b
        k0 = vol_match_scale(s, b)
        t = 250
        s2, b2 = s.copy(), b.copy()
        s2.iloc[t:] *= 7.0
        b2.iloc[t:] *= -3.0
        k1 = vol_match_scale(s2, b2)
        pd.testing.assert_series_equal(k0.iloc[: t + 1], k1.iloc[: t + 1])
        assert not np.isclose(k0.iloc[t + 1], k1.iloc[t + 1])

    def test_scale_is_capped(self):
        idx, b = _rets()
        k = vol_match_scale(10.0 * b, b).dropna()  # true ratio 10x
        assert (k == VOL_SCALE_CAP).all()
        assert (vol_match_scale(-0.0 * b, b).dropna() == 0.0).all()

    def test_zero_benchmark_vol_gives_no_scale(self):
        idx, b = _rets()
        flat = pd.Series(0.0, index=idx)
        assert vol_match_scale(b, flat).isna().all()

    def test_proportional_book_has_zero_vol_matched_excess(self):
        """s = 0.5·b ⇒ k = 0.5 and, with no cash, the matched benchmark *is* s."""
        idx, b = _rets()
        s = 0.5 * b
        r = vol_matched_returns(s, b)
        assert r.index[0] == idx[VOL_WINDOW]
        assert np.allclose(r.values, s.loc[r.index].values)

    def test_remainder_earns_cash(self):
        idx, b = _rets()
        rf = pd.Series(0.0001, index=idx)
        s = 0.25 * b
        r = vol_matched_returns(s, b, rf)
        expected = 0.25 * b + 0.75 * rf
        assert np.allclose(r.values, expected.loc[r.index].values)

    def test_benchmark_object_and_summary(self):
        idx, b = _rets()
        s = 0.3 * b + 0.0002
        bench = ReportBenchmark("B", growth_of_one(b), "ticker", "test")
        vm = vol_matched_benchmark(growth_of_one(s), bench)
        assert vm.kind == "vol_matched" and vm.label == "B, vol-matched"
        assert vm.equity.index[0] > idx[VOL_WINDOW - 1]
        out = excess_summary(growth_of_one(s), bench, None)
        assert {"raw", "vol_matched", "benchmark_vm"} <= set(out)
        # a 0.3x book with positive drift lags the raw benchmark but beats it at equal risk
        assert out["vol_matched"]["final_excess"] > out["raw"]["final_excess"]
        assert out["benchmark_vm"]["vol"] < out["benchmark"]["vol"]


# ---------------------------------------------------------------------------
# Fixed-mix benchmark
# ---------------------------------------------------------------------------


@pytest.mark.unit
class TestFixedMix:
    def test_matches_independent_monthly_reference(self):
        from alpha_research.review.engine import rebalance_dates

        px = _prices()
        mix = {"SHY": 0.5, "TLT": 0.5}
        r = fixed_mix_returns(px, mix, "monthly")
        ref = _manual_fixed_mix(px, mix, set(rebalance_dates(px.index, "monthly")))
        assert np.allclose(growth_of_one(r).values, (ref / ref.iloc[0]).values)

    def test_daily_rebalance_is_weighted_average_of_returns(self):
        px = _prices()
        r = fixed_mix_returns(px, {"SHY": 0.3, "TLT": 0.7}, "daily")
        asset = px.pct_change()
        expected = 0.3 * asset["SHY"] + 0.7 * asset["TLT"]
        assert np.allclose(r.iloc[1:].values, expected.iloc[1:].values)
        assert r.iloc[0] == 0.0

    def test_rebalancing_differs_from_drift(self):
        px = _prices(n=500)
        mix = {"SHY": 0.5, "TLT": 0.5}
        monthly = growth_of_one(fixed_mix_returns(px, mix, "monthly"))
        drift = buy_and_hold_equity(px)  # never rebalanced
        assert not np.allclose(monthly.values, drift.values)

    def test_single_asset_mix_is_that_asset(self):
        px = _prices()
        eq = growth_of_one(fixed_mix_returns(px, {"TLT": 1.0}, "monthly"))
        assert np.allclose(eq.values, (px["TLT"] / px["TLT"].iloc[0]).values)

    def test_starts_when_all_tickers_have_prices(self):
        px = _prices()
        px.iloc[:10, 1] = np.nan  # TLT lists late
        r = fixed_mix_returns(px, {"SHY": 0.5, "TLT": 0.5}, "monthly")
        assert r.index[0] == px.index[10]

    def test_missing_ticker_raises(self):
        with pytest.raises(KeyError):
            fixed_mix_returns(_prices(), {"SHY": 0.5, "IEF": 0.5})

    @pytest.mark.parametrize(
        "mix", [{}, {"SHY": 0.6, "TLT": 0.6}, {"SHY": 1.5, "TLT": -0.5}]
    )
    def test_invalid_mix_rejected(self, mix):
        with pytest.raises(ValueError):
            fixed_mix_returns(_prices(), mix)

    def test_parse_mix(self):
        assert parse_mix("shy=0.5, TLT:0.5") == {"SHY": 0.5, "TLT": 0.5}
        with pytest.raises(ValueError):
            parse_mix("SHY=0.5")


@pytest.mark.unit
def test_cash_equity_compounds_daily_rate():
    idx = pd.bdate_range("2021-01-01", periods=4)
    rf = pd.Series(0.0001, index=idx)
    c = cash_equity(rf, idx)
    assert c.iloc[0] == 1.0
    assert c.iloc[-1] == pytest.approx(1.0001**3)


# ---------------------------------------------------------------------------
# Manifest field
# ---------------------------------------------------------------------------


def _payload(**overrides):
    payload = {
        "strategy_id": "test_strategy",
        "name": "Test Strategy",
        "track": "etf_rotation",
        "universe": ["SHY", "IEF", "TLT"],
        "entrypoint": "alpha_research.backtests.runners.sector_rotation:build_weights",
    }
    payload.update(overrides)
    return payload


@pytest.mark.unit
class TestManifestReportBenchmark:
    def test_defaults_to_none(self):
        m = StrategyManifest.model_validate(_payload())
        assert m.report_benchmark is None
        assert "report_benchmark" not in m.to_yaml()  # absent stays absent

    def test_accepts_fixed_mix_and_round_trips(self, tmp_path):
        m = StrategyManifest.model_validate(
            _payload(report_benchmark={"SHY": 0.5, "TLT": 0.5})
        )
        path = m.save(tmp_path / "manifest.yaml")
        assert load_manifest(path).report_benchmark == {"SHY": 0.5, "TLT": 0.5}

    def test_rejects_weights_not_summing_to_one(self):
        with pytest.raises(ValidationError, match="sum to 1"):
            StrategyManifest.model_validate(
                _payload(report_benchmark={"SHY": 0.5, "TLT": 0.4})
            )

    def test_not_part_of_the_spec_hash(self):
        a = StrategyManifest.model_validate(_payload())
        b = StrategyManifest.model_validate(
            _payload(report_benchmark={"SHY": 0.5, "TLT": 0.5})
        )
        assert manifest_spec_hash(a) == manifest_spec_hash(b)

    def test_checked_in_pool_manifests_still_load(self):
        paths = sorted(
            (REPO_ROOT / "alpha_research/research/pool").glob("*/manifest.yaml")
        )
        assert paths
        for p in paths:  # every declared report benchmark is a valid mix
            mix = load_manifest(p).report_benchmark
            assert mix is None or abs(sum(mix.values()) - 1.0) < 1e-9

    def test_rp_trend_book_declares_6040_without_changing_its_hash(self):
        import yaml

        path = REPO_ROOT / "alpha_research/research/pool/rp_trend_book_v1/manifest.yaml"
        m = load_manifest(path)
        assert m.report_benchmark == {"SPY": 0.6, "IEF": 0.4}
        raw = yaml.safe_load(path.read_text())
        raw.pop("report_benchmark")
        assert manifest_spec_hash(StrategyManifest.model_validate(raw)) == (
            manifest_spec_hash(m)
        )


# ---------------------------------------------------------------------------
# Bundle resolution + both reports
# ---------------------------------------------------------------------------


def _bundle(run_dir, *, mix=None, with_rf=True, n=400):
    from alpha_research.backtests.reporting.performance import (
        compute_performance_metrics,
    )

    px = _prices(n=n, seed=5)
    idx = px.index
    r = 0.5 * px["TLT"].pct_change().fillna(0) + 0.0002
    equity = (1 + r).cumprod() * 100_000
    run_dir.mkdir(parents=True, exist_ok=True)
    r.to_frame("returns").to_parquet(run_dir / "daily_returns.parquet")
    pd.DataFrame({"date": idx, "portfolio_value": equity.values}).to_parquet(
        run_dir / "equity_curve.parquet"
    )
    (run_dir / "metrics.json").write_text(
        json.dumps({"strategy_name": "Dur", "sharpe_ratio": 0.5})
    )
    (run_dir / "performance.json").write_text(
        json.dumps(compute_performance_metrics(r))
    )
    px.reset_index(names="date").to_parquet(run_dir / "prices.parquet")
    snap = {
        "strategy_id": "dur",
        "name": "Dur",
        "universe": ["SHY", "TLT"],
        "rebalance": {"frequency": "monthly"},
    }
    if mix:
        snap["report_benchmark"] = mix
        px.reset_index(names="date").to_parquet(
            run_dir / "benchmark_mix_prices.parquet"
        )
    import yaml

    (run_dir / "manifest_snapshot.yaml").write_text(yaml.safe_dump(snap))
    if with_rf:
        pd.DataFrame({"date": idx, "rf_daily": 0.04 / 252}).to_parquet(
            run_dir / "risk_free.parquet"
        )
    return idx


@pytest.mark.unit
class TestBundleResolution:
    def test_default_is_equal_weight_buy_and_hold(self, tmp_path):
        idx = _bundle(tmp_path / "r")
        b = resolve_benchmark(tmp_path / "r", {"universe": ["SHY", "TLT"]}, idx)
        assert b.kind == "equal_weight"
        assert "equal-weight" in b.label

    def test_manifest_mix_wins(self, tmp_path):
        mix = {"SHY": 0.5, "TLT": 0.5}
        idx = _bundle(tmp_path / "r", mix=mix)
        snap = {"universe": ["SHY", "TLT"], "report_benchmark": mix}
        b = resolve_benchmark(tmp_path / "r", snap, idx)
        assert b.kind == "fixed_mix" and "50% SHY / 50% TLT" in b.label

    def test_override_mix_beats_manifest(self, tmp_path):
        idx = _bundle(tmp_path / "r", mix={"SHY": 0.5, "TLT": 0.5})
        b = resolve_benchmark(
            tmp_path / "r",
            {"report_benchmark": {"SHY": 0.5, "TLT": 0.5}},
            idx,
            benchmark_mix={"SHY": 0.2, "TLT": 0.8},
        )
        assert "20% SHY / 80% TLT" in b.label

    def test_cash_absent_without_file_and_no_fetch(self, tmp_path):
        idx = _bundle(tmp_path / "r", with_rf=False)
        assert load_cash(tmp_path / "r", idx) is None
        idx = _bundle(tmp_path / "s")
        c = load_cash(tmp_path / "s", idx)
        assert c.iloc[0] == 1.0 and c.iloc[-1] > 1.0


@pytest.mark.unit
def test_both_reports_show_fixed_mix_cash_and_excess(tmp_path):
    from alpha_research.backtests.reporting.professional_report import (
        render_professional_report,
    )
    from alpha_research.backtests.reporting.report import render_backtest_report

    run_root = tmp_path / "runs"
    _bundle(run_root / "dur1", mix={"SHY": 0.5, "TLT": 0.5})
    out = tmp_path / "out"
    i2 = render_backtest_report("dur1", run_root=run_root, out_dir=out)
    i3 = render_professional_report("dur1", run_root=run_root, out_dir=out)
    for info in (i2, i3):
        assert info["benchmark"] == "Fixed mix 50% SHY / 50% TLT (monthly)"
        assert info["cash_line"] is True
    for name in ("report.md", "03_PROFESSIONAL_REPORT.md"):
        text = (out / name).read_text()
        assert "## Excess vs benchmark" in text
        assert "Fixed mix 50% SHY / 50% TLT (monthly)" in text
        assert "Cash (T-bill)" in text
        assert (
            "vol-matched" in text and "| cumulative excess | raw (headline) |" in text
        )
    if i2["matplotlib"]:
        assert (out / "charts" / "equity_drawdown.png").exists()
        assert (out / "charts_pro" / "return_vs_buyhold.png").exists()


@pytest.mark.unit
def test_reports_without_new_inputs_still_render(tmp_path):
    """An old bundle (no risk_free / mix files, no prices) renders as before."""
    from alpha_research.backtests.reporting.report import render_backtest_report

    run_root = tmp_path / "runs"
    run_dir = run_root / "old"
    _bundle(run_dir, with_rf=False)
    (run_dir / "prices.parquet").unlink()
    info = render_backtest_report("old", run_root=run_root, out_dir=tmp_path / "o")
    assert info["benchmark"] is None and info["cash_line"] is False
    text = (tmp_path / "o" / "report.md").read_text()
    assert "## Excess vs benchmark" not in text
    assert "## Promotion gates" in text
