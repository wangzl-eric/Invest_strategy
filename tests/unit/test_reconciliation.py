"""A7 reconciliation checks after each Flex import.

All XML here is synthetic: a fake account (U0000000) and invented numbers.
Never paste a real statement into this file (the repo is public).
"""
import asyncio
from contextlib import contextmanager
from datetime import datetime

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import core.reconciliation as recon
from core.flex_importer import import_flex_query_result, reconcile_import
from core.flex_query_client import FlexQueryClient
from core.models import (
    Base,
    CashTransaction,
    PnLHistory,
    Position,
    ReconciliationResult,
    Trade,
)
from core.positions import new_tws_snapshot

pytestmark = pytest.mark.unit

ACCT = "U0000000"

# Base HKD. NAV closes: Wed 7 Jan 990,000 (prior day, = startingValue);
# Thu 8 1,000,000; Fri 9 1,010,000; Mon 12 1,100,000; Tue 13 1,050,000.
# Flows: +100,000 HKD on Mon 12; -5,000 USD x 7.8 = -39,000 HKD on Sat 10.
# ΔNAV − flows = (1,050,000 − 990,000) − 61,000 = −1,000, and the Flex roll-forward
# explains it: mtm −1,500 + dividends 780 − WHT 234 + interest 11.7
# − commissions 39 − FX translation 18.7 = −1,000.
CHANGE_IN_NAV = (
    f'<ChangeInNAV accountId="{ACCT}" acctAlias="" model="" currency="HKD" '
    'fromDate="20260108" toDate="20260113" startingValue="990000" mtm="-1500" '
    'realized="0" changeInUnrealized="0" depositsWithdrawals="61000" '
    'internalCashTransfers="0" assetTransfers="0" dividends="780" '
    'withholdingTax="-234" changeInDividendAccruals="0" interest="11.7" '
    'commissions="-39" otherFees="0" fxTranslation="-18.7" other="0" '
    'endingValue="1050000" twr="-0.1" />'
)


