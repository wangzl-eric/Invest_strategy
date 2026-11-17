"""UP-8 planted-signal harness: isolation, simulator realism, planting, P&L truth.

Simulated data only. The screen / condition / review tests run the real pipeline
functions in the harness sandbox; nothing touches a real ledger or the pool.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from alpha_research.planted import harness as H
from alpha_research.planted.marker import SimulatedRunRefused, is_simulated
from alpha_research.planted.market import MarketModel, load_fit, sim_dates
from alpha_research.planted.plant import calibrate, gate_ic, plant
from alpha_research.signals.screen import embargo_cutoff


@pytest.fixture(scope="module")
def eq12():
    return MarketModel.for_universe("equity12")


@pytest.fixture(scope="module")
def path(eq12):
    return eq12.simulate(sim_dates(embargo_cutoff()), seed=11)


@pytest.fixture(scope="module")
def k_xs(eq12):
    return calibrate(eq12, "cross_sectional", 0.08, years=60, n_pilots=1)["k"]


@pytest.fixture()
def sandbox(tmp_path):
    sb = H.Sandbox.create(tmp_path / "planted")
    yield sb
    sb.session.close()


# ---------------------------------------------------------------------------
# Isolation: simulated ids never reach a real store
# ---------------------------------------------------------------------------


class TestIsolation:
    def test_marker(self):
        assert is_simulated("sim_planted_x") and is_simulated("SIM_SPY")
        assert not is_simulated("tsmom_12_1_track_a") and not is_simulated("SPY")
        assert not is_simulated("simple_momentum")

    def test_signal_ledger_refuses(self, test_db):
        from alpha_research.signals.ledger import SignalLedger

        with pytest.raises(SimulatedRunRefused):
            SignalLedger(session=test_db).record(
                signal_id="sim_planted_x", family="sim_planted"
            )

    def test_trial_ledger_refuses(self, test_db):
        from alpha_research.review.ledger import TrialLedger

        with pytest.raises(SimulatedRunRefused):
            TrialLedger(session=test_db).record(
                hypothesis_id="H",
                strategy_id="sim_planted_x",
                family="f",
                version=1,
                manifest_hash="h",
                run_id="r",
                verdict="PASS",
                sharpe=1.0,
                psr=1.0,
                dsr=1.0,
                n_trials_declared=1,
                n_trials_effective=1,
            )

    def test_pool_refuses(self, test_db, path, tmp_path):
        from alpha_research.pool.registry import PoolRegistry

        m = H.strategy_manifest(path, "cross_sectional", "iso", tmp_path / "s.parquet")
        with pytest.raises(SimulatedRunRefused):
            PoolRegistry(session=test_db).register(m, manifest_path="x")

    def test_sandbox_refuses_real_run_roots(self, tmp_path):
        for real in H.REAL_RUN_ROOTS:
            with pytest.raises(ValueError):
                H.Sandbox.create(tmp_path / real / "x")

    def test_sandbox_is_marked(self, sandbox):
        assert "SIMULATED" in (sandbox.root / "SIMULATED.txt").read_text()

    def test_specs_are_marked(self, path):
        m = H.signal_manifest(path, "time_series", "x")
        assert m.signal_id.startswith("sim_") and m.family.startswith("sim_")
        assert all(t.startswith("SIM_") for t in m.target_universe)
        assert "SIMULATED" in m.description


# ---------------------------------------------------------------------------
# Simulator realism
# ---------------------------------------------------------------------------


class TestSimulator:
    def test_fit_has_moments_only(self):
        fit = load_fit()
        assert "SPY" in fit["tickers"] and "corr" in fit
        spy = fit["tickers"]["SPY"]
        assert 0.10 < spy["vol_ann"] < 0.30 and spy["nu"] > 2

    def test_fat_tails_and_clustering(self, path):
        r = np.log(path.bars()["close"]).diff()
        r = r.where(pd.DataFrame(path.listed, index=r.index, columns=r.columns)).iloc[
            1:
        ]
        kurt = r.kurt()
        assert (kurt > 1.0).mean() > 0.9  # fat tails
        acf = r.abs().apply(lambda c: c.dropna().autocorr(5))
        assert (acf > 0.05).mean() > 0.9  # volatility clustering

    def test_cross_correlation_close_to_fit(self, eq12, path):
        r = path.bars()["close"].pct_change().iloc[1:]
        sim = r.corr().to_numpy()
        fit = load_fit()
        proxies = eq12.params().loc[path.tickers, "proxy"].tolist()
        idx = [fit["corr"]["tickers"].index(p) for p in proxies]
        target = np.asarray(fit["corr"]["matrix"])[np.ix_(idx, idx)]
        off = ~np.eye(len(proxies), dtype=bool)
        assert np.abs(sim[off] - target[off]).mean() < 0.08

    def test_vol_never_runs_away(self, eq12, path):
        from alpha_research.planted.market import TRADING_DAYS, VOL_CAP

        uncond = eq12.params().loc[path.tickers, "vol_ann"].to_numpy() / np.sqrt(
            TRADING_DAYS
        )
        assert (path.sigma <= VOL_CAP * uncond * (1 + 1e-9)).all()
        c = path.components()
        assert (c["gap"] > -0.9).all() and (c["intra"] > -0.9).all()

    def test_no_prices_before_inception(self, path):
        close = path.bars()["close"]
        assert close.isna().to_numpy()[~path.listed].all()
        assert close.notna().to_numpy()[path.listed].all()


# ---------------------------------------------------------------------------
# Planting
# ---------------------------------------------------------------------------


class TestPlant:
    def test_no_look_ahead(self, path):
        p = plant(path, "time_series", 0.02, seed=3)
        assert (p.push[0] == 0).all()
        # day t+1's push is the score of t times day t+1's vol (known at t)
        t = 500
        m = np.nan_to_num(p.score.to_numpy())
        assert np.allclose(p.push[t + 1], 0.02 * path.sigma[t + 1] * m[t])
        # the score does not depend on the path's noise
        other = MarketModel.for_universe("equity12").simulate(path.dates, seed=99)
        q = plant(other, "time_series", 0.02, seed=3)
        both = p.score.notna() & q.score.notna()
        assert np.allclose(p.score[both].fillna(0), q.score[both].fillna(0))

    def test_null_has_no_push(self, path):
        assert not plant(path, "cross_sectional", 0.0, seed=1).push.any()

    def test_cross_sectional_score_is_demeaned(self, path):
        s = plant(path, "cross_sectional", 0.01, seed=1).score
        assert s.mean(axis=1).abs().max() < 1e-12

    def test_calibrated_ic_hits_target(self, eq12, k_xs):
        fresh = eq12.simulate(
            sim_dates("2025-05-16", start="1945-01-01"), seed=5, listed_all=True
        )
        planted = gate_ic(fresh, plant(fresh, "cross_sectional", k_xs, seed=5))
        null = gate_ic(fresh, plant(fresh, "cross_sectional", 0.0, seed=5))
        assert abs((planted - null) - 0.08) < 0.015

    def test_calendar_decay(self, path):
        p = plant(path, "time_series", 0.02, seed=1, calendar_decay=1.0)
        assert np.abs(p.push[-5:]).max() < np.abs(p.push[1:200]).max() * 0.01


# ---------------------------------------------------------------------------
# The real pipeline on planted signals (sandboxed)
# ---------------------------------------------------------------------------


class TestPipeline:
    def test_screen_finds_strong_cross_sectional_edge(self, path, k_xs, sandbox):
        clock = embargo_cutoff()
        strong = H.run_screen(
            path,
            plant(path, "cross_sectional", k_xs, seed=2),
            sandbox,
            clock=clock,
            label="t_strong",
        )
        null = H.run_screen(
            path,
            plant(path, "cross_sectional", 0.0, seed=2),
            sandbox,
            clock=clock,
            label="t_null",
        )
        assert strong["would_pass"] and strong["ic"] > 0.05
        assert not null["would_pass"]
        assert strong["verdict_reported"] == "PROVISIONAL"  # nothing was recorded
        # the sandbox ledger stayed empty: record=False writes no row
        from core.models import SignalLedger as SignalLedgerRow

        assert sandbox.session.query(SignalLedgerRow).count() == 0

    def test_condition_finds_regime_edge(self, path, k_xs, sandbox):
        p = plant(path, "cross_sectional", 2 * k_xs, seed=4, conditional=True)
        out = H.run_condition(path, p, sandbox, clock=embargo_cutoff(), label="t_cond")
        assert out["delta_ic"] > 0.03 and out["would_pass"]

    def test_engine_books_the_known_pnl(self, path, k_xs):
        out = H.pnl_check(path, plant(path, "cross_sectional", k_xs, seed=2))
        assert out["weights_match"]
        assert out["max_abs_daily_diff"] < 1e-12
        assert abs(out["z_realized_vs_expected"]) < 4
        assert out["planted_ann"] > 0


# ---------------------------------------------------------------------------
# Study summary arithmetic
# ---------------------------------------------------------------------------


class TestStudySummary:
    def test_pass_at_other_trial_counts(self):
        from alpha_research.planted.study import screen_pass_at

        df = pd.DataFrame(
            {
                "p": [0.01, 0.03, 0.03],
                "p_max": [0.067] * 3,
                "baselines_pass": [True, True, False],
                "half_life_pass": [True, True, True],
            }
        )
        assert screen_pass_at(df, 1).tolist() == [True, True, False]
        assert screen_pass_at(df, 3).tolist() == [True, False, False]  # 0.09 > 0.067

    def test_smallest_detectable_ic(self):
        from alpha_research.planted.study import detectable

        t = pd.DataFrame(
            {
                "universe": ["u"] * 4,
                "scope": ["cross_sectional"] * 4,
                "target_ic": [0.0, 0.02, 0.03, 0.05],
                "power": [0.04, 0.5, 0.85, 1.0],
            }
        )
        row = detectable({"screen": t}).iloc[0]
        assert row.smallest_ic_80pct == 0.03 and row.false_positive_rate == 0.04
