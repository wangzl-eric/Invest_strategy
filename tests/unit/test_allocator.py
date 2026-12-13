"""WP-5.1: portfolio allocator, allocator-book runner and the vol-matched benchmark."""

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import yaml

from alpha_research.backtests.run_manager import DEFAULT_RUN_ROOT
from alpha_research.backtests.runners.allocator_book import build_weights
from alpha_research.backtests.strategies.manifest import load_manifest
from alpha_research.factory.config import FactoryConfig, load_factory_config
from alpha_research.portfolio.allocator import (
    AllocatorError,
    AllocatorLimits,
    DrawdownRules,
    _TierState,
    _without,
    allocate,
    cap_budgets,
    erc_weights,
    inverse_vol_sleeve,
    ledoit_wolf,
    risk_contributions,
    sleeve_returns,
)
from alpha_research.review.engine import rebalance_dates
from alpha_research.review.ledger import manifest_spec_hash
from alpha_research.review.portfolio_benchmark import (
    benchmark_portfolio_payload,
    correlation_payload,
)
from alpha_research.review.replay import replay_at, to_review_result

pytestmark = pytest.mark.unit

SLEEVES = {"eq": ["E1", "E2"], "bd": ["B1", "B2"], "cm": ["C1"]}
VOLS = {"E1": 0.18, "E2": 0.22, "B1": 0.04, "B2": 0.08, "C1": 0.25}


def _prices(n=900, seed=1, cash=True):
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range("2010-01-01", periods=n)
    cols = list(VOLS)
    daily = np.array([VOLS[c] for c in cols]) / np.sqrt(252)
    shocks = rng.normal(0.0002, 1.0, (n, len(cols))) * daily
    shocks[:, 1] += 0.6 * shocks[:, 0]  # E2 correlated with E1
    px = pd.DataFrame(100 * np.cumprod(1 + shocks, axis=0), index=idx, columns=cols)
    if cash:
        px["CASH"] = 100 * np.cumprod(np.full(n, 1 + 0.02 / 252))
    return px


def _limits(**kw):
    base = dict(
        vol_target=0.10,
        max_risk_contribution=0.40,
        gross_max=1.5,
        drawdown_tiers=((-0.10, "halve_gross"), (-0.20, "flatten_and_review")),
        sources={},
    )
    base.update(kw)
    return AllocatorLimits(**base)


def _allocate(px, **kw):
    sleeves = {n: inverse_vol_sleeve(px, t, 63) for n, t in SLEEVES.items()}
    rebal = rebalance_dates(px.index, "monthly")
    kw.setdefault("cash_instruments", ["CASH"])
    return allocate(sleeves, px, rebal, kw.pop("limits", _limits()), **kw)


# --------------------------------------------------------------------- primitives
class TestRiskPrimitives:
    def test_erc_equalises_risk_contributions(self):
        rng = np.random.default_rng(0)
        a = rng.normal(size=(6, 6))
        cov = a @ a.T + 6 * np.eye(6)
        w = erc_weights(cov)
        assert w.sum() == pytest.approx(1.0)
        assert (w > 0).all()
        np.testing.assert_allclose(risk_contributions(w, cov), 1 / 6, atol=1e-8)

    def test_erc_respects_budgets(self):
        cov = np.diag([0.04, 0.01, 0.09])
        b = np.array([0.5, 0.3, 0.2])
        np.testing.assert_allclose(
            risk_contributions(erc_weights(cov, b), cov), b, atol=1e-8
        )

    def test_cap_budgets_water_fills(self):
        out = cap_budgets(np.array([0.7, 0.2, 0.1]), 0.4)
        assert out.sum() == pytest.approx(1.0)
        assert out.max() <= 0.4 + 1e-12
        assert out[1] / out[2] == pytest.approx(2.0)  # the rest keeps its proportions

    def test_cap_budgets_infeasible_fails_closed(self):
        with pytest.raises(AllocatorError, match="infeasible"):
            cap_budgets(np.array([0.5, 0.5]), 0.4)

    def test_ledoit_wolf_matches_sklearn_annualised(self):
        from sklearn.covariance import LedoitWolf

        x = np.random.default_rng(3).normal(0, 0.01, (300, 4))
        x[5, 2] = np.nan  # a NaN row is dropped
        clean = x[np.isfinite(x).all(axis=1)]
        np.testing.assert_allclose(
            ledoit_wolf(x), LedoitWolf().fit(clean).covariance_ * 252, rtol=1e-10
        )

    def test_sleeve_returns_hold_weights_one_bar(self):
        idx = pd.bdate_range("2024-01-01", periods=4)
        px = pd.DataFrame({"A": [100, 110, 121, 121.0]}, index=idx)
        w = pd.DataFrame({"A": [1.0, np.nan, 0.5, np.nan]}, index=idx)
        r = sleeve_returns({"s": w}, px)["s"]
        assert np.isnan(r.iloc[0])
        assert r.iloc[1] == pytest.approx(0.10)  # weight of day 0 earns day 1
        assert r.iloc[2] == pytest.approx(0.10)  # still the day-0 weight (ffill)
        assert r.iloc[3] == pytest.approx(0.0)