def statement(change_in_nav: str = CHANGE_IN_NAV, extra_trades: str = "") -> str:
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<FlexQueryResponse queryName="Synthetic" type="AF">
<FlexStatements count="1">
<FlexStatement accountId="{ACCT}" fromDate="20260108" toDate="20260113" period="Custom" whenGenerated="20260114;083000">
{change_in_nav}
<EquitySummaryInBase>
<EquitySummaryByReportDateInBase accountId="{ACCT}" currency="HKD" reportDate="20260108" cash="200000" total="1000000" totalLong="1000000" totalShort="0" />
<EquitySummaryByReportDateInBase accountId="{ACCT}" currency="HKD" reportDate="20260109" cash="210000" total="1010000" totalLong="1010000" totalShort="0" />
<EquitySummaryByReportDateInBase accountId="{ACCT}" currency="HKD" reportDate="20260112" cash="271000" total="1100000" totalLong="1100000" totalShort="0" />
<EquitySummaryByReportDateInBase accountId="{ACCT}" currency="HKD" reportDate="20260113" cash="271000" total="1050000" totalLong="1050000" totalShort="0" />
</EquitySummaryInBase>
<CashTransactions>
<CashTransaction accountId="{ACCT}" currency="USD" fxRateToBase="7.8" symbol="BBB" conid="1002" description="BBB CASH DIVIDEND" dateTime="20260109;202000" reportDate="20260109" amount="100" type="Dividends" transactionID="9001" levelOfDetail="DETAIL" />
<CashTransaction accountId="{ACCT}" currency="HKD" fxRateToBase="1" description="CASH RECEIPTS" dateTime="20260112" reportDate="20260112" amount="100000" type="Deposits/Withdrawals" transactionID="9004" levelOfDetail="DETAIL" />
<CashTransaction accountId="{ACCT}" currency="USD" fxRateToBase="7.8" description="DISBURSEMENT" dateTime="20260110" reportDate="20260110" amount="-5000" type="Deposits/Withdrawals" transactionID="9005" levelOfDetail="DETAIL" />
</CashTransactions>
<Trades>
<Trade accountId="{ACCT}" currency="USD" fxRateToBase="7.8" assetCategory="STK" symbol="AAA" conid="1001" tradeID="5001" ibExecID="0000e0d5.0001.01.01" dateTime="20260109;101530" tradeDate="20260109" quantity="50" tradePrice="11" proceeds="-550" ibCommission="-5" levelOfDetail="EXECUTION" multiplier="1" />
<Trade accountId="{ACCT}" currency="USD" fxRateToBase="7.8" assetCategory="STK" symbol="BBB" conid="1002" tradeID="5002" ibExecID="0000e0d5.0002.01.01" dateTime="20260113;143000" tradeDate="20260113" quantity="-10" tradePrice="18" proceeds="180" ibCommission="-1" levelOfDetail="EXECUTION" multiplier="1" />
{extra_trades}
</Trades>
<OpenPositions>
<OpenPosition accountId="{ACCT}" currency="USD" fxRateToBase="7.8" assetCategory="STK" symbol="AAA" conid="1001" reportDate="20260113" position="150" markPrice="12" positionValue="1800" levelOfDetail="SUMMARY" />
<OpenPosition accountId="{ACCT}" currency="USD" fxRateToBase="7.8" assetCategory="STK" symbol="BBB" conid="1002" reportDate="20260113" position="40" markPrice="18" positionValue="720" levelOfDetail="SUMMARY" />
</OpenPositions>
</FlexStatement>
</FlexStatements>
</FlexQueryResponse>
"""


def _parse(xml: str):
    return FlexQueryClient(token="").parse_statement(xml)


@pytest.fixture
def db(monkeypatch):
    """In-memory DB wired into the importers' get_db_context."""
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
        except Exception:
            s.rollback()
            raise
        finally:
            s.close()

    monkeypatch.setattr("core.flex_importer.get_db_context", _ctx)
    monkeypatch.setattr("core.db_utils.get_db_context", _ctx)
    session = Session()
    yield session
    session.close()
    Base.metadata.drop_all(engine)


def _import(db, xml: str = None):
    result = _parse(xml or statement())
    stats = import_flex_query_result(result)
    db.expire_all()
    return result, stats


def _checks(db, run_id):
    rows = db.query(ReconciliationResult).filter_by(run_id=run_id).all()
    return {r.check_name: r for r in rows}


def _tws_batch(db, taken_at_utc, holdings):
    snap = new_tws_snapshot(db, ACCT, taken_at=taken_at_utc)
    for symbol, conid, qty in holdings:
        db.add(
            Position(
                account_id=ACCT,
                timestamp=taken_at_utc,
                snapshot_id=snap.snapshot_id,
                symbol=symbol,
                conid=conid,
                quantity=qty,
            )
        )
    db.commit()


