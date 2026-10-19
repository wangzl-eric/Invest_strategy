"""A6 provenance and honest timestamps.

Synthetic accounts and values only (the repo is public). Routes are called directly
(the repo's TestClient is incompatible with the installed httpx).
"""
import asyncio
from datetime import date, datetime, timezone

import pytest
from fastapi import Response
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from core.models import Base, PnLHistory, Position
from core.positions import flex_snapshot, new_tws_snapshot
from core.provenance import (
    eod_provenance,
    et_instant,
    for_source,
    hkt_display,
    live_provenance,
    report_date,
    utc_instant,
    utc_to_et_naive,
)

pytestmark = pytest.mark.unit

ACCT = "U0000000"


class TestTimeFormats:
    def test_utc_instant_marks_naive_values_as_utc(self):
        assert utc_instant(datetime(2026, 10, 19, 1, 30)) == "2026-10-19T01:30:00Z"
        aware = datetime(2026, 10, 19, 9, 30, tzinfo=timezone.utc)
        assert utc_instant(aware) == "2026-10-19T09:30:00Z"
        assert utc_instant(None) is None

    def test_et_instant_carries_the_dst_aware_offset(self):
        assert et_instant(datetime(2026, 1, 9, 10, 0)) == "2026-01-09T10:00:00-05:00"
        assert et_instant(datetime(2026, 7, 9, 10, 0)) == "2026-07-09T10:00:00-04:00"

    def test_utc_to_et_naive_for_tws_trade_times(self):
        aware = datetime(2026, 7, 9, 14, 0, tzinfo=timezone.utc)
        assert utc_to_et_naive(aware) == datetime(2026, 7, 9, 10, 0)
        assert utc_to_et_naive(datetime(2026, 1, 9, 15, 0)) == datetime(
            2026, 1, 9, 10, 0
        )

    def test_report_date_and_hkt_display(self):
        assert report_date(datetime(2026, 10, 16)) == "2026-10-16"
        assert report_date(date(2026, 10, 16)) == "2026-10-16"
        assert hkt_display(datetime(2026, 10, 19, 1, 30)) == "2026-10-19 09:30 HKT"


class TestProvenance:
    def test_eod_label_and_headers(self):
        p = eod_provenance(datetime(2026, 10, 16), "flex", "HKD", "flex_eod_nav")
        assert (p.as_of, p.as_of_kind, p.label) == (
            "2026-10-16",
            "report_date",
            "2026-10-16 close (Flex)",
        )
        assert p.headers() == {
            "X-Data-As-Of": "2026-10-16",
            "X-Data-As-Of-Kind": "report_date",
            "X-Data-Source": "flex",
            "X-Currency": "HKD",
            "X-Method": "flex_eod_nav",
            "X-Data-Label": "2026-10-16 close (Flex)",
        }

    def test_live_label_in_hkt(self):
        p = live_provenance(datetime(2026, 10, 19, 1, 30), "USD", "tws_account_values")
        assert (p.as_of, p.source, p.label) == (
            "2026-10-19T01:30:00Z",
            "tws_provisional",
            "2026-10-19 09:30 HKT (TWS, provisional)",
        )

    def test_for_source_dispatch_and_missing_data(self):
        assert (
            for_source("tws_provisional", datetime(2026, 10, 19), None, "m").as_of_kind
            == "instant"
        )
        assert for_source("flex", None, None, "m").label == "no data"


class TestSerializers:
    def test_account_summary_stamp_depends_on_source(self):
        from dashboard.backend.api.schemas import AccountSummaryResponse

        flex = AccountSummaryResponse(
            account_id=ACCT, timestamp=datetime(2026, 10, 16), source="flex"
        )
        live = AccountSummaryResponse(
            account_id=ACCT,
            timestamp=datetime(2026, 10, 19, 1, 30),
            source="tws_provisional",
        )
        assert flex.model_dump(mode="json")["timestamp"] == "2026-10-16"
        assert live.model_dump(mode="json")["timestamp"] == "2026-10-19T01:30:00Z"

    def test_trade_time_has_et_offset(self):
        from dashboard.backend.api.schemas import TradeResponse

        t = TradeResponse(
            id=1,
            account_id=ACCT,
            exec_id="e1",
            exec_time=datetime(2026, 1, 9, 10, 0),
            symbol="SPY",
            side="BUY",
            shares=1,
            price=1,
        )
        assert t.model_dump(mode="json")["exec_time"] == "2026-01-09T10:00:00-05:00"


@pytest.fixture
def db():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    s = sessionmaker(bind=engine, autoflush=False)()
    yield s
    s.close()


def test_positions_route_sends_provenance_headers(db):
    from dashboard.backend.api.routes import get_positions

    snap = flex_snapshot(db, ACCT, date(2026, 10, 16))
    db.add(
        Position(
            account_id=ACCT,
            timestamp=snap.taken_at,
            snapshot_id=snap.snapshot_id,
            symbol="SPY",
            sec_type="STK",
            currency="HKD",
            quantity=1,
            market_price=10.0,
            market_value=10.0,
        )
    )
    db.commit()
    response = Response()
    rows = asyncio.run(
        get_positions(response=response, account_id=None, as_of=None, ccy=None, db=db)
    )
    assert response.headers["X-Data-Label"] == "2026-10-16 close (Flex)"
    assert response.headers["X-Data-Source"] == "flex"
    assert response.headers["X-Currency"] == "HKD"
    assert rows[0].model_dump(mode="json")["timestamp"] == "2026-10-16"

    # A live batch on a later day takes over, labelled provisional in HKT
    live = new_tws_snapshot(db, ACCT, taken_at=datetime(2026, 10, 19, 1, 30))
    db.add(
        Position(
            account_id=ACCT,
            timestamp=live.taken_at,
            snapshot_id=live.snapshot_id,
            symbol="SPY",
            currency="HKD",
            quantity=2,
            market_price=10.0,
        )
    )
    db.commit()
    response = Response()
    rows = asyncio.run(
        get_positions(response=response, account_id=None, as_of=None, ccy=None, db=db)
    )
    assert response.headers["X-Data-Label"] == "2026-10-19 09:30 HKT (TWS, provisional)"
    assert rows[0].model_dump(mode="json")["timestamp"] == "2026-10-19T01:30:00Z"


def test_pnl_route_reports_latest_report_date(db):
    from dashboard.backend.api.routes import get_pnl

    for day in (15, 16):
        db.add(
            PnLHistory(
                account_id=ACCT, date=datetime(2026, 10, day), net_liquidation=1.0
            )
        )
    db.commit()
    response = Response()
    rows = asyncio.run(
        get_pnl(
            response=response,
            account_id=None,
            start_date=None,
            end_date=None,
            limit=10,
            ccy=None,
            db=db,
        )
    )
    assert response.headers["X-Data-As-Of"] == "2026-10-16"
    assert response.headers["X-Method"] == "flex_eod_nav"
    assert {r.model_dump(mode="json")["date"] for r in rows} == {
        "2026-10-15",
        "2026-10-16",
    }
