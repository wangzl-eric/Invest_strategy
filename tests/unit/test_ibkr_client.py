"""IBKRClient behaviour with a mocked IB connection (no Gateway needed)."""

import math
from datetime import datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

from core import ibkr_client as mod
from core.ibkr_client import IBKRClient, _num, duration_for_range

pytestmark = pytest.mark.unit
NAN = float("nan")


def _client(**kw):
    c = IBKRClient(**kw)
    c.ib = MagicMock()
    c.ib.isConnected.return_value = True
    c.ib.managedAccounts.return_value = ["DU1234567"]
    c.connected = True
    return c


# ----------------------------------------------------------------- helpers


def test_num_keeps_zero_and_drops_unset_values():
    assert _num(0) == 0.0 and _num("12.5") == 12.5
    assert _num(None) is None and _num(NAN) is None and _num("abc") is None
    assert _num(1.7976931348623157e308) is None and _num(2147483647) is None


def test_duration_for_range():
    assert duration_for_range(datetime(2024, 1, 1), datetime(2024, 1, 5)) == "5 D"
    assert duration_for_range(datetime(2024, 1, 1), datetime(2024, 12, 30)) == "365 D"
    # 1,097 days: 3 Y (1,095) would not cover the range
    assert duration_for_range(datetime(2022, 1, 1), datetime(2024, 12, 31)) == "4 Y"


# ---------------------------------------------------------------- contracts


def test_contract_types():
    c = IBKRClient()
    assert c._create_contract("SPX", "IND", "CBOE").secType == "IND"
    assert c._create_contract("ES", "FUT", "CME", expiry="202612").secType == "FUT"
    cont = c._create_contract("CL", "FUT", "NYMEX")
    assert cont.secType == "CONTFUT" and cont.exchange == "NYMEX"
    opt = c._create_contract(
        "SPY", "OPT", expiry="20261218", strike=600, opt_type="call"
    )
    assert (opt.secType, opt.right, opt.strike) == ("OPT", "C", 600.0)
    fop = c._create_contract(
        "ES", "FOP", "CME", expiry="20261218", strike=7000, opt_type="P"
    )
    assert (fop.secType, fop.right) == ("FOP", "P")


def test_option_without_terms_raises_instead_of_becoming_a_stock():
    with pytest.raises(ValueError, match="expiry, strike and opt_type"):
        IBKRClient()._create_contract("SPY", "OPT")


# ------------------------------------------------- client ids and sharing


def test_code_defaults_are_gateway_paper_readonly_delayed():
    from core.config import IBKRConfig

    f = IBKRConfig.model_fields
    assert (
        f["port"].default == 4002
        and f["readonly"].default is True
        and f["market_data_type"].default == 3
    )


def test_client_id_per_component():
    assert IBKRClient(component="dashboard").client_id == 1
    assert IBKRClient(component="scheduler").client_id == 2
    assert IBKRClient(component="research").client_id == 3
    assert IBKRClient(component="execution").client_id == 10
    assert IBKRClient(client_id=90).client_id == 90


@pytest.mark.asyncio
async def test_shared_client_is_one_instance_and_ignores_plain_disconnect(monkeypatch):
    monkeypatch.setattr(mod, "_SHARED", {})
    a, b = IBKRClient.shared("dashboard"), IBKRClient.shared("dashboard")
    assert a is b and IBKRClient.shared("research") is not a
    a.ib = MagicMock()
    a.ib.isConnected.return_value = True
    await a.disconnect()
    a.ib.disconnect.assert_not_called()
    await a.disconnect(force=True)
    a.ib.disconnect.assert_called_once()


@pytest.mark.asyncio
async def test_connect_is_readonly_with_component_id_and_delayed_data():
    c = IBKRClient(component="scheduler")
    c.ib = MagicMock()
    c.ib.connectAsync = AsyncMock()
    c.ib.isConnected.side_effect = [False, True]
    c.ib.accountValues.return_value = [SimpleNamespace(tag="NetLiquidation")]
    assert await c._connect_impl() is True
    kw = c.ib.connectAsync.call_args.kwargs
    assert kw["clientId"] == 2 and kw["readonly"] is True
    assert kw["port"] == mod.settings.ibkr.port  # .env may override the 4002 default
    c.ib.reqMarketDataType.assert_called_once_with(3)


# ------------------------------------------------------------------ account


@pytest.mark.asyncio
async def test_pnl_comes_from_reqpnl_and_is_cancelled():
    c = _client()
    c.ib.accountValues.return_value = [
        SimpleNamespace(tag="NetLiquidation", value="250000", currency="HKD"),
        SimpleNamespace(tag="TotalCashValue", value="1000", currency="USD"),
        SimpleNamespace(tag="TotalCashValue", value="7800", currency="BASE"),
    ]
    c.ib.reqPnL.return_value = SimpleNamespace(
        dailyPnL=-120.5, unrealizedPnL=3400.0, realizedPnL=0.0
    )
    out = await c.get_pnl()
    assert out["dailyPnL"] == -120.5 and out["unrealizedPnL"] == 3400.0
    assert out["realizedPnL"] == 0.0 and out["totalPnL"] == 3400.0  # zero stays zero
    assert (
        out["netLiquidation"] == 250000.0 and out["totalCash"] == 7800.0
    )  # BASE row preferred

    c.ib.reqPnL.assert_called_once_with("DU1234567")
    c.ib.cancelPnL.assert_called_once_with("DU1234567")


