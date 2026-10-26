"""Flex activity-statement sections: parse + idempotent DB import.

Covers EquitySummaryByReportDateInBase (daily NAV), CashTransaction and
MTMPerformanceSummaryInBase, plus the Trade/OpenPosition paths they share an
importer with. All XML here is synthetic: a fake account, invented numbers.
Never paste a real statement into this file (the repo is public).
"""
from contextlib import contextmanager
from datetime import datetime

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from core.flex_parser import FlexParser
from core.flex_query_client import FlexQueryClient
from core.models import (
    AccountSnapshot,
    Base,
    CashTransaction,
    FxRate,
    MTMPerformanceSummary,
    PnLHistory,
    Position,
    Trade,
)

pytestmark = pytest.mark.unit

ACCT = "U0000000"

# Base currency HKD. NAV days Thu 8, Fri 9, Mon 12, Tue 13 Jan 2026.
# Flows: +100,000 HKD deposit on Mon 12; -5,000 USD withdrawal (fx 7.8 →
# -39,000 HKD) reported Sat 10, i.e. between two NAV days.
# Expected flow-adjusted daily P&L (HKD):
#   Thu: first row → 0
#   Fri: 1,010,000 - 1,000,000                       = 10,000
#   Mon: 1,100,000 - 1,010,000 - (100,000 - 39,000)  = 29,000
#   Tue: 1,050,000 - 1,100,000                       = -50,000
STATEMENT_XML = f"""<?xml version="1.0" encoding="UTF-8"?>
<FlexQueryResponse queryName="Synthetic" type="AF">
<FlexStatements count="1">
<FlexStatement accountId="{ACCT}" fromDate="20260108" toDate="20260113" period="Custom" whenGenerated="20260114;083000">
<EquitySummaryInBase>
<EquitySummaryByReportDateInBase accountId="{ACCT}" currency="HKD" reportDate="20260109" cash="210000" stock="800000" options="0" funds="0" dividendAccruals="0" interestAccruals="0" total="1010000" totalLong="1010000" totalShort="0" />
<EquitySummaryByReportDateInBase accountId="{ACCT}" currency="HKD" reportDate="20260108" cash="200000" stock="800000" options="0" funds="0" dividendAccruals="0" interestAccruals="0" total="1000000" totalLong="1000000" totalShort="0" />
<EquitySummaryByReportDateInBase accountId="{ACCT}" currency="HKD" reportDate="20260112" cash="271000" stock="829000" options="0" funds="0" dividendAccruals="0" interestAccruals="0" total="1100000" totalLong="1100000" totalShort="0" />
<EquitySummaryByReportDateInBase accountId="{ACCT}" currency="HKD" reportDate="20260113" cash="271000" stock="779000" options="0" funds="0" dividendAccruals="0" interestAccruals="0" total="1050000" totalLong="1060000" totalShort="10000" />
</EquitySummaryInBase>
<MTMPerformanceSummaryInBase>
<MTMPerformanceSummaryUnderlying accountId="{ACCT}" assetCategory="STK" symbol="AAA" description="AAA CORP" conid="1001" reportDate="" prevCloseQuantity="100" prevClosePrice="10" closeQuantity="150" closePrice="12" transactionMtm="300" priorOpenMtm="200" commissions="-5" other="0" total="495" totalWithAccruals="495" />
<MTMPerformanceSummaryUnderlying accountId="{ACCT}" assetCategory="STK" symbol="BBB" description="BBB INC" conid="1002" reportDate="" prevCloseQuantity="50" prevClosePrice="20" closeQuantity="50" closePrice="18" transactionMtm="0" priorOpenMtm="-100" commissions="0" other="780" total="680" totalWithAccruals="680" />
<MTMPerformanceSummaryUnderlying accountId="{ACCT}" assetCategory="" symbol="" description="P/L on FX Translation" conid="" reportDate="" transactionMtm="0" priorOpenMtm="0" commissions="0" other="-15" total="-15" totalWithAccruals="-15" />
<MTMPerformanceSummaryUnderlying accountId="{ACCT}" assetCategory="" symbol="" description="Broker Interest" conid="" reportDate="" transactionMtm="0" priorOpenMtm="0" commissions="0" other="12" total="12" totalWithAccruals="12" />
<MTMPerformanceSummaryUnderlying accountId="{ACCT}" assetCategory="" symbol="" description="Total P/L" conid="" reportDate="" transactionMtm="300" priorOpenMtm="100" commissions="-5" other="777" total="1172" totalWithAccruals="1172" />
</MTMPerformanceSummaryInBase>
<CashTransactions>
<CashTransaction accountId="{ACCT}" currency="USD" fxRateToBase="7.8" assetCategory="STK" symbol="BBB" conid="1002" description="BBB CASH DIVIDEND USD 2.00 PER SHARE" dateTime="20260109;202000" settleDate="20260109" reportDate="20260109" amount="100" type="Dividends" transactionID="9001" levelOfDetail="DETAIL" />
<CashTransaction accountId="{ACCT}" currency="USD" fxRateToBase="7.8" assetCategory="STK" symbol="BBB" conid="1002" description="BBB US TAX" dateTime="20260109;202000" settleDate="20260109" reportDate="20260109" amount="-30" type="Withholding Tax" transactionID="9002" levelOfDetail="DETAIL" />
<CashTransaction accountId="{ACCT}" currency="USD" fxRateToBase="7.8" assetCategory="" symbol="" conid="" description="USD CREDIT INT FOR DEC-2025" dateTime="20260108" settleDate="20260108" reportDate="20260108" amount="1.5" type="Broker Interest Received" transactionID="9003" levelOfDetail="DETAIL" />
<CashTransaction accountId="{ACCT}" currency="HKD" fxRateToBase="1" assetCategory="" symbol="" conid="" description="CASH RECEIPTS / ELECTRONIC FUND TRANSFERS" dateTime="20260112" settleDate="20260112" reportDate="20260112" amount="100000" type="Deposits/Withdrawals" transactionID="9004" levelOfDetail="DETAIL" />
<CashTransaction accountId="{ACCT}" currency="USD" fxRateToBase="7.8" assetCategory="" symbol="" conid="" description="DISBURSEMENT INITIATED BY OWNER" dateTime="20260110" settleDate="20260110" reportDate="20260110" amount="-5000" type="Deposits/Withdrawals" transactionID="9005" levelOfDetail="DETAIL" />
<CashTransaction accountId="{ACCT}" currency="USD" fxRateToBase="7.8" assetCategory="" symbol="" conid="" description="Dividends summary" dateTime="" settleDate="" reportDate="20260109" amount="100" type="Dividends" transactionID="" levelOfDetail="SUMMARY" />
</CashTransactions>
<Trades>
<Trade accountId="{ACCT}" currency="USD" fxRateToBase="7.8" assetCategory="STK" symbol="AAA" description="AAA CORP" conid="1001" tradeID="5001" ibExecID="0000e0d5.0001.01.01" dateTime="20260109;101530" tradeDate="20260109" quantity="50" tradePrice="11" proceeds="-550" ibCommission="-5" taxes="0" cost="555" fifoPnlRealized="0" exchange="NYSE" levelOfDetail="EXECUTION" orderType="LMT" multiplier="1" />
<Trade accountId="{ACCT}" currency="USD" fxRateToBase="7.8" assetCategory="STK" symbol="AAA" description="AAA CORP" conid="1001" tradeID="" ibExecID="" dateTime="20260109;101530" tradeDate="20260109" quantity="50" tradePrice="11" proceeds="-550" ibCommission="-5" taxes="0" cost="555" fifoPnlRealized="0" exchange="" levelOfDetail="ORDER" orderType="LMT" multiplier="1" />
</Trades>
<OpenPositions>
<OpenPosition accountId="{ACCT}" currency="USD" fxRateToBase="7.8" assetCategory="STK" symbol="AAA" description="AAA CORP" conid="1001" reportDate="20260113" position="150" markPrice="12" positionValue="1800" costBasisPrice="10.5" costBasisMoney="1575" fifoPnlUnrealized="225" levelOfDetail="SUMMARY" />
<OpenPosition accountId="{ACCT}" currency="USD" fxRateToBase="7.8" assetCategory="STK" symbol="AAA" description="AAA CORP" conid="1001" reportDate="20260113" position="100" markPrice="12" positionValue="1200" costBasisPrice="10" costBasisMoney="1000" fifoPnlUnrealized="200" levelOfDetail="LOT" />
</OpenPositions>
<ConversionRates>
<ConversionRate reportDate="20260112" fromCurrency="USD" toCurrency="HKD" rate="7.79" />
<ConversionRate reportDate="20260113" fromCurrency="USD" toCurrency="HKD" rate="7.8" />
<ConversionRate reportDate="20260113" fromCurrency="RUB" toCurrency="HKD" rate="-1" />
</ConversionRates>
</FlexStatement>
</FlexStatements>
</FlexQueryResponse>
"""

