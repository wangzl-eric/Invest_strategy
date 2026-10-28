"""Strategy tagging (dashboard plan B1): orderRef out, Flex orderReference back.

The execution runner stamps IBKR orderRef = "<strategy_id>|<run_id>"; the Flex
import reads orderReference into Trade.strategy_id. All data here is synthetic
(fake account, invented numbers) — the repo is public.
"""
from contextlib import contextmanager
from datetime import datetime, timezone
from types import SimpleNamespace

import pandas as pd
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from alpha_research.execution.runner import ExecutionRunner, RunnerConfig
from alpha_research.execution.types import Fill, OrderRequest
from core.flex_importer import import_trades_from_flex
from core.flex_query_client import FlexQueryClient
from core.models import Base, ExecutionFill, ExecutionOrder, Trade
from core.strategy_tags import format_order_ref, parse_order_ref

pytestmark = pytest.mark.unit

ACCT = "U0000000"


@pytest.fixture
def db(monkeypatch):
    """In-memory DB wired into the execution audit and the Flex importer."""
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

    monkeypatch.setattr("alpha_research.execution.audit.get_db_context", _ctx)
    monkeypatch.setattr("core.flex_importer.get_db_context", _ctx)
    session = Session()
    yield session
    session.close()
    Base.metadata.drop_all(engine)


# ---------------------------------------------------------------------------
# Tag format
# ---------------------------------------------------------------------------


class TestOrderRef:
    def test_round_trip(self):
        ref = format_order_ref("sector_rotation_v1", "20261028T0900")
        assert ref == "sector_rotation_v1|20261028T0900"
        assert parse_order_ref(ref) == ("sector_rotation_v1", "20261028T0900")

    def test_no_run_id(self):
        assert format_order_ref("mom_v2") == "mom_v2|"
        assert parse_order_ref("mom_v2|") == ("mom_v2", None)

    def test_bare_reference_is_a_strategy(self):
        # A reference typed by hand in TWS, without the separator
        assert parse_order_ref("carry") == ("carry", None)

    @pytest.mark.parametrize("ref", [None, "", "  ", "nan", "|run1"])
    def test_untagged(self, ref):
        assert parse_order_ref(ref) == (None, None)

    @pytest.mark.parametrize(
        "strategy_id,run_id", [("", "r"), ("a|b", "r"), ("a", "r|1")]
    )
    def test_rejects_bad_tags(self, strategy_id, run_id):
        with pytest.raises(ValueError):
            format_order_ref(strategy_id, run_id)


# ---------------------------------------------------------------------------
# Execution runner
# ---------------------------------------------------------------------------


class FakeBroker:
    name = "fake"

    def __init__(self):
        self.sent: list[OrderRequest] = []
        self.fills: list[Fill] = []

    def submit_order(self, order: OrderRequest) -> str:
        self.sent.append(order)
        return str(len(self.sent))

    def poll_fills(self) -> list[Fill]:
        out, self.fills = self.fills, []
        return out


def _fill(exec_id: str, order_ref: str = "") -> Fill:
    return Fill(
        timestamp=datetime(2026, 10, 28, 14, 0, tzinfo=timezone.utc),
        symbol="SPY",
        side="BUY",
        quantity=10,
        fill_price=500.0,
        exec_id=exec_id,
        order_ref=order_ref,
    )


class TestRunnerTagging:
    def test_orders_carry_the_strategy_tag(self, db):
        broker = FakeBroker()
        cfg = RunnerConfig(account_id=ACCT, strategy_id="mom_v2", run_id="run42")
        runner = ExecutionRunner(broker=broker, price_getter=lambda s: 100.0, cfg=cfg)

        ids = runner.submit_orders(
            [OrderRequest(symbol="SPY", side="BUY", quantity=10)]
        )

        assert [o.order_ref for o in broker.sent] == ["mom_v2|run42"]
        row = db.get(ExecutionOrder, ids[0])
        assert (row.strategy_id, row.order_ref) == ("mom_v2", "mom_v2|run42")

    def test_untagged_runner_sends_no_order_ref(self, db):
        broker = FakeBroker()
        runner = ExecutionRunner(broker=broker, price_getter=lambda s: 100.0)

        ids = runner.submit_orders([OrderRequest(symbol="SPY", side="BUY", quantity=1)])

        assert broker.sent[0].order_ref == ""
        row = db.get(ExecutionOrder, ids[0])
        assert row.strategy_id is None and row.order_ref is None

    def test_fills_take_the_strategy_of_their_order_ref(self, db):
        broker = FakeBroker()
        cfg = RunnerConfig(strategy_id="mom_v2", run_id="run42")
        runner = ExecutionRunner(broker=broker, price_getter=lambda s: 100.0, cfg=cfg)
        broker.fills = [
            _fill("e1", "carry|r7"),  # another strategy's order
            _fill("e2"),  # no ref, linked to one of this runner's orders
            _fill("e3"),  # no ref, no linkage: unknown
        ]

        runner.poll_and_record_fills(order_id_map={"e2": 1})

        tags = {f.exec_id: f.strategy_id for f in db.query(ExecutionFill)}
        assert tags == {"e1": "carry", "e2": "mom_v2", "e3": None}


