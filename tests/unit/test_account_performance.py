"""A9: /performance computed on read from end-of-day NAV (no performance_metrics table).

Synthetic account (U0000000) and invented numbers only.
"""
import asyncio
from contextlib import contextmanager
from datetime import datetime

import pandas as pd
import pytest
from fastapi import Response
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import core.account_performance as ap
from core.models import (
    Base,
    CashTransaction,
    FxRate,
    PerformanceMetric,
    PnLHistory,
    Trade,
)
from core.performance import compute_performance_metrics
from core.returns import daily_twr

pytestmark = pytest.mark.unit

ACCT = "U0000000"
DAYS = pd.to_datetime(
    ["2026-01-05", "2026-01-06", "2026-01-07", "2026-01-08", "2026-01-09"]
)
# 1,000,000 → +1% → deposit 100,000 on the 7th with a flat market → −2% → +0.5%
NAV = pd.Series(
    [1_000_000.0, 1_010_000.0, 1_110_000.0, 1_087_800.0, 1_093_239.0], index=DAYS
)
FLOWS = pd.Series([100_000.0], index=pd.to_datetime(["2026-01-07"]))


def _run(coro):
    loop = asyncio.new_event_loop()
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


@pytest.fixture
def db(monkeypatch):
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine, autoflush=False)

    @contextmanager
    def _ctx():
        s = Session()
        try:
            yield s
            s.commit()
        finally:
            s.close()

    monkeypatch.setattr("dashboard.backend.export.get_db_context", _ctx)
    ap.clear_cache()
    s = Session()
    for day, nav in NAV.items():
        s.add(
            PnLHistory(account_id=ACCT, date=day.to_pydatetime(), net_liquidation=nav)
        )
    s.add(
        CashTransaction(
            account_id=ACCT,
            transaction_id="9004",
            date_time=datetime(2026, 1, 7),
            report_date=datetime(2026, 1, 7),
            type="Deposits/Withdrawals",
            is_external_flow=True,
            currency="HKD",
            amount=100_000,
            amount_in_base=100_000,
            base_currency="HKD",
        )
    )
    s.commit()
    yield s
    s.close()
    ap.clear_cache()


def _trades():
    return pd.DataFrame(
        {
            "date": pd.to_datetime(
                [
                    "2026-01-06 10:00",
                    "2026-01-07 11:00",
                    "2026-01-08 12:00",
                    "2026-01-08 13:00",
                ]
            ),
            "realized": [0.0, 300.0, -100.0, 50.0],
        }
    )


class TestPerformanceRows:
    def test_daily_twr_strips_the_deposit(self):
        rows = ap.performance_rows(NAV, FLOWS)
        assert [r["date"] for r in rows] == list(DAYS[1:].to_pydatetime())
        assert [round(r["daily_return"], 10) for r in rows] == [0.01, 0.0, -0.02, 0.005]
        assert rows[-1]["cumulative_return"] == pytest.approx(1.01 * 0.98 * 1.005 - 1)

    def test_last_row_matches_the_shared_suite(self):
        rows = ap.performance_rows(NAV, FLOWS)
        suite = compute_performance_metrics(daily_twr(NAV, FLOWS))
        assert rows[-1]["sharpe_ratio"] == pytest.approx(
            suite["risk_adjusted"]["sharpe"]
        )
        assert rows[-1]["sortino_ratio"] == pytest.approx(
            suite["risk_adjusted"]["sortino"]
        )
        assert rows[-1]["max_drawdown"] == pytest.approx(suite["risk"]["max_drawdown"])

    def test_ratios_need_two_returns(self):
        rows = ap.performance_rows(NAV, FLOWS)
        assert rows[0]["sharpe_ratio"] is None
        assert rows[0]["max_drawdown"] == 0.0
        # no losing day yet on day 2: Sortino undefined
        assert rows[1]["sortino_ratio"] is None
        assert rows[2]["max_drawdown"] == pytest.approx(-0.02)

    def test_trade_statistics_are_cumulative(self):
        rows = ap.performance_rows(NAV, FLOWS, _trades())
        by_day = {r["date"].date().isoformat(): r for r in rows}
        assert by_day["2026-01-06"]["total_trades"] == 1
        assert by_day["2026-01-06"]["win_rate"] == 0.0
        last = by_day["2026-01-09"]
        assert (
            last["total_trades"],
            last["winning_trades"],
            last["losing_trades"],
        ) == (4, 2, 1)
        assert last["win_rate"] == pytest.approx(2 / 3)
        assert last["avg_win"] == pytest.approx(175.0)
        assert last["avg_loss"] == pytest.approx(-100.0)
        assert last["profit_factor"] == pytest.approx(3.5)

    def test_too_little_nav(self):
        assert ap.performance_rows(NAV.iloc[:1]) == []