# A later statement overlapping on Tue 13 and adding Wed 14 (no new flows).
FOLLOW_UP_XML = f"""<?xml version="1.0" encoding="UTF-8"?>
<FlexQueryResponse queryName="Synthetic" type="AF">
<FlexStatements count="1">
<FlexStatement accountId="{ACCT}" fromDate="20260113" toDate="20260114" period="Custom" whenGenerated="20260115;083000">
<EquitySummaryInBase>
<EquitySummaryByReportDateInBase accountId="{ACCT}" currency="HKD" reportDate="20260113" cash="271000" total="1050000" totalLong="1050000" totalShort="0" />
<EquitySummaryByReportDateInBase accountId="{ACCT}" currency="HKD" reportDate="20260114" cash="271000" total="1071000" totalLong="1071000" totalShort="0" />
</EquitySummaryInBase>
</FlexStatement>
</FlexStatements>
</FlexQueryResponse>
"""

EXPECTED_PNL = {
    datetime(2026, 1, 8): 0.0,
    datetime(2026, 1, 9): 10_000.0,
    datetime(2026, 1, 12): 29_000.0,
    datetime(2026, 1, 13): -50_000.0,
}


def _parse(xml: str):
    return FlexQueryClient(token="").parse_statement(xml)


@pytest.fixture
def flex_db(monkeypatch):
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
        db = Session()
        try:
            yield db
            db.commit()
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()

    monkeypatch.setattr("core.flex_importer.get_db_context", _ctx)
    monkeypatch.setattr("core.db_utils.get_db_context", _ctx)
    session = Session()
    yield session
    session.close()
    Base.metadata.drop_all(engine)