class TestParseChangeInNav:
    def test_components_and_groups(self):
        change = _parse(statement()).change_in_nav[0]
        assert change.account_id == ACCT
        assert change.starting_value == 990_000
        assert change.ending_value == 1_050_000
        assert change.from_date == datetime(2026, 1, 8)
        assert change.twr == -0.1
        assert "startingValue" not in change.components
        parts = recon.split_change_in_nav(change)
        assert parts["flows"] == pytest.approx(61_000)
        assert parts["mtm"] == pytest.approx(-1_500)
        assert parts["income"] == pytest.approx(557.7)
        assert parts["fees"] == pytest.approx(-39)
        assert parts["other"] == pytest.approx(-18.7)
        assert parts["pnl"] == pytest.approx(-1_000)
        assert parts["residual"] == pytest.approx(0, abs=1e-9)

    def test_mtm_wins_over_realized_plus_unrealized(self):
        xml = statement(
            CHANGE_IN_NAV.replace(' realized="0"', ' realized="-900"').replace(
                'changeInUnrealized="0"', 'changeInUnrealized="-600"'
            )
        )
        parts = recon.split_change_in_nav(_parse(xml).change_in_nav[0])
        assert parts["mtm"] == pytest.approx(-1_500)
        assert parts["residual"] == pytest.approx(0, abs=1e-9)

    def test_realized_plus_unrealized_when_no_mtm(self):
        xml = statement(
            CHANGE_IN_NAV.replace('mtm="-1500"', 'mtm="0"')
            .replace(' realized="0"', ' realized="-900"')
            .replace('changeInUnrealized="0"', 'changeInUnrealized="-600"')
        )
        parts = recon.split_change_in_nav(_parse(xml).change_in_nav[0])
        assert parts["mtm"] == pytest.approx(-1_500)

    def test_statement_without_section(self):
        assert _parse(statement(change_in_nav="")).change_in_nav == []


class TestRunAfterImport:
    def test_clean_import_reconciles(self, db):
        _, stats = _import(db)
        rec = stats["reconciliation"]
        assert rec["status"] == "ok"
        assert rec["checks"] == {
            "nav_identity": "ok",
            "flows": "ok",
            "trade_count": "ok",
            "positions_overlap": "skipped",  # no TWS batch that day
        }
        checks = _checks(db, rec["run_id"])
        nav = checks["nav_identity"]
        assert nav.expected == pytest.approx(-1_000)
        assert nav.actual == pytest.approx(-1_000)
        assert nav.currency == "HKD"
        assert nav.period_end == datetime(2026, 1, 13)
        assert "flex startingValue" in nav.details_json
        assert checks["flows"].actual == pytest.approx(61_000)
        assert checks["trade_count"].expected == 2

    def test_fetch_all_reports_path_reconciles(self, db):
        # POST /flex-query/fetch-all-reports imports through core.db_utils
        from core.db_utils import import_all_flex_data

        _tws_batch(
            db,
            datetime(2026, 1, 13, 20, 30),
            [("AAA", "1001", 150), ("BBB", "1002", 40)],
        )
        stats = import_all_flex_data(_parse(statement()))
        assert stats["reconciliation"]["status"] == "ok"
        assert stats["reconciliation"]["checks"]["positions_overlap"] == "ok"

    def test_each_import_is_a_new_run(self, db):
        _, first = _import(db)
        _, second = _import(db)
        assert first["reconciliation"]["run_id"] != second["reconciliation"]["run_id"]
        runs = recon.latest_runs(db, ACCT)
        assert [r["run_id"] for r in runs] == [
            second["reconciliation"]["run_id"],
            first["reconciliation"]["run_id"],
        ]
        assert runs[0]["status"] == "ok"
        assert len(runs[0]["checks"]) == 4

    def test_missing_section_skips_money_checks(self, db):
        _, stats = _import(db, statement(change_in_nav=""))
        checks = stats["reconciliation"]["checks"]
        assert checks["nav_identity"] == "skipped"
        assert checks["flows"] == "skipped"
        assert checks["trade_count"] == "ok"

    def test_reconcile_import_never_raises(self, db, monkeypatch):
        def boom(*_):
            raise RuntimeError("db down")

        monkeypatch.setattr(recon, "run_reconciliation", boom)
        assert reconcile_import(_parse(statement())) is None

    def test_failing_check_is_stored_as_break(self, db, monkeypatch):
        def boom(*_):
            raise ValueError("bad data")

        monkeypatch.setattr(
            recon, "CHECKS", (recon.check_nav_identity, boom), raising=True
        )
        result, _ = _import(db)
        out = recon.run_reconciliation(db, result)
        assert out["status"] == "break"
        assert out["checks"]["boom"] == "break"