# ------------------------------------------------------------------------- limits
class TestLimits:
    def test_reads_factory_config(self):
        lim = AllocatorLimits.from_factory_config(load_factory_config())
        assert lim.vol_target == 0.10
        assert lim.max_risk_contribution == 0.40
        assert lim.gross_max == 1.5
        assert lim.drawdown_tiers == (
            (-0.10, "halve_gross"),
            (-0.20, "flatten_and_review"),
        )
        assert set(lim.sources.values()) == {"factory_config"}

    def test_missing_key_is_a_declared_provisional_default(self):
        cfg = FactoryConfig(raw={"objective": {}, "risk_limits": {}})
        lim = AllocatorLimits.from_factory_config(cfg)
        assert (lim.vol_target, lim.max_risk_contribution, lim.gross_max) == (
            0.10,
            0.40,
            1.5,
        )
        assert set(lim.sources.values()) == {"provisional_default"}

    def test_tighten_only(self):
        cfg = load_factory_config()
        lim = AllocatorLimits.from_factory_config(cfg, gross_max=1.0)
        assert lim.gross_max == 1.0 and lim.sources["gross_max"].startswith("tight")
        with pytest.raises(AllocatorError, match="loosens"):
            AllocatorLimits.from_factory_config(cfg, gross_max=2.0)


# ------------------------------------------------------------------ drawdown tiers
class TestDrawdownTiers:
    def _walk(self, navs, rules=DrawdownRules()):
        st = _TierState(_limits().drawdown_tiers, rules)
        return [(st.step(v), st.mult) for v in navs]

    def test_halve_then_restore_above_recovery_level(self):
        out = self._walk([1.0, 0.95, 0.89, 0.93, 0.951, 0.96])
        assert out[2] == ("halve_gross", 0.5)
        assert out[3] == (None, 0.5)  # −7%: still below the −5% recovery level
        assert out[4] == ("restore_full", 1.0)

    def test_flatten_reenter_half_then_probation(self):
        rules = DrawdownRules(recover_above=-0.05, flat_days=3, probation_days=2)
        navs = [1.0, 0.89, 0.79] + [0.79] * 3 + [0.80, 0.81]
        out = self._walk(navs, rules)
        assert out[1][0] == "halve_gross"
        assert out[2] == ("flatten_and_review", 0.0)
        assert [m for _, m in out[3:5]] == [0.0, 0.0]
        assert out[5] == ("reenter_half", 0.5)  # after flat_days, mark reset
        assert out[6] == (None, 0.5)
        assert out[7] == ("restore_full", 1.0)  # probation done


