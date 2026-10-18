"""A1: live (TWS) readings kept apart from the end-of-day (Flex) history.

Synthetic accounts and numbers only (the repo is public).
"""
import asyncio
from contextlib import contextmanager
from datetime import datetime, timedelta

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from core.live_snapshots import (
    LIVE_RETENTION_DAYS,
    SOURCE_TWS,
    SOURCE_TWS_LEGACY,
    choose_account_summary,
    latest_live_snapshot,
    move_intraday_rows_to_live,
    record_live_snapshot,
)
from core.models import AccountSnapshot, Base, LiveSnapshot, PnLHistory

pytestmark = pytest.mark.unit

ACCT = "U0000000"


@pytest.fixture
def db_session():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine, autoflush=False)
    session = Session()
    session.Session = Session  # for tests that need a context factory
    yield session
    session.close()
    Base.metadata.drop_all(engine)


def _mixed_history(db):
    """Two Flex EOD days plus intraday TWS rows written by the old code."""
    for day, nav in ((datetime(2026, 1, 8), 1000.0), (datetime(2026, 1, 9), 1010.0)):
        db.add(PnLHistory(account_id=ACCT, date=day, net_liquidation=nav))
        db.add(
            AccountSnapshot(
                account_id=ACCT, timestamp=day, net_liquidation=nav, equity=nav
            )
        )
    db.add(
        PnLHistory(
            account_id=ACCT,
            date=datetime(2026, 1, 9, 14, 30, 5, 123456),
            net_liquidation=1012.0,
            total_cash=50.0,
            realized_pnl=1.0,
            unrealized_pnl=2.0,
            total_pnl=3.0,
        )
    )
    db.add(
        AccountSnapshot(
            account_id=ACCT,
            timestamp=datetime(2026, 1, 9, 15, 0, 0, 1),
            net_liquidation=1011.0,
            total_cash_value=49.0,
            buying_power=4000.0,
        )
    )
    db.commit()


class TestMoveIntradayRows:
    def test_dry_run_counts_without_changing(self, db_session):
        _mixed_history(db_session)
        stats = move_intraday_rows_to_live(db_session, dry_run=True)
        assert stats == {"pnl_history": 1, "account_snapshots": 1}
        assert db_session.query(PnLHistory).count() == 3
        assert db_session.query(LiveSnapshot).count() == 0

    def test_moves_only_intraday_rows_and_keeps_values(self, db_session):
        _mixed_history(db_session)
        move_intraday_rows_to_live(db_session)
        db_session.commit()

        eod_times = [r.date.time() for r in db_session.query(PnLHistory)]
        snap_times = [r.timestamp.time() for r in db_session.query(AccountSnapshot)]
        assert len(eod_times) == 2 and all(t == datetime.min.time() for t in eod_times)
        assert len(snap_times) == 2 and all(
            t == datetime.min.time() for t in snap_times
        )

        live = db_session.query(LiveSnapshot).order_by(LiveSnapshot.timestamp).all()
        assert [r.source for r in live] == [SOURCE_TWS_LEGACY, SOURCE_TWS_LEGACY]
        pnl_row, snap_row = live
        assert (pnl_row.net_liquidation, pnl_row.total_pnl, pnl_row.total_cash) == (
            1012.0,
            3.0,
            50.0,
        )
        assert (
            snap_row.net_liquidation,
            snap_row.total_cash,
            snap_row.buying_power,
        ) == (
            1011.0,
            49.0,
            4000.0,
        )

    def test_second_run_moves_nothing(self, db_session):
        _mixed_history(db_session)
        move_intraday_rows_to_live(db_session)
        db_session.commit()
        assert move_intraday_rows_to_live(db_session) == {
            "pnl_history": 0,
            "account_snapshots": 0,
        }


class TestRecordAndRead:
    def test_prunes_expired_tws_rows_but_keeps_legacy(self, db_session):
        now = datetime(2026, 10, 18, 9, 0)
        expired = now - timedelta(days=LIVE_RETENTION_DAYS + 1)
        recent = now - timedelta(days=2)
        db_session.add_all(
            [
                LiveSnapshot(account_id=ACCT, timestamp=expired, source=SOURCE_TWS),
                LiveSnapshot(account_id=ACCT, timestamp=recent, source=SOURCE_TWS),
                LiveSnapshot(
                    account_id=ACCT,
                    timestamp=now - timedelta(days=400),
                    source=SOURCE_TWS_LEGACY,
                ),
                LiveSnapshot(
                    account_id="U0000001", timestamp=expired, source=SOURCE_TWS
                ),
            ]
        )
        db_session.commit()

        record_live_snapshot(db_session, ACCT, timestamp=now, net_liquidation=1.0)
        db_session.commit()

        mine = db_session.query(LiveSnapshot).filter_by(account_id=ACCT).all()
        assert sorted((r.source, r.timestamp) for r in mine) == sorted(
            [
                (SOURCE_TWS, recent),
                (SOURCE_TWS, now),
                (SOURCE_TWS_LEGACY, now - timedelta(days=400)),
            ]
        )
        # another account's rows are pruned only when that account records
        assert (
            db_session.query(LiveSnapshot).filter_by(account_id="U0000001").count() == 1
        )

    def test_latest_skips_rows_without_the_field(self, db_session):
        t0 = datetime(2026, 10, 18, 9, 0)
        record_live_snapshot(db_session, ACCT, timestamp=t0, net_liquidation=100.0)
        record_live_snapshot(
            db_session, ACCT, timestamp=t0 + timedelta(minutes=1), total_pnl=5.0
        )
        db_session.commit()
        assert latest_live_snapshot(db_session, ACCT).net_liquidation == 100.0
        assert (
            latest_live_snapshot(db_session, ACCT, field="total_pnl").total_pnl == 5.0
        )


