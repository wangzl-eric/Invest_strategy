"""A2 returns engine: golden cases for TWR with flows, MWR, drawdown, shared ratios.

All numbers are hand-computable; synthetic data only.
"""
from datetime import datetime

import numpy as np
import pandas as pd
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from core.performance import compute_performance_metrics
from core.returns import (
    daily_twr,
    flows_per_interval,
    load_nav_and_flows,
    money_weighted_return,
    portfolio_metrics,
    twr_index,
)

pytestmark = pytest.mark.unit


def _s(values: dict) -> pd.Series:
    return pd.Series(
        list(values.values()), index=pd.to_datetime(list(values)), dtype=float
    )


class TestDailyTWR:
    def test_no_flows_equals_nav_pct_change(self):
        nav = _s({"2026-01-05": 100, "2026-01-06": 102, "2026-01-07": 99.96})
        expected = nav.pct_change().iloc[1:]
        pd.testing.assert_series_equal(
            daily_twr(nav), expected, check_names=False, check_freq=False
        )

    def test_deposit_is_not_a_gain(self):
        # +50 deposit on day 2: (160 - 100 - 50) / 100 = 10%, then 176/160 - 1 = 10%
        nav = _s({"2026-01-05": 100, "2026-01-06": 160, "2026-01-07": 176})
        r = daily_twr(nav, _s({"2026-01-06": 50}))
        assert r.tolist() == pytest.approx([0.10, 0.10])
        assert twr_index(r).iloc[-1] - 1 == pytest.approx(0.21)

    def test_withdrawal_is_not_a_loss(self):
        nav = _s({"2026-01-05": 100, "2026-01-06": 60})
        assert daily_twr(nav, _s({"2026-01-06": -50})).tolist() == pytest.approx([0.10])

    def test_weekend_flow_counts_on_next_nav_day(self):
        nav = _s({"2026-01-09": 100, "2026-01-12": 160})  # Fri, Mon
        assert daily_twr(nav, _s({"2026-01-10": 50})).tolist() == pytest.approx([0.10])

    def test_flows_outside_the_nav_span_are_ignored(self):
        dates = pd.to_datetime(["2026-01-05", "2026-01-06"])
        f = flows_per_interval(
            dates, _s({"2026-01-04": 7, "2026-01-05": 9, "2026-01-08": 11})
        )
        assert f.tolist() == [0.0, 0.0]

    def test_intraday_timestamps_and_duplicates_collapse_to_one_day(self):
        nav = pd.Series(
            [100.0, 110.0, 111.0],
            index=pd.to_datetime(
                ["2026-01-05", "2026-01-06", "2026-01-06 15:00"], format="ISO8601"
            ),
        )
        assert daily_twr(nav).tolist() == pytest.approx([0.11])

    def test_non_positive_previous_nav_has_no_return(self):
        nav = _s({"2026-01-05": 0, "2026-01-06": 100, "2026-01-07": 110})
        r = daily_twr(nav, _s({"2026-01-06": 100}))
        assert r.index.tolist() == [pd.Timestamp("2026-01-07")]


class TestMoneyWeighted:
    def test_no_flows_one_year(self):
        nav = _s({"2025-01-01": 100, "2026-01-01": 110})
        mwr = money_weighted_return(nav)
        assert mwr["annualized"] == pytest.approx(0.10, abs=1e-9)
        assert mwr["period"] == pytest.approx(0.10, abs=1e-9)

    def test_irr_solves_npv_with_a_mid_year_deposit(self):
        nav = _s({"2025-01-01": 100, "2025-07-02": 205, "2026-01-01": 220})
        flows = _s({"2025-07-02": 100})
        r = money_weighted_return(nav, flows)["annualized"]
        t_dep = (pd.Timestamp("2025-07-02") - pd.Timestamp("2025-01-01")).days / 365
        npv = -100 - 100 / (1 + r) ** t_dep + 220 / (1 + r)
        assert npv == pytest.approx(0.0, abs=1e-6)

    def test_deposit_before_a_loss_hurts_mwr_not_twr(self):
        # Half 1: +10% on 100. Deposit 110 (doubling capital). Half 2: -10% on 220.
        nav = _s({"2025-01-01": 100, "2025-07-02": 220, "2026-01-01": 198})
        flows = _s({"2025-07-02": 110})
        twr = twr_index(daily_twr(nav, flows)).iloc[-1] - 1
        assert twr == pytest.approx(1.10 * 0.90 - 1)  # -1%, timing-neutral
        assert money_weighted_return(nav, flows)["period"] < twr

    def test_starts_at_first_funded_day(self):
        # Account opened with 0, funded with 100 on day 2, grows 10% over a year
        nav = _s({"2024-12-31": 0, "2025-01-01": 100, "2026-01-01": 110})
        flows = _s({"2025-01-01": 100})
        assert money_weighted_return(nav, flows)["annualized"] == pytest.approx(
            0.10, abs=1e-9
        )