# ----------------------------------------------------------------------- allocate
class TestAllocate:
    def test_limits_hold_on_every_rebalance(self):
        res = _allocate(_prices(), max_weight=0.6)
        issued = res.weights.dropna(how="all")
        risky = issued.drop(columns=["CASH"])
        assert (risky.abs().sum(axis=1) <= 1.5 + 1e-9).all()
        assert (res.ex_ante_vol <= 0.10 + 1e-9).all()
        assert (res.risk_contributions.max(axis=1) <= 0.40 + 1e-9).all()
        assert (risky <= 0.6 + 1e-12).all().all()
        # idle budget sits in the cash ETF: weights sum to max(1, gross)
        total = issued.sum(axis=1)
        np.testing.assert_allclose(total, np.maximum(1.0, risky.sum(axis=1)))

    def test_no_look_ahead(self):
        px = _prices()
        full = _allocate(px).weights
        cut = px.index[600]
        future = px.copy()
        future.loc[cut + pd.Timedelta(days=1) :] *= 1.7  # change only the future
        alt = _allocate(future).weights
        pd.testing.assert_frame_equal(full.loc[:cut], alt.loc[:cut])

    def test_conditioner_after_leverage_sends_weight_to_cash(self):
        px = _prices()
        no_tiers = _limits(drawdown_tiers=())
        base = _allocate(px, limits=no_tiers)
        gate = pd.DataFrame(0.5, index=px.index, columns=list(VOLS))
        gated = _allocate(px, limits=no_tiers, conditioner=gate)
        rows = base.weights.dropna(how="all").index
        assert rows.equals(gated.weights.dropna(how="all").index)
        b = base.weights.loc[rows, list(VOLS)]
        g = gated.weights.loc[rows, list(VOLS)]
        # same budgets and scale (the gate is not re-levered); half the risky weight
        pd.testing.assert_series_equal(base.scale, gated.scale)
        np.testing.assert_allclose(g.values, 0.5 * b.values, atol=1e-12)
        idle = 1.0 - g.sum(axis=1)
        np.testing.assert_allclose(gated.weights.loc[rows, "CASH"], idle.clip(lower=0))

    def test_drawdown_tier_issues_rows_between_rebalances(self):
        px = _prices()
        crash = px.index[500]
        px.loc[crash:, ["E1", "E2", "C1", "B2"]] *= 0.55  # a one-day crash
        res = _allocate(px)
        assert any(
            e["event"] in ("halve_gross", "flatten_and_review") for e in res.events
        )
        ev = next(e for e in res.events if e["event"] != "restore_full")
        d = pd.Timestamp(ev["date"])
        assert d not in rebalance_dates(px.index, "monthly")
        assert res.weights.loc[d].notna().any()  # a target row on the tier day

    def test_needs_every_sleeve_live(self):
        px = _prices()
        px.loc[: px.index[400], "C1"] = np.nan  # commodity sleeve starts late
        res = _allocate(px)
        first = res.weights.dropna(how="all").index[0]
        assert first > px.index[400]


# ------------------------------------------------------------- a newly listed ETF
WITH_C2 = {**SLEEVES, "cm": ["C1", "C2"]}
# C2 lists on 2011-07-05: its returns so far on each month-end while it is young (63 to 125)
YOUNG = {"2011-09-30": 63, "2011-10-31": 84, "2011-11-30": 106}


def _prices_with_c2(listed="2011-07-05"):
    px = _prices()
    shocks = np.random.default_rng(7).normal(0.0002, 0.20 / np.sqrt(252), len(px))
    px["C2"] = 50 * np.cumprod(1 + shocks)
    px.loc[px.index < listed, "C2"] = np.nan
    return px


def _allocate_c2(rule, px=None, sleeves=WITH_C2, **kw):
    px = _prices_with_c2() if px is None else px
    units = {n: inverse_vol_sleeve(px, t, 63) for n, t in sleeves.items()}
    kw.setdefault("limits", _limits(drawdown_tiers=()))
    rebal = rebalance_dates(px.index, "monthly")
    return allocate(
        units,
        px,
        rebal,
        kw.pop("limits"),
        cash_instruments=["CASH"],
        short_history=rule,
        **kw,
    )