class TestNavIdentity:
    def test_missing_flow_breaks_both_money_checks(self, db):
        result, _ = _import(db)
        db.query(CashTransaction).filter_by(transaction_id="9004").delete()
        db.commit()
        out = recon.run_reconciliation(db, result)
        assert out["checks"]["nav_identity"] == "break"
        assert out["checks"]["flows"] == "break"
        nav = _checks(db, out["run_id"])["nav_identity"]
        # the 100,000 deposit is now counted as performance
        assert nav.difference == pytest.approx(100_000)

    def test_starts_from_db_close_before_the_period(self, db):
        db.add(
            PnLHistory(
                account_id=ACCT, date=datetime(2026, 1, 7), net_liquidation=985_000
            )
        )
        db.commit()
        result, stats = _import(db)
        nav = _checks(db, stats["reconciliation"]["run_id"])["nav_identity"]
        assert "db 2026-01-07" in nav.details_json
        # DB's prior close is 5,000 below IBKR's startingValue
        assert nav.status == "break"
        assert nav.difference == pytest.approx(5_000)

    def test_old_db_close_is_not_used_as_start(self, db):
        db.add(
            PnLHistory(account_id=ACCT, date=datetime(2025, 12, 1), net_liquidation=1.0)
        )
        db.commit()
        _, stats = _import(db)
        assert stats["reconciliation"]["checks"]["nav_identity"] == "ok"

    def test_missing_closing_nav_breaks(self, db):
        result, _ = _import(db)
        db.query(PnLHistory).filter_by(date=datetime(2026, 1, 13)).delete()
        db.commit()
        out = recon.run_reconciliation(db, result)
        assert out["checks"]["nav_identity"] == "break"

    def test_unbalanced_roll_forward_breaks(self, db):
        xml = statement(
            CHANGE_IN_NAV.replace('commissions="-39"', 'commissions="-1039"')
        )
        _, stats = _import(db, xml)
        nav = _checks(db, stats["reconciliation"]["run_id"])["nav_identity"]
        assert nav.status == "break"
        assert "does not add up" in nav.message

    def test_tolerance_scales_with_nav(self):
        assert recon.money_tolerance(0) == recon.ABS_TOLERANCE
        assert recon.money_tolerance(1_000_000) == pytest.approx(10.0)


class TestTradeCount:
    def test_trade_missing_from_db_breaks(self, db):
        result, _ = _import(db)
        db.query(Trade).filter_by(exec_id="0000e0d5.0002.01.01").delete()
        db.commit()
        out = recon.run_reconciliation(db, result)
        assert out["checks"]["trade_count"] == "break"
        row = _checks(db, out["run_id"])["trade_count"]
        assert "0000e0d5.0002.01.01" in row.details_json

    def test_extra_db_trade_in_period_warns(self, db):
        result, _ = _import(db)
        db.add(
            Trade(
                account_id=ACCT,
                exec_id="tws-only-1",
                exec_time=datetime(2026, 1, 12, 10, 0),
                symbol="CCC",
                shares=1,
                price=1,
            )
        )
        db.commit()
        out = recon.run_reconciliation(db, result)
        assert out["checks"]["trade_count"] == "warn"


