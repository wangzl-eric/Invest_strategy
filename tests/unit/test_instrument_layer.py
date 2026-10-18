"""A4 instrument layer: multiplier-aware valuation (ES / SPX), instruments, schema sync.

Synthetic contracts, accounts and prices only (the repo is public).
"""
from contextlib import contextmanager
from datetime import datetime
from types import SimpleNamespace

import pytest
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from core.instruments import effective_multiplier, position_values, upsert_instruments
from core.models import Base, Instrument, Position, Trade
from core.schema_migrations import add_missing_columns

pytestmark = pytest.mark.unit

ACCT = "U0000000"


class TestPositionValues:
    def test_es_future_counts_pnl_in_nav_and_notional_as_exposure(self):
        # 2 ES at 5,000 x 50 = 500,000 notional; NAV only gets the unrealized P&L
        v = position_values(2, 5000.0, "FUT", multiplier=50, unrealized_pnl=1250.0)
        assert v == {
            "multiplier": 50.0,
            "market_value": 500_000.0,
            "nav_value": 1250.0,
            "exposure": 500_000.0,
        }

    def test_short_es_future(self):
        v = position_values(-1, 5000.0, "FUT", multiplier=50, unrealized_pnl=-300.0)
        assert (v["exposure"], v["nav_value"]) == (-250_000.0, -300.0)

    def test_spx_call_premium_value_and_underlying_notional(self):
        # 1 SPX call at 25.50 x 100 = 2,550 premium; notional on SPX 5,000 = 500,000
        v = position_values(1, 25.5, "OPT", multiplier=100, underlying_price=5000.0)
        assert (v["market_value"], v["nav_value"], v["exposure"]) == (
            2550.0,
            2550.0,
            500_000.0,
        )

    def test_short_spx_puts_without_underlying_price(self):
        v = position_values(-2, 10.0, "OPT", multiplier=100)
        assert (v["market_value"], v["nav_value"], v["exposure"]) == (
            -2000.0,
            -2000.0,
            None,
        )

    def test_stock_defaults_to_unit_multiplier(self):
        v = position_values(10, 100.0, "STK")
        assert (v["multiplier"], v["market_value"], v["nav_value"], v["exposure"]) == (
            1.0,
            1000.0,
            1000.0,
            1000.0,
        )

    def test_derivative_without_multiplier_is_not_guessed(self):
        assert effective_multiplier("OPT", "") is None
        assert effective_multiplier("FUT", 0) is None
        assert position_values(1, 25.5, "OPT")["market_value"] is None
        assert effective_multiplier("STK", None) == 1.0


@pytest.fixture
def session():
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


def _inst(conid, **kw):
    return SimpleNamespace(conid=conid, **kw)


def test_flex_wins_over_tws_and_tws_fills_gaps(session):
    upsert_instruments(session, [_inst("1", symbol="ES", multiplier=5.0)], source="tws")
    upsert_instruments(
        session, [_inst("1", symbol="ES", multiplier=50.0)], source="flex"
    )
    stats = upsert_instruments(
        session,
        [_inst("1", multiplier=1.0), _inst("2", symbol="SPX", multiplier=100.0)],
        source="tws",
    )
    session.commit()
    assert stats == {"inserted": 1, "updated": 0}
    es = session.query(Instrument).filter_by(conid="1").one()
    assert (es.multiplier, es.source) == (50.0, "flex")
    assert session.query(Instrument).filter_by(conid="2").one().source == "tws"


STATEMENT = f"""<FlexQueryResponse queryName="Synthetic" type="AF"><FlexStatements count="1">
<FlexStatement accountId="{ACCT}" fromDate="20260108" toDate="20260109" period="Custom" whenGenerated="20260110;080000">
<OpenPositions>
<OpenPosition accountId="{ACCT}" currency="USD" assetCategory="FUT" symbol="ESH6" description="ES 20MAR26" conid="9001" multiplier="50" underlyingSymbol="ES" expiry="20260320" reportDate="20260109" position="2" markPrice="5000" positionValue="500000" costBasisPrice="4990" costBasisMoney="499000" fifoPnlUnrealized="1000" levelOfDetail="SUMMARY" />
</OpenPositions>
<SecuritiesInfo>
<SecurityInfo currency="USD" assetCategory="OPT" symbol="SPX   260320C05000000" description="SPX 20MAR26 5000 C" conid="9002" underlyingConid="416904" underlyingSymbol="SPX" multiplier="100" strike="5000" expiry="20260320" putCall="C" listingExchange="CBOE" />
<SecurityInfo currency="USD" assetCategory="STK" symbol="SPY" description="SPDR S&amp;P 500" conid="9003" multiplier="1" strike="" expiry="" putCall="" />
</SecuritiesInfo>
</FlexStatement></FlexStatements></FlexQueryResponse>"""