class TestNewEtf:
    """G126: a sleeve wants an ETF after 63 returns, the covariance needs 126 of them."""

    def test_old_rule_skips_the_whole_book_on_exactly_these_dates(self, caplog):
        with caplog.at_level("WARNING"):
            res = _allocate_c2("skip_rebalance")
        issued = res.weights.dropna(how="all").index
        rebal = rebalance_dates(res.weights.index, "monthly")
        later = rebal[rebal > issued[0]]
        assert [str(d.date()) for d in later.difference(issued)] == list(YOUNG)
        assert res.short_history["skipped_rebalances"] == list(YOUNG)
        # it is said out loud, with the ETF and its number of returns
        assert f"3 of {len(later)} rebalances" in caplog.text
        assert "2011-10-31 {'C2': 84}" in caplog.text

    def test_new_rule_rebalances_every_time_and_waits_for_the_etf(self, caplog):
        with caplog.at_level("WARNING"):
            res = _allocate_c2("leave_out")
        issued = res.weights.dropna(how="all")
        rebal = rebalance_dates(res.weights.index, "monthly")
        assert list(issued.index) == list(rebal[rebal >= issued.index[0]])
        assert (issued.loc[list(YOUNG), "C2"] == 0.0).all()
        assert (issued.loc[list(YOUNG), list(VOLS)] > 0).all().all()
        # it enters on the next month-end, with 128 returns
        assert issued.loc[:"2011-12-29", "C2"].eq(0.0).all()
        assert issued.loc["2011-12-30":, "C2"].gt(0.0).all()
        assert res.short_history["skipped_rebalances"] == [] and not caplog.records

    @pytest.mark.parametrize(
        "listed, returns, held", [("2011-07-07", 126, True), ("2011-07-08", 125, False)]
    )
    def test_126_returns_are_enough_and_125_are_not(self, listed, returns, held):
        px = _prices_with_c2(listed)
        assert px["C2"].loc[:"2011-12-30"].notna().sum() - 1 == returns
        res = _allocate_c2("leave_out", px=px)
        assert bool(res.weights.at[pd.Timestamp("2011-12-30"), "C2"] > 0) is held
        left_out = res.short_history["etfs"].get("2011-12-30")
        assert left_out == (None if held else {"C2": returns})

    def test_where_the_old_rule_rebalanced_nothing_changes(self):
        old = _allocate_c2("skip_rebalance").weights.dropna(how="all")
        new = _allocate_c2("leave_out").weights.dropna(how="all")
        assert len(new) == len(old) + len(YOUNG)
        pd.testing.assert_frame_equal(new.loc[old.index], old, check_exact=True)

    def test_first_young_date_is_the_book_without_the_etf(self):
        """Its first weight earns the next day, so until then the two books are the same."""
        day = "2011-09-30"
        new = _allocate_c2("leave_out")
        px = _prices_with_c2()
        never = _allocate_c2("leave_out", px=px.drop(columns="C2"), sleeves=SLEEVES)
        cols = [*VOLS, "CASH"]
        np.testing.assert_allclose(
            new.weights.loc[day, cols], never.weights.loc[day, cols], atol=1e-12
        )
        np.testing.assert_allclose(
            new.sleeve_weights.loc[day], never.sleeve_weights.loc[day], atol=1e-12
        )

    def test_the_rest_of_the_sleeve_carries_its_weight(self):
        px = _prices_with_c2()
        full = inverse_vol_sleeve(px, ["C1", "C2", "E1"], 63)
        less = inverse_vol_sleeve(px, ["C1", "E1"], 63)
        for day in YOUNG:
            assert full.loc[day, "C2"] > 0.2
            np.testing.assert_allclose(
                _without(full.loc[day], ["C2"]), less.loc[day], atol=1e-14
            )
        # long and short: gross 0.6 stays 0.6, signs and proportions stay
        unit = pd.Series({"A": 0.3, "B": -0.1, "NEW": 0.2, "NONE": np.nan})
        out = _without(unit, ["NEW", "elsewhere"])
        assert out[["A", "B"]].to_dict() == pytest.approx({"A": 0.45, "B": -0.15})
        assert np.isnan(out["NONE"]) and "NEW" not in out

    def test_limits_hold_while_the_etf_is_left_out(self):
        res = _allocate_c2("leave_out", max_weight=0.3)
        risky = res.weights.loc[list(YOUNG)].drop(columns=["CASH"])
        assert (risky.abs().sum(axis=1) <= 1.5 + 1e-9).all()
        assert (risky <= 0.3 + 1e-12).all().all()
        assert (res.ex_ante_vol.loc[list(YOUNG)] <= 0.10 + 1e-9).all()
        assert (res.risk_contributions.loc[list(YOUNG)] <= 0.40 + 1e-9).all().all()
        np.testing.assert_allclose(
            res.weights.loc[list(YOUNG)].sum(axis=1),
            np.maximum(1.0, risky.sum(axis=1)),
        )

    def test_a_sleeve_with_only_the_new_etf_waits_in_cash(self):
        px = _prices_with_c2()
        units = {n: inverse_vol_sleeve(px, t, 63) for n, t in SLEEVES.items()}
        # the commodity sleeve moves from C1 to C2 as soon as it may
        units["cm"] = units["cm"].assign(C2=0.0)
        units["cm"].loc["2011-09-30":] = [0.0, 1.0]
        res = allocate(
            units,
            px,
            rebalance_dates(px.index, "monthly"),
            _limits(drawdown_tiers=()),
            cash_instruments=["CASH"],
        )
        young = res.weights.loc[list(YOUNG)]
        assert (young[["C1", "C2"]] == 0.0).all().all()
        assert (young[["E1", "E2", "B1", "B2"]] > 0).all().all()
        assert res.weights.loc["2011-12-30", "C2"] > 0
        # with no other sleeve there is nothing to hold: an error, not a stale book
        for n in ("eq", "bd"):
            units[n] = units["cm"] * 0.5
        with pytest.raises(AllocatorError, match="2011-09-30: no sleeve holds"):
            allocate(
                units,
                px,
                rebalance_dates(px.index, "monthly"),
                _limits(),
                cov_window=252,
            )

    def test_no_look_ahead_with_a_new_etf(self):
        px = _prices_with_c2()
        full = _allocate_c2("leave_out", px=px).weights
        for cut in ("2011-10-31", "2011-12-30"):
            future = px.copy()
            future.loc[future.index > cut, "C2"] *= 1.7
            alt = _allocate_c2("leave_out", px=future).weights
            pd.testing.assert_frame_equal(full.loc[:cut], alt.loc[:cut])

    def test_diagnostics_name_the_etf_and_the_recorded_files_keep_their_keys(self):
        new = _allocate_c2("leave_out").diagnostics()
        assert new["short_history"] == {
            "rule": "leave_out",
            "min_returns": 126,
            "etfs": {d: {"C2": n} for d, n in YOUNG.items()},
            "skipped_rebalances": [],
        }
        json.dumps(new)
        # research_pack replays a recorded run and compares the keys of allocator.json
        old = _allocate_c2("skip_rebalance").diagnostics()
        assert set(new) - set(old) == {"short_history"}
        with pytest.raises(AllocatorError, match="short_history must be one of"):
            _allocate_c2("wait")