class TestFromDb:
    def test_rows_and_cache(self, db):
        first = ap.account_performance(db, ACCT)
        assert len(first) == 4
        assert ap.account_performance(db, ACCT) is first  # cached
        db.add(
            PnLHistory(
                account_id=ACCT, date=datetime(2026, 1, 12), net_liquidation=1_100_000
            )
        )
        db.commit()
        refreshed = ap.account_performance(db, ACCT)
        assert refreshed is not first
        assert len(refreshed) == 5

    def test_re_imported_nav_invalidates(self, db):
        first = ap.account_performance(db, ACCT)
        row = db.query(PnLHistory).filter_by(date=datetime(2026, 1, 9)).one()
        row.net_liquidation = 1_100_000
        db.commit()
        assert (
            ap.account_performance(db, ACCT)[-1]["daily_return"]
            != first[-1]["daily_return"]
        )

    def test_trades_come_from_the_db(self, db):
        db.add(
            Trade(
                account_id=ACCT,
                exec_id="e1",
                exec_time=datetime(2026, 1, 8, 10),
                symbol="AAA",
                shares=1,
                price=1,
                realized_pnl_base=40.0,
            )
        )
        db.commit()
        rows = ap.account_performance(db, ACCT)
        assert rows[-1]["winning_trades"] == 1

    def test_default_account(self, db):
        assert ap.default_account(db) == ACCT


class TestEndpointAndExport:
    def test_never_empty_when_nav_exists(self, db):
        from dashboard.backend.api.routes import get_performance

        assert db.query(PerformanceMetric).count() == 0
        response = Response()
        out = _run(
            get_performance(
                response=response,
                account_id=None,
                start_date=None,
                end_date=None,
                limit=365,
                ccy=None,
                db=db,
            )
        )
        assert len(out) == 4
        assert out[0].date == datetime(2026, 1, 9)  # newest first
        assert out[0].account_id == ACCT and out[0].id is None
        assert out[0].model_dump(mode="json")["date"] == "2026-01-09"
        assert response.headers["X-Method"].startswith("twr_on_read_from_flex_eod_nav")
        assert response.headers["X-Currency"] == "HKD"

    def test_limit_and_window(self, db):
        from dashboard.backend.api.routes import get_performance

        out = _run(
            get_performance(
                response=Response(),
                account_id=ACCT,
                start_date=datetime(2026, 1, 6),
                end_date=None,
                limit=2,
                ccy=None,
                db=db,
            )
        )
        assert [r.date for r in out] == [datetime(2026, 1, 9), datetime(2026, 1, 8)]

    def test_usd_view_converts_at_daily_rates(self, db):
        from dashboard.backend.api.routes import get_performance

        for day in DAYS:
            db.add(
                FxRate(
                    date=day.to_pydatetime(),
                    from_currency="USD",
                    to_currency="HKD",
                    rate=7.8,
                )
            )
        db.commit()
        out = _run(
            get_performance(
                response=Response(),
                account_id=ACCT,
                start_date=None,
                end_date=None,
                limit=10,
                ccy="USD",
                db=db,
            )
        )
        # constant rate: same returns as HKD
        assert out[-1].daily_return == pytest.approx(0.01)

    def test_empty_db(self, monkeypatch):
        from dashboard.backend.api.routes import get_performance

        engine = create_engine(
            "sqlite:///:memory:",
            poolclass=StaticPool,
            connect_args={"check_same_thread": False},
        )
        Base.metadata.create_all(engine)
        s = sessionmaker(bind=engine)()
        assert (
            _run(
                get_performance(
                    response=Response(),
                    account_id=None,
                    start_date=None,
                    end_date=None,
                    limit=10,
                    ccy=None,
                    db=s,
                )
            )
            == []
        )

    def test_export(self, db):
        from dashboard.backend.export import export_performance_excel

        data = export_performance_excel(ACCT)
        df = pd.read_excel(__import__("io").BytesIO(data))
        assert len(df) == 4
        assert "Sharpe Ratio" in df.columns