def test_parser_reads_instruments_and_position_contract_fields():
    from core.flex_query_client import FlexQueryClient

    r = FlexQueryClient(token="").parse_statement(STATEMENT)
    by_conid = {i.conid: i for i in r.instruments}
    assert set(by_conid) == {"9001", "9002", "9003"}
    spx = by_conid["9002"]
    assert (spx.asset_category, spx.multiplier, spx.strike, spx.put_call) == (
        "OPT",
        100.0,
        5000.0,
        "C",
    )
    assert (spx.underlying_symbol, spx.expiry) == ("SPX", datetime(2026, 3, 20))
    assert by_conid["9003"].strike is None and by_conid["9003"].expiry is None
    (pos,) = r.positions
    assert (pos.conid, pos.multiplier) == ("9001", 50.0)


def test_import_stores_instruments_and_fills_links_on_existing_rows(
    session, monkeypatch
):
    from core import flex_importer
    from core.flex_query_client import FlexQueryClient

    @contextmanager
    def _ctx():
        s = session.Session()
        try:
            yield s
            s.commit()
        finally:
            s.close()

    monkeypatch.setattr("core.flex_importer.get_db_context", _ctx)
    monkeypatch.setattr("core.db_utils.get_db_context", _ctx)
    # A row imported before A4: same position, no contract details
    session.add(
        Position(
            account_id=ACCT,
            timestamp=datetime(2026, 1, 9),
            symbol="ESH6",
            sec_type="FUT",
            quantity=2,
        )
    )
    session.commit()

    result = FlexQueryClient(token="").parse_statement(STATEMENT)
    stats = flex_importer.import_flex_query_result(result)

    assert stats["instruments_imported"] == 3
    pos = session.query(Position).filter_by(symbol="ESH6").one()
    assert (pos.conid, pos.multiplier) == ("9001", 50.0)


class TestAddMissingColumns:
    def test_adds_columns_and_their_indexes_once(self):
        engine = create_engine("sqlite:///:memory:", poolclass=StaticPool)
        with engine.begin() as conn:  # a pre-A4 "trades" table without conid
            conn.execute(
                text(
                    "CREATE TABLE trades (id INTEGER PRIMARY KEY, account_id VARCHAR NOT NULL,"
                    " exec_id VARCHAR NOT NULL, exec_time DATETIME NOT NULL,"
                    " symbol VARCHAR NOT NULL, shares FLOAT NOT NULL, price FLOAT NOT NULL)"
                )
            )
        Base.metadata.create_all(engine)
        added = add_missing_columns(engine, Base.metadata)
        assert "trades.conid" in added and "trades.multiplier" in added
        insp = inspect(engine)
        assert "conid" in {c["name"] for c in insp.get_columns("trades")}
        assert any(ix["column_names"] == ["conid"] for ix in insp.get_indexes("trades"))
        assert add_missing_columns(engine, Base.metadata) == []

    def test_old_rows_read_null_and_orm_still_works(self):
        engine = create_engine("sqlite:///:memory:", poolclass=StaticPool)
        with engine.begin() as conn:
            conn.execute(
                text(
                    "CREATE TABLE trades (id INTEGER PRIMARY KEY, account_id VARCHAR NOT NULL,"
                    " exec_id VARCHAR NOT NULL, exec_time DATETIME NOT NULL,"
                    " symbol VARCHAR NOT NULL, shares FLOAT NOT NULL, price FLOAT NOT NULL)"
                )
            )
            conn.execute(
                text(
                    "INSERT INTO trades (account_id, exec_id, exec_time, symbol, shares, price)"
                    " VALUES ('U0000000', 'e1', '2026-01-09 10:00:00', 'SPY', 1, 500)"
                )
            )
        Base.metadata.create_all(engine)
        add_missing_columns(engine, Base.metadata)
        s = sessionmaker(bind=engine)()
        trade = s.query(Trade).one()
        assert trade.conid is None