# ----------------------------------------------------------------- runner + review
class TestRunner:
    def test_weights_contract_and_attrs(self):
        px = _prices()
        params = {"sleeves": SLEEVES, "cash_instruments": ["CASH"], "gate": None}
        w = build_weights(px, None, params)
        alloc = w.attrs.pop("allocator")
        assert list(w.columns) == list(px.columns)
        assert alloc["diagnostics"]["limits"]["gross_max"] == 1.5
        assert set(alloc["sleeve_returns"].columns) == set(SLEEVES)
        cut = px.index[600]
        w2 = build_weights(px.loc[:cut], None, params)
        w2.attrs.clear()
        # the truncated run's last day is a partial-month "rebalance"; compare before it
        before = px.index[599]
        pd.testing.assert_frame_equal(w.loc[:before], w2.loc[:before])

    def test_param_above_the_factory_limit_clamps(self):
        px = _prices()
        params = {"sleeves": SLEEVES, "cash_instruments": ["CASH"], "gross_max": 2.1}
        w = build_weights(px, None, params)
        assert w.attrs["allocator"]["diagnostics"]["limits"]["gross_max"] == 1.5

    def test_short_history_default_is_what_the_recorded_runs_did(self):
        px = _prices_with_c2()
        params = {"sleeves": WITH_C2, "cash_instruments": ["CASH"]}
        rows = {
            rule: build_weights(px, None, {**params, **extra}).dropna(how="all").index
            for rule, extra in (
                ("default", {}),
                ("leave_out", {"short_history": "leave_out"}),
            )
        }
        missed = rows["leave_out"].difference(rows["default"])
        assert [str(d.date()) for d in missed] == list(YOUNG)

    def test_new_specs_of_this_runner_leave_a_new_etf_out(self):
        """The default stops the whole book; only the recorded spec may still rely on it."""
        for path in Path("alpha_research/research/pool").glob("*/manifest.yaml"):
            spec = yaml.safe_load(path.read_text())
            if spec["entrypoint"].endswith("allocator_book:build_weights"):
                if spec["strategy_id"] != "rp_trend_book_v1":
                    assert spec["params"].get("short_history") == "leave_out", path

    @pytest.mark.skipif(
        not (Path(DEFAULT_RUN_ROOT) / "d8cba4eb/stages").is_dir(),
        reason="needs the recorded run folder",
    )
    def test_recorded_run_still_replays_its_weights(self):
        """Run d8cba4eb on its own saved prices: the same targets and the same allocator.json."""
        from alpha_research.research_pack.stages import StageStore
        from alpha_research.review.pipeline import review_weights

        run = Path(DEFAULT_RUN_ROOT) / "d8cba4eb"
        store = StageStore(run)
        manifest = load_manifest(run / "manifest_snapshot.yaml")
        prices = store.get("01_data", "prices")
        weights, _, alloc = review_weights(manifest, prices, None)
        store.check("03_scores", "target_weights", weights)
        diag = json.loads(json.dumps(alloc["diagnostics"], default=str))
        store.check("02_features", "allocator", diag)
        assert diag["n_rebalances"] == 218

    def test_manifest_loads_and_hash_only_moves_when_set(self):
        m = load_manifest("alpha_research/research/pool/rp_trend_book_v1/manifest.yaml")
        assert m.benchmark_portfolio == {"SPY": 0.6, "IEF": 0.4}
        assert m.n_trials == 10
        h = manifest_spec_hash(m)
        assert (
            manifest_spec_hash(m.model_copy(update={"benchmark_portfolio": None})) != h
        )
        old = load_manifest(
            "alpha_research/research/pool/sector_rotation_v1/manifest.yaml"
        )
        assert old.benchmark_portfolio is None