class TestPositionsOverlap:
    # 2026-01-13 20:30 UTC = 15:30 ET on the statement's closing day
    TWS_AT = datetime(2026, 1, 13, 20, 30)

    def test_matching_tws_batch(self, db):
        _tws_batch(db, self.TWS_AT, [("AAA", "1001", 150), ("BBB", "1002", 40)])
        _, stats = _import(db)
        assert stats["reconciliation"]["checks"]["positions_overlap"] == "ok"
        # Regression: a same-day TWS row used to keep the Flex row out of its batch
        flex_rows = db.query(Position).filter_by(snapshot_id="flex:U0000000:20260113")
        assert flex_rows.count() == 2

    def test_evening_utc_batch_counts_for_the_et_day(self, db):
        # 2026-01-14 03:00 UTC = 22:00 ET on the 13th
        _tws_batch(
            db, datetime(2026, 1, 14, 3, 0), [("AAA", "1001", 150), ("BBB", "1002", 40)]
        )
        _, stats = _import(db)
        assert stats["reconciliation"]["checks"]["positions_overlap"] == "ok"

    def test_unexplained_difference_breaks(self, db):
        _tws_batch(db, self.TWS_AT, [("AAA", "1001", 140), ("BBB", "1002", 40)])
        _, stats = _import(db)
        row = _checks(db, stats["reconciliation"]["run_id"])["positions_overlap"]
        assert row.status == "break"
        assert "AAA" in row.message

    def test_difference_from_a_later_trade_warns(self, db):
        # TWS saw 50 BBB at 13:00 ET; the 14:30 ET sale of 10 explains Flex's 40
        _tws_batch(
            db,
            datetime(2026, 1, 13, 18, 0),
            [("AAA", "1001", 150), ("BBB", "1002", 50)],
        )
        _, stats = _import(db)
        assert stats["reconciliation"]["checks"]["positions_overlap"] == "warn"

    def test_rows_without_conid_match_by_symbol(self, db):
        _tws_batch(db, self.TWS_AT, [("AAA", None, 150), ("BBB", None, 40)])
        _, stats = _import(db)
        assert stats["reconciliation"]["checks"]["positions_overlap"] == "ok"

    def test_missing_position_in_tws_breaks(self, db):
        _tws_batch(db, self.TWS_AT, [("AAA", "1001", 150)])
        _, stats = _import(db)
        assert stats["reconciliation"]["checks"]["positions_overlap"] == "break"


def test_overall_status_is_the_worst():
    assert recon.overall_status(["ok", "skipped", "warn"]) == "warn"
    assert recon.overall_status(["ok", "break", "warn"]) == "break"
    assert recon.overall_status([]) == "skipped"


def _run(coro):
    # A private loop: asyncio.run() would unset the global loop other tests use
    loop = asyncio.new_event_loop()
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


class TestDataHealthApiAndPanel:
    def test_endpoint_serialises_latest_run(self, db):
        from dashboard.backend.api.data_health_routes import get_reconciliation

        _, stats = _import(db)
        out = _run(
            get_reconciliation(account_id=ACCT, limit=5, current_user=None, db=db)
        )
        latest = out["latest"]
        assert latest["run_id"] == stats["reconciliation"]["run_id"]
        assert latest["period_start"] == "2026-01-08"
        assert latest["period_end"] == "2026-01-13"
        assert latest["created_at"].endswith("Z")
        assert latest["checks"][0]["period_end"] == "2026-01-13"
        assert len(out["runs"]) == 1

    def test_endpoint_empty(self, db):
        from dashboard.backend.api.data_health_routes import get_reconciliation

        out = _run(
            get_reconciliation(account_id=None, limit=5, current_user=None, db=db)
        )
        assert out == {"latest": None, "runs": []}

    def test_panel_renders_breaks(self):
        from dashboard.frontend.components.data_health import build_data_health_layout

        run = {
            "run_id": "r1",
            "account_id": ACCT,
            "status": "break",
            "created_at": "2026-01-14T01:00:00Z",
            "period_start": "2026-01-08",
            "period_end": "2026-01-13",
            "checks": [
                {
                    "check_name": "nav_identity",
                    "status": "break",
                    "message": "differs",
                    "expected": -1000.0,
                    "actual": 99000.0,
                    "difference": 100000.0,
                    "currency": "HKD",
                },
                {"check_name": "trade_count", "status": "ok", "expected": 2.0},
            ],
        }
        text = str(build_data_health_layout({"latest": run, "runs": [run]}))
        assert "BREAK" in text
        assert "HK$ 100,000.00" in text
        assert "No reconciliation runs" in str(build_data_health_layout({}))