def _table_counts(db):
    return {
        model.__tablename__: db.query(model).count()
        for model in (
            PnLHistory,
            AccountSnapshot,
            CashTransaction,
            MTMPerformanceSummary,
            Trade,
            Position,
        )
    }


# ---------------------------------------------------------------------------
# Parsing
# ---------------------------------------------------------------------------


class TestParseEquitySummary:
    def test_daily_rows_sorted_in_base_currency(self):
        result = _parse(STATEMENT_XML)
        days = [r.report_date for r in result.equity_summary]
        assert days == sorted(EXPECTED_PNL)
        assert {r.currency for r in result.equity_summary} == {"HKD"}
        assert result.base_currency == "HKD"
        assert result.equity_summary[-1].total_short == 10_000

    def test_closing_nav_comes_from_last_daily_row(self):
        # The <EquitySummaryInBase> container has no attributes; it must not
        # be read as NAV = 0.
        result = _parse(STATEMENT_XML)
        assert result.net_liquidation == 1_050_000
        assert result.total_cash == 271_000

    def test_legacy_attribute_summary_still_read(self):
        xml = (
            f'<FlexQueryResponse><FlexStatements><FlexStatement accountId="{ACCT}" '
            'fromDate="20260113" toDate="20260113" whenGenerated="20260114;083000">'
            '<EquitySummaryInBase currency="HKD" total="123" cash="45" />'
            "</FlexStatement></FlexStatements></FlexQueryResponse>"
        )
        result = _parse(xml)
        assert result.equity_summary == []
        assert result.net_liquidation == 123
        assert result.total_cash == 45
        assert result.base_currency == "HKD"


class TestParseCashTransactions:
    def test_detail_rows_only_with_base_amounts(self):
        txns = {t.transaction_id: t for t in _parse(STATEMENT_XML).cash_transactions}
        assert set(txns) == {"9001", "9002", "9003", "9004", "9005"}  # no SUMMARY
        div = txns["9001"]
        assert div.currency == "USD" and div.amount == 100
        assert div.amount_in_base == pytest.approx(780)
        assert div.report_date == datetime(2026, 1, 9)
        assert div.date == datetime(2026, 1, 9, 20, 20)
        assert div.symbol == "BBB" and div.conid == "1002"

    def test_only_deposits_withdrawals_are_external_flows(self):
        txns = {t.transaction_id: t for t in _parse(STATEMENT_XML).cash_transactions}
        flows = {tid for tid, t in txns.items() if t.is_external_flow}
        assert flows == {"9004", "9005"}
        assert txns["9005"].amount_in_base == pytest.approx(-39_000)