class TestIBKRBrokerOrderRef:
    def test_order_ref_set_on_the_ib_order(self, monkeypatch):
        import ib_insync

        from alpha_research.execution.ibkr_broker import IBKRBroker

        placed = []

        class FakeIB:
            def placeOrder(self, order_id, contract, order):
                placed.append(order)
                return SimpleNamespace(order=SimpleNamespace(orderId=order_id))

        broker = IBKRBroker()
        broker._ib = FakeIB()
        monkeypatch.setattr(broker, "_ensure_connected", lambda: True)
        broker.submit_order(
            OrderRequest(symbol="SPY", side="BUY", quantity=5, order_ref="mom_v2|run42")
        )
        assert isinstance(placed[0], ib_insync.MarketOrder)
        assert placed[0].orderRef == "mom_v2|run42"

    def test_fill_keeps_the_execution_order_ref(self):
        from alpha_research.execution.ibkr_broker import _ib_fill_to_fill

        ib_fill = SimpleNamespace(
            execution=SimpleNamespace(
                side="BOT",
                shares=5,
                price=500.0,
                exchange="ARCA",
                execId="0000e0d5.0001.01.01",
                orderRef="mom_v2|run42",
            ),
            commissionReport=None,
            time=datetime(2026, 10, 28, 14, 0, tzinfo=timezone.utc),
            contract=SimpleNamespace(symbol="SPY"),
        )
        assert _ib_fill_to_fill(ib_fill).order_ref == "mom_v2|run42"


# ---------------------------------------------------------------------------
# Flex import
# ---------------------------------------------------------------------------


def _statement(order_ref_tagged: str, order_ref_plain: str = "") -> str:
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<FlexQueryResponse queryName="Synthetic" type="AF">
<FlexStatements count="1">
<FlexStatement accountId="{ACCT}" fromDate="20261028" toDate="20261028" period="Custom" whenGenerated="20261029;083000">
<Trades>
<Trade accountId="{ACCT}" currency="USD" fxRateToBase="7.8" assetCategory="STK" symbol="SPY" description="SPDR S&amp;P 500" conid="2001" tradeID="7001" ibExecID="0000e0d5.0002.01.01" dateTime="20261028;100000" tradeDate="20261028" quantity="10" tradePrice="500" proceeds="-5000" ibCommission="-1" taxes="0" cost="5001" fifoPnlRealized="0" exchange="ARCA" levelOfDetail="EXECUTION" orderType="MKT" multiplier="1" orderReference="{order_ref_tagged}" />
<Trade accountId="{ACCT}" currency="USD" fxRateToBase="7.8" assetCategory="STK" symbol="QQQ" description="INVESCO QQQ" conid="2002" tradeID="7002" ibExecID="0000e0d5.0003.01.01" dateTime="20261028;110000" tradeDate="20261028" quantity="-3" tradePrice="400" proceeds="1200" ibCommission="-1" taxes="0" cost="-1150" fifoPnlRealized="49" exchange="NASDAQ" levelOfDetail="EXECUTION" orderType="LMT" multiplier="1" orderReference="{order_ref_plain}" />
</Trades>
</FlexStatement>
</FlexStatements>
</FlexQueryResponse>
"""


def _trades(xml: str):
    return FlexQueryClient(token="").parse_statement(xml).trades


class TestFlexImport:
    def test_xml_order_reference_is_parsed(self):
        trades = {t.symbol: t for t in _trades(_statement("mom_v2|run42"))}
        assert trades["SPY"].order_ref == "mom_v2|run42"
        assert trades["QQQ"].order_ref is None

    def test_csv_order_reference_is_parsed(self):
        df = pd.DataFrame(
            {
                "ClientAccountID": [ACCT, ACCT],
                "Symbol": ["SPY", "QQQ"],
                "TradeID": ["7001", "7002"],
                "TradeDate": ["20261028", "20261028"],
                "Quantity": [10, -3],
                "TradePrice": [500, 400],
                "OrderReference": ["mom_v2|run42", float("nan")],
            }
        )
        trades = FlexQueryClient(token="")._parse_csv_trades(df, ACCT)
        assert [t.order_ref for t in trades] == ["mom_v2|run42", None]

    def test_import_sets_strategy_id(self, db):
        assert import_trades_from_flex(_trades(_statement("mom_v2|run42")), "HKD") == 2

        rows = {t.symbol: t for t in db.query(Trade)}
        assert (rows["SPY"].strategy_id, rows["SPY"].order_ref) == (
            "mom_v2",
            "mom_v2|run42",
        )
        assert rows["QQQ"].strategy_id is None and rows["QQQ"].order_ref is None

    def test_reimport_tags_untagged_rows_but_keeps_existing_tags(self, db):
        import_trades_from_flex(_trades(_statement("", "")), "HKD")
        qqq = db.query(Trade).filter_by(symbol="QQQ").one()
        qqq.strategy_id = "manual_book"  # e.g. tagged by hand (B2)
        db.commit()

        assert (
            import_trades_from_flex(
                _trades(_statement("mom_v2|run42", "carry|r7")), "HKD"
            )
            == 0
        )

        db.expire_all()
        rows = {t.symbol: t.strategy_id for t in db.query(Trade)}
        assert rows == {"SPY": "mom_v2", "QQQ": "manual_book"}