@pytest.mark.asyncio
async def test_account_summary_reports_the_base_currency_code():
    c = _client()
    c.ib.accountValues.return_value = [
        SimpleNamespace(tag="Currency", value="BASE", currency="BASE"),  # what IB sends
        SimpleNamespace(tag="NetLiquidation", value="250000", currency="HKD"),
    ]
    s = await c.get_account_summary()
    assert s["Currency"] == "HKD" and s["NetLiquidation"] == 250000.0


@pytest.mark.asyncio
async def test_pnl_not_yet_received_is_none_not_zero():
    c = _client()
    c.ib.accountValues.return_value = []
    c.ib.reqPnL.return_value = SimpleNamespace(
        dailyPnL=NAN, unrealizedPnL=NAN, realizedPnL=NAN
    )
    out = await c.get_pnl(wait_seconds=0.3)
    assert (
        out["dailyPnL"] is None
        and out["realizedPnL"] is None
        and out["totalPnL"] is None
    )
    c.ib.cancelPnL.assert_called_once()


@pytest.mark.asyncio
async def test_trades_come_from_reqexecutions_with_commission():
    c = _client()
    fill = SimpleNamespace(
        execution=SimpleNamespace(
            acctNumber="DU1234567",
            execId="e1",
            time=datetime(2026, 10, 1, 15),
            side="BOT",
            shares=10,
            price=600.5,
            cumQty=10,
            avgPrice=600.5,
        ),
        contract=SimpleNamespace(
            conId=1, symbol="SPY", localSymbol="SPY", secType="STK", currency="USD"
        ),
        commissionReport=SimpleNamespace(
            commission=1.0, realizedPNL=1.7976931348623157e308
        ),
    )
    c.ib.reqExecutionsAsync = AsyncMock(return_value=[fill])
    out = await c.get_trades()
    assert out[0]["execution"]["price"] == 600.5 and out[0]["commission"] == 1.0
    assert out[0]["realizedPnL"] is None  # IB's unset marker, not a number


# --------------------------------------------------------- market data, news


@pytest.mark.asyncio
async def test_quote_subscription_is_always_cancelled():
    c = _client()
    c.ib.reqMktData.return_value = SimpleNamespace(
        bid=599.9,
        ask=600.1,
        last=NAN,
        bidSize=3,
        askSize=4,
        lastSize=NAN,
        volume=0,
        close=598.0,
        high=NAN,
        low=NAN,
        marketDataType=3,
    )
    q = await c.get_quote("SPY")
    assert (
        q["bid"] == 599.9
        and q["last"] is None
        and q["volume"] == 0.0
        and q["market_data_type"] == 3
    )
    c.ib.cancelMktData.assert_called_once()


@pytest.mark.asyncio
async def test_news_legacy_default_means_all_entitled_providers():
    c = _client()
    c.ib.qualifyContractsAsync = AsyncMock(return_value=[SimpleNamespace(conId=756733)])
    c.ib.reqNewsProvidersAsync = AsyncMock(
        return_value=[SimpleNamespace(code="BRFG"), SimpleNamespace(code="DJNL")]
    )
    c.ib.reqHistoricalNewsAsync = AsyncMock(
        return_value=[
            SimpleNamespace(
                articleId="BRFG$1",
                headline="SPY up",
                providerCode="BRFG",
                time=datetime(2026, 10, 1, 14),
            )
        ]
    )
    out = await c.get_news_articles("SPY", provider_code="IBKR", max_articles=5)
    assert out[0]["title"] == "SPY up" and out[0]["source"] == "BRFG"
    assert c.ib.reqHistoricalNewsAsync.call_args.args[:2] == (756733, "BRFG+DJNL")
    assert await c.get_news_articles("SPY", provider_code="NOTENTITLED") == []


@pytest.mark.asyncio
async def test_bulletins_subscribe_read_cancel():
    c = _client()
    c.ib.newsBulletins.return_value = [
        SimpleNamespace(msgId=1, msgType=1, message="halt", origExchange="NYSE")
    ]
    out = await c.get_market_bulletins(wait_seconds=0)
    assert out == [{"msg_id": 1, "msg_type": 1, "message": "halt", "exchange": "NYSE"}]
    c.ib.reqNewsBulletins.assert_called_once_with(True)
    c.ib.cancelNewsBulletins.assert_called_once()


@pytest.mark.asyncio
async def test_historical_data_derives_duration_from_start_date():
    c = _client()
    c.ib.reqHistoricalDataAsync = AsyncMock(
        return_value=[
            SimpleNamespace(
                date=datetime(2024, 1, d), open=1, high=2, low=0.5, close=1.5, volume=10
            )
            for d in (2, 3, 4)
        ]
    )
    df = await c.get_historical_data(
        "SPY", start_date=datetime(2024, 1, 3), end_date=datetime(2024, 1, 4)
    )
    assert c.ib.reqHistoricalDataAsync.call_args.kwargs["durationStr"] == "2 D"
    assert len(df) == 2  # 01-02 trimmed
    with pytest.raises(ValueError, match="Invalid duration"):
        await c.get_historical_data("SPY", duration="forever")
    assert not math.isnan(df["close"].iloc[0])