class TestPortfolioMetrics:
    @pytest.fixture
    def nav_and_flows(self):
        rng = np.random.default_rng(7)
        dates = pd.bdate_range("2025-01-01", periods=300)
        r = rng.normal(0.0004, 0.01, len(dates))
        nav = pd.Series(1_000_000 * np.cumprod(1 + r), index=dates)
        flows = pd.Series([200_000.0, -150_000.0], index=dates[[100, 200]])
        nav.iloc[100:] += 200_000  # deposit lands that day and stays
        nav.iloc[200:] -= 150_000
        return nav, flows

    def test_ratios_match_the_shared_suite_on_the_twr_series(self, nav_and_flows):
        nav, flows = nav_and_flows
        m = portfolio_metrics(nav, flows)
        ref = compute_performance_metrics(daily_twr(nav, flows))
        for key in ("sharpe", "sortino", "calmar"):
            assert m["risk_adjusted"][key] == pytest.approx(ref["risk_adjusted"][key])
        assert m["risk"]["max_drawdown"] == pytest.approx(ref["risk"]["max_drawdown"])

    def test_research_reexport_is_the_same_function(self):
        from alpha_research.backtests.reporting import performance as research

        assert research.compute_performance_metrics is compute_performance_metrics

    def test_flow_summary_and_twr_block(self, nav_and_flows):
        nav, flows = nav_and_flows
        m = portfolio_metrics(nav, flows)
        assert m["flows"] == {
            "net": pytest.approx(50_000.0),
            "deposits": pytest.approx(200_000.0),
            "withdrawals": pytest.approx(-150_000.0),
            "n_flow_days": 2,
        }
        assert m["twr"]["total_return"] == pytest.approx(m["returns"]["total_return"])
        assert np.isfinite(m["money_weighted"]["annualized"])

    def test_withdrawal_does_not_show_as_drawdown(self):
        nav = _s({"2026-01-05": 100, "2026-01-06": 101, "2026-01-07": 51})
        m = portfolio_metrics(nav, _s({"2026-01-07": -50}))
        assert m["risk"]["max_drawdown"] == pytest.approx(0.0)

    def test_too_short(self):
        assert portfolio_metrics(_s({"2026-01-05": 100}))["available"] is False


def test_load_nav_and_flows_uses_only_external_flows():
    from core.models import Base, CashTransaction, PnLHistory

    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine)()
    acct = "U0000000"
    for day, nav in ((5, 100.0), (6, 160.0)):
        db.add(
            PnLHistory(
                account_id=acct, date=datetime(2026, 1, day), net_liquidation=nav
            )
        )
    common = dict(account_id=acct, currency="HKD", fx_rate_to_base=1.0)
    db.add_all(
        [
            CashTransaction(
                transaction_id="1",
                date_time=datetime(2026, 1, 6),
                report_date=datetime(2026, 1, 6),
                type="Deposits/Withdrawals",
                is_external_flow=True,
                amount=50.0,
                amount_in_base=50.0,
                **common,
            ),
            CashTransaction(
                transaction_id="2",
                date_time=datetime(2026, 1, 6),
                report_date=datetime(2026, 1, 6),
                type="Dividends",
                is_external_flow=False,
                amount=3.0,
                amount_in_base=3.0,
                **common,
            ),
        ]
    )
    db.commit()

    nav, flows = load_nav_and_flows(db, acct)
    assert nav.tolist() == [100.0, 160.0]
    assert flows.tolist() == [50.0]
    assert daily_twr(nav, flows).tolist() == pytest.approx([0.10])
