"""A5 position snapshots: batches instead of "latest row per symbol".

Synthetic accounts, symbols and quantities only (the repo is public).
"""
import asyncio
from contextlib import contextmanager
from datetime import date, datetime, timedelta

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from core.models import Base, Position, PositionSnapshot
from core.positions import (
    assign_legacy_snapshots,
    flex_snapshot,
    latest_positions,
    new_tws_snapshot,
)

pytestmark = pytest.mark.unit

ACCT = "U0000000"


@pytest.fixture
def db():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine, autoflush=False)
    s = Session()
    s.Session = Session
    yield s
    s.close()


def _flex_day(db, day, holdings):
    snap = flex_snapshot(db, ACCT, day)
    for symbol, qty in holdings.items():
        db.add(
            Position(
                account_id=ACCT,
                timestamp=snap.taken_at,
                snapshot_id=snap.snapshot_id,
                symbol=symbol,
                quantity=qty,
            )
        )
    db.commit()


def _tws_fetch(db, when, holdings):
    snap = new_tws_snapshot(db, ACCT, taken_at=when)
    for symbol, qty in holdings.items():
        db.add(
            Position(
                account_id=ACCT,
                timestamp=when,
                snapshot_id=snap.snapshot_id,
                symbol=symbol,
                quantity=qty,
            )
        )
    db.commit()


def _symbols(rows):
    return sorted(r.symbol for r in rows)


def test_closed_position_disappears_in_the_next_batch(db):
    _flex_day(db, date(2026, 1, 8), {"SPY": 10, "TLT": 5})
    _flex_day(db, date(2026, 1, 9), {"SPY": 10})  # TLT sold
    snap, label, rows = latest_positions(db, ACCT)
    assert (label, snap.taken_at.date(), _symbols(rows)) == (
        "flex",
        date(2026, 1, 9),
        ["SPY"],
    )


def test_empty_flex_batch_means_no_holdings(db):
    _flex_day(db, date(2026, 1, 8), {"SPY": 10})
    _flex_day(db, date(2026, 1, 9), {})
    assert latest_positions(db, ACCT)[2] == []


def test_live_batch_shown_only_after_the_last_statement_day(db):
    _flex_day(db, date(2026, 1, 9), {"SPY": 10})
    _tws_fetch(db, datetime(2026, 1, 9, 20, 0), {"SPY": 12})
    assert latest_positions(db, ACCT)[1] == "flex"  # same report day: Flex wins
    _tws_fetch(db, datetime(2026, 1, 12, 15, 0), {"SPY": 12, "IEF": 3})
    _, label, rows = latest_positions(db, ACCT)
    assert (label, _symbols(rows)) == ("tws_provisional", ["IEF", "SPY"])


def test_as_of_returns_the_statement_on_or_before_the_date(db):
    _flex_day(db, date(2026, 1, 8), {"SPY": 10, "TLT": 5})
    _flex_day(db, date(2026, 1, 12), {"SPY": 10})
    _tws_fetch(db, datetime(2026, 1, 13, 15, 0), {"QQQ": 1})
    snap, label, rows = latest_positions(db, ACCT, as_of=date(2026, 1, 10))
    assert (label, snap.taken_at.date(), _symbols(rows)) == (
        "flex",
        date(2026, 1, 8),
        ["SPY", "TLT"],
    )
    assert latest_positions(db, ACCT, as_of=date(2025, 12, 1)) == (None, None, [])


def test_expired_tws_batches_are_pruned_with_their_rows(db):
    now = datetime(2026, 10, 18, 9, 0)
    _tws_fetch(db, now - timedelta(days=40), {"SPY": 1})
    _flex_day(db, date(2026, 1, 9), {"TLT": 5})
    _tws_fetch(db, now, {"SPY": 2})
    sources = sorted(s.source for s in db.query(PositionSnapshot))
    assert sources == ["flex", "tws"]
    assert db.query(Position).count() == 2


def test_legacy_rows_grouped_by_report_date_and_fetch(db):
    t0 = datetime(2026, 1, 5, 14, 30, 0)
    rows = [
        (datetime(2026, 1, 2), "SPY"),  # Flex, midnight
        (datetime(2026, 1, 2), "TLT"),
        (t0, "SPY"),  # fetch 1: rows microseconds apart
        (t0 + timedelta(microseconds=900), "TLT"),
        (t0 + timedelta(minutes=15), "SPY"),  # fetch 2
    ]
    for ts, sym in rows:
        db.add(Position(account_id=ACCT, timestamp=ts, symbol=sym, quantity=1))
    db.commit()

    assert assign_legacy_snapshots(db, dry_run=True) == {
        "flex_batches": 1,
        "flex_rows": 2,
        "tws_legacy_batches": 2,
        "tws_legacy_rows": 3,
    }
    assign_legacy_snapshots(db)
    db.commit()
    assert db.query(Position).filter(Position.snapshot_id.is_(None)).count() == 0
    assert sorted(s.source for s in db.query(PositionSnapshot)) == [
        "flex",
        "tws_legacy",
        "tws_legacy",
    ]
    assert assign_legacy_snapshots(db)["flex_rows"] == 0  # idempotent
    # Legacy live batches are never shown as current holdings
    assert latest_positions(db, ACCT)[1] == "flex"


def test_flex_import_records_an_empty_batch_for_an_empty_section(db, monkeypatch):
    from core import flex_importer
    from core.flex_query_client import FlexQueryClient

    @contextmanager
    def _ctx():
        s = db.Session()
        try:
            yield s
            s.commit()
        finally:
            s.close()

    monkeypatch.setattr("core.flex_importer.get_db_context", _ctx)
    monkeypatch.setattr("core.db_utils.get_db_context", _ctx)
    _flex_day(db, date(2026, 1, 8), {"SPY": 10})
    xml = f"""<FlexQueryResponse queryName="Synthetic" type="AF"><FlexStatements count="1">
<FlexStatement accountId="{ACCT}" fromDate="20260109" toDate="20260109" period="Custom" whenGenerated="20260110;080000">
<OpenPositions />
</FlexStatement></FlexStatements></FlexQueryResponse>"""
    result = FlexQueryClient(token="").parse_statement(xml)
    assert result.has_positions_section and result.positions == []
    flex_importer.import_flex_query_result(result)
    snap, _, rows = latest_positions(db, ACCT)
    assert (snap.taken_at.date(), rows) == (date(2026, 1, 9), [])


def test_empty_tws_fetch_records_no_batch(db, monkeypatch):
    from dashboard.backend import data_fetcher as module

    class _EmptyIBKR:
        async def get_positions(self, account_id=None):
            return []

    @contextmanager
    def _ctx():
        s = db.Session()
        try:
            yield s
            s.commit()
        finally:
            s.close()

    monkeypatch.setattr(module, "get_db_context", _ctx)
    _flex_day(db, date(2026, 1, 9), {"SPY": 10})
    asyncio.run(
        module.DataFetcher(ibkr_client=_EmptyIBKR()).fetch_and_store_positions(ACCT)
    )
    assert db.query(PositionSnapshot).count() == 1
    assert _symbols(latest_positions(db, ACCT)[2]) == ["SPY"]