class TestChooseAccountSummary:
    eod = AccountSnapshot(
        account_id=ACCT,
        timestamp=datetime(2026, 10, 16),
        net_liquidation=1000.0,
        equity=1000.0,
    )

    def _live(self, ts):
        return LiveSnapshot(account_id=ACCT, timestamp=ts, net_liquidation=1005.0)

    def test_flex_close_when_live_is_same_report_day(self):
        summary = choose_account_summary(
            self.eod, self._live(datetime(2026, 10, 16, 18))
        )
        assert (summary["source"], summary["net_liquidation"]) == ("flex", 1000.0)

    def test_live_once_newer_than_last_close(self):
        summary = choose_account_summary(
            self.eod, self._live(datetime(2026, 10, 17, 14))
        )
        assert (summary["source"], summary["net_liquidation"]) == (
            "tws_provisional",
            1005.0,
        )

    def test_live_only_and_nothing(self):
        assert (
            choose_account_summary(None, self._live(datetime(2026, 1, 1)))["source"]
            == "tws_provisional"
        )
        assert choose_account_summary(self.eod, None)["source"] == "flex"
        assert choose_account_summary(None, None) is None


class _FakeIBKR:
    async def get_account_summary(self, account_id=None):
        return {"AccountId": ACCT, "NetLiquidation": 1234.0, "TotalCashValue": 34.0}

    async def get_pnl(self, account_id=None):
        return {"accountId": ACCT, "totalPnL": 7.0, "netLiquidation": 1234.0}


def test_tws_writers_never_touch_eod_tables(db_session, monkeypatch):
    from dashboard.backend import data_fetcher as module

    @contextmanager
    def _ctx():
        session = db_session.Session()
        try:
            yield session
            session.commit()
        finally:
            session.close()

    monkeypatch.setattr(module, "get_db_context", _ctx)
    fetcher = module.DataFetcher(ibkr_client=_FakeIBKR())

    asyncio.run(fetcher.fetch_and_store_account_snapshot(ACCT))
    asyncio.run(fetcher.fetch_and_store_pnl(ACCT))

    assert db_session.query(PnLHistory).count() == 0
    assert db_session.query(AccountSnapshot).count() == 0
    live = db_session.query(LiveSnapshot).all()
    assert len(live) == 2 and {r.source for r in live} == {SOURCE_TWS}
    assert latest_live_snapshot(db_session, ACCT, field="total_pnl").total_pnl == 7.0


def test_recompute_chains_pnl_onto_previous_close_after_move(db_session):
    """Flex day P&L must chain onto the previous close, not an intraday reading."""
    from core.flex_importer import (
        _recompute_flow_adjusted_pnl,
        recompute_daily_pnl_and_returns,
    )

    db_session.add_all(
        [
            PnLHistory(
                account_id=ACCT, date=datetime(2026, 1, 8), net_liquidation=1000.0
            ),
            PnLHistory(
                account_id=ACCT,
                date=datetime(2026, 1, 8, 15, 0),
                net_liquidation=1005.0,
                total_cash=0.0,
            ),
            PnLHistory(
                account_id=ACCT, date=datetime(2026, 1, 9), net_liquidation=1010.0
            ),
        ]
    )
    db_session.commit()
    # What the old mixed state produced: Jan 9 chained onto the 15:00 reading
    _recompute_flow_adjusted_pnl(
        db_session, ACCT, [datetime(2026, 1, 8), datetime(2026, 1, 9)]
    )
    jan9 = db_session.query(PnLHistory).filter_by(date=datetime(2026, 1, 9)).one()
    assert jan9.total_pnl == pytest.approx(5.0)

    move_intraday_rows_to_live(db_session)
    recompute_daily_pnl_and_returns(db_session, ACCT)
    db_session.commit()

    assert jan9.total_pnl == pytest.approx(10.0)
    assert jan9.daily_return == pytest.approx(0.01)