class TestParseMTMPerformance:
    def test_rows_without_grand_total(self):
        rows = _parse(STATEMENT_XML).mtm_performance
        assert [r.description for r in rows] == [
            "AAA CORP",
            "BBB INC",
            "P/L on FX Translation",
            "Broker Interest",
        ]
        # The dropped "Total P/L" row equals the sum of the kept rows
        assert sum(r.total for r in rows) == pytest.approx(1172)
        aaa = rows[0]
        assert (aaa.conid, aaa.close_quantity, aaa.transaction_mtm) == (
            "1001",
            150,
            300,
        )
        assert aaa.commissions == -5 and aaa.total_with_accruals == 495


class TestParseTradesAndPositions:
    def test_execution_rows_only_with_exec_time_and_fx(self):
        trades = _parse(STATEMENT_XML).trades
        assert len(trades) == 1
        t = trades[0]
        assert t.exec_id == "0000e0d5.0001.01.01"
        assert t.trade_date == datetime(2026, 1, 9, 10, 15, 30)
        assert t.fx_rate_to_base == 7.8 and t.side == "BUY"

    def test_lot_rows_dropped(self):
        positions = _parse(STATEMENT_XML).positions
        assert [(p.symbol, p.quantity) for p in positions] == [("AAA", 150)]

    def test_fx_rates_latest_per_currency_into_base(self):
        rates = _parse(STATEMENT_XML).fx_rates
        assert rates == {"USD": 7.8, "HKD": 1.0}  # RUB -1 sentinel dropped


class TestFlexParserFile:
    def test_file_parser_exposes_new_sections(self, tmp_path):
        path = tmp_path / "statement.xml"
        path.write_text(STATEMENT_XML, encoding="utf-8")
        result = FlexParser().parse_file(str(path))

        assert result.parse_errors == []
        for section in ("equity_summary", "cash_transactions", "mtm_performance"):
            assert section in result.sections_found
        assert result.base_currency == "HKD"
        assert len(result.equity_summary) == 4
        assert result.cash_transactions["is_external_flow"].sum() == 2
        assert set(result.performance["description"]) == {
            "AAA CORP",
            "BBB INC",
            "P/L on FX Translation",
            "Broker Interest",
        }


# ---------------------------------------------------------------------------
# Import
# ---------------------------------------------------------------------------