class _Cfg:
    def design_capital(self):
        return 100_000.0

    def first_live_capital(self):
        return 50_000.0

    def financing_spread(self):
        return 0.0


class TestBenchmarkPortfolio:
    def test_vol_matched_mix_and_correlations(self):
        px = _prices(n=1000)
        px = px.rename(columns={"E1": "SPY", "B2": "IEF"})
        res = _allocate(px.rename(columns={"SPY": "E1", "IEF": "B2"}), conditioner=None)
        w = res.weights.rename(columns={"E1": "SPY", "B2": "IEF"})
        native = replay_at(
            w, px, 100_000.0, cost_id="proportional", bps=1.0, band=0.0, shift_bars=1
        )
        book = to_review_result(native, 100_000.0, 1.0, w)
        start = w.dropna(how="all").index[0]
        out = benchmark_portfolio_payload(
            book,
            {"SPY": 0.6, "IEF": 0.4},
            px,
            config=_Cfg(),
            cost_id="proportional",
            bps=1.0,
            shift_bars=1,
            band=0.0,
            rebalance="monthly",
            engine_kw={"shift_bars": 1, "cost_bps": 1.0},
            cash_instruments=["CASH"],
            start=start,
        )
        s = out["streams"]
        # ex-post match: the de-levered mix runs at the book's vol (whole-share noise)
        assert s["mix_vol_matched_ex_post"]["vol"] == pytest.approx(
            s["book"]["vol"], rel=0.05
        )
        assert out["match"]["k_ex_post"] < 1.0
        assert set(out["portfolio_criteria"]["results"]["ex_post"]) == {
            "P1_crisis_months",
            "P2_sharpe",
            "P3_max_drawdown",
        }
        assert out["portfolio_criteria"]["gating"] is False
        assert out["n_crisis_months"] >= 4
        assert "mix_vol_matched_ex_post" in out["first_live"]
        mix_daily = 0.6 * px["SPY"].pct_change() + 0.4 * px["IEF"].pct_change()
        corr = correlation_payload(
            res.sleeve_returns, book.daily_returns.loc[start:], mix_daily
        )
        assert corr["daily"]["eq"]["eq"] == pytest.approx(1.0)
        assert {"book", "benchmark_mix"} <= set(corr["monthly"])