class TestImportActivitySections:
    def test_nav_rows_with_flow_adjusted_pnl_and_returns(self, flex_db):
        from core.db_utils import import_all_flex_data

        import_all_flex_data(_parse(STATEMENT_XML))

        rows = flex_db.query(PnLHistory).order_by(PnLHistory.date).all()
        assert {r.date: r.total_pnl for r in rows} == pytest.approx(EXPECTED_PNL)
        assert all(r.total_cash is None for r in rows)  # Flex-row convention
        returns = [r.daily_return for r in rows]
        assert returns[0] is None
        assert returns[1:] == pytest.approx(
            [10_000 / 1_000_000, 29_000 / 1_010_000, -50_000 / 1_100_000]
        )

        snaps = flex_db.query(AccountSnapshot).order_by(AccountSnapshot.timestamp).all()
        assert [s.total_cash_value for s in snaps] == [
            200_000,
            210_000,
            271_000,
            271_000,
        ]
        assert snaps[-1].net_liquidation == 1_050_000
        assert snaps[-1].gross_position_value == 1_050_000

    def test_cash_transactions_and_mtm_stored(self, flex_db):
        from core.db_utils import import_all_flex_data

        import_all_flex_data(_parse(STATEMENT_XML))

        txns = {t.transaction_id: t for t in flex_db.query(CashTransaction)}
        assert len(txns) == 5
        assert txns["9002"].type == "Withholding Tax"
        assert txns["9002"].amount_in_base == pytest.approx(-234)
        assert txns["9005"].report_date == datetime(2026, 1, 10)
        assert txns["9005"].is_external_flow
        assert {t.base_currency for t in txns.values()} == {"HKD"}

        mtm = {m.row_key: m for m in flex_db.query(MTMPerformanceSummary)}
        assert set(mtm) == {"1001", "1002", "P/L on FX Translation", "Broker Interest"}
        assert mtm["1002"].other == 780
        assert mtm["1001"].from_date == datetime(2026, 1, 8)
        assert mtm["1001"].to_date == datetime(2026, 1, 13)

        trade = flex_db.query(Trade).one()
        assert trade.base_currency == "HKD" and trade.fx_rate_to_base == 7.8
        pos = flex_db.query(Position).one()
        assert pos.avg_cost == 10.5 and pos.timestamp == datetime(2026, 1, 13)

    def test_reimport_is_idempotent(self, flex_db):
        from core.db_utils import import_all_flex_data

        first = import_all_flex_data(_parse(STATEMENT_XML))
        counts = _table_counts(flex_db)
        pnl_before = {r.date: r.total_pnl for r in flex_db.query(PnLHistory)}

        second = import_all_flex_data(_parse(STATEMENT_XML))

        flex_db.expire_all()
        assert first["total_imported"] > 0
        assert second["total_imported"] == 0
        assert _table_counts(flex_db) == counts
        assert {r.date: r.total_pnl for r in flex_db.query(PnLHistory)} == pnl_before

    def test_flex_query_result_path_is_idempotent(self, flex_db):
        from core.flex_importer import import_flex_query_result

        first = import_flex_query_result(_parse(STATEMENT_XML))
        counts = _table_counts(flex_db)
        second = import_flex_query_result(_parse(STATEMENT_XML))

        assert first["pnl_records_imported"] == 4
        assert first["cash_transactions_imported"] == 5
        assert first["mtm_performance_rows"] == 4
        assert (second["trades_imported"], second["positions_imported"]) == (0, 0)
        assert second["pnl_records_imported"] == 0
        assert second["cash_transactions_imported"] == 0
        assert second["mtm_performance_rows"] == 0
        assert _table_counts(flex_db) == counts

    def test_fetch_all_reports_path_upserts_fx_rates(self, flex_db):
        # DASH-A10: the "fetch all reports" button (core.db_utils.import_all_flex_data)
        # goes through import_flex_query_result, so it stores FX rates too.
        from core.db_utils import import_all_flex_data

        out = import_all_flex_data(_parse(STATEMENT_XML))

        rates = {
            (r.from_currency, r.date): r.rate
            for r in flex_db.query(FxRate).filter(FxRate.to_currency == "HKD")
        }
        assert rates[("USD", datetime(2026, 1, 13))] == pytest.approx(7.8)
        assert out["fx_rates_imported"] >= 2
        assert "instruments_imported" in out

    def test_overlapping_statement_chains_onto_earlier_nav(self, flex_db):
        from core.flex_importer import import_flex_query_result

        import_flex_query_result(_parse(STATEMENT_XML))
        import_flex_query_result(_parse(FOLLOW_UP_XML))

        rows = {r.date: r for r in flex_db.query(PnLHistory)}
        assert len(rows) == 5
        # Tue 13 keeps its flow-free P&L against Mon 12 from the first import
        assert rows[datetime(2026, 1, 13)].total_pnl == pytest.approx(-50_000)
        assert rows[datetime(2026, 1, 14)].total_pnl == pytest.approx(21_000)
        assert rows[datetime(2026, 1, 14)].daily_return == pytest.approx(
            21_000 / 1_050_000
        )

    def test_revised_cash_transaction_updates_in_place(self, flex_db):
        from core.flex_importer import import_activity_sections

        import_activity_sections(_parse(STATEMENT_XML))
        revised = STATEMENT_XML.replace(
            'amount="100000" type="Deposits/Withdrawals"',
            'amount="90000" type="Deposits/Withdrawals"',
        )
        stats = import_activity_sections(_parse(revised))

        assert stats["cash_transactions"] == {"imported": 0, "updated": 1, "skipped": 4}
        assert flex_db.query(CashTransaction).count() == 5
        mon = (
            flex_db.query(PnLHistory)
            .filter(PnLHistory.date == datetime(2026, 1, 12))
            .one()
        )
        assert mon.total_pnl == pytest.approx(39_000)
