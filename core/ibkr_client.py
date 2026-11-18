"""IBKR API client wrapper with connection management and error handling.

Read-only by default (``settings.ibkr.readonly``): analytics never places orders;
also enable *Read-Only API* in IB Gateway. Each component connects with its own
client id (``IBKRClient(component="dashboard")``) so concurrent processes do not
kick each other off (IB error 326).

Sources of truth: account P&L comes from IB's PnL subscription (``reqPnL``); trade
history beyond the current day comes from Flex statements, not from this API.
"""
import asyncio
import logging
import math
import os
import re
import time
from datetime import datetime
from typing import Any, Dict, List, Optional

import pandas as pd
from ib_insync import (
    IB,
    ContFuture,
    Contract,
    ExecutionFilter,
    Forex,
    Future,
    FuturesOption,
    Index,
    Option,
    Stock,
)

from core.config import settings

# Import circuit breaker if available
try:
    from core.circuit_breaker import CircuitState, ibkr_circuit_breaker
except ImportError:
    ibkr_circuit_breaker = None
    CircuitState = None

logger = logging.getLogger(__name__)


# Common durations for historical data requests (any "<n> S|D|W|M|Y" is accepted)
HISTORICAL_DURATIONS = [
    "1 D",
    "2 D",
    "3 D",
    "4 D",
    "5 D",
    "6 D",
    "7 D",
    "1 W",
    "2 W",
    "3 W",
    "4 W",
    "1 M",
    "2 M",
    "3 M",
    "4 M",
    "5 M",
    "6 M",
    "1 Y",
    "2 Y",
    "3 Y",
    "5 Y",
    "10 Y",
]
_DURATION_RE = re.compile(r"^[1-9]\d* [SDWMY]$")

# Valid intervals for historical data
HISTORICAL_INTERVALS = [
    "1 secs",
    "5 secs",
    "10 secs",
    "15 secs",
    "30 secs",
    "1 min",
    "2 mins",
    "3 mins",
    "5 mins",
    "10 mins",
    "15 mins",
    "20 mins",
    "30 mins",
    "1 hour",
    "2 hours",
    "3 hours",
    "4 hours",
    "8 hours",
    "1 day",
    "1 week",
    "1 month",
]

# IB's "no value" markers: NaN, and DBL_MAX / INT_MAX for unset numeric fields
_UNSET = 1.7976931348623157e308


def _num(value: Any) -> Optional[float]:
    """IB number -> float; None for missing, NaN or IB's unset marker. Zero stays zero."""
    if value is None:
        return None
    try:
        x = float(value)
    except (TypeError, ValueError):
        return None
    if math.isnan(x) or math.isinf(x) or abs(x) >= _UNSET or x == 2147483647:
        return None
    return x


def duration_for_range(start: datetime, end: datetime) -> str:
    """Smallest IB duration string that covers [start, end]."""
    days = max(1, (pd.Timestamp(end) - pd.Timestamp(start)).days + 1)
    if days <= 365:
        return f"{days} D"
    return f"{math.ceil(days / 365)} Y"


_SHARED: Dict[str, "IBKRClient"] = {}


SUMMARY_TAGS = (
    "TotalCashValue",
    "NetLiquidation",
    "BuyingPower",
    "GrossPositionValue",
    "AvailableFunds",
    "ExcessLiquidity",
)


def pick_base_account_values(account_values) -> Dict[str, Any]:
    """Account-summary tags in the account's base currency.

    TWS reports some tags once per currency (e.g. TotalCashValue for USD, HKD and
    a "BASE" total). For each tag take the "BASE" row, else the row in the base
    currency (the currency NetLiquidation is reported in), else the only row;
    ambiguous tags are left out rather than guessed. Adds "Currency" (base code).
    """
    by_tag: Dict[str, Dict[str, Any]] = {}
    for av in account_values:
        if av.tag in SUMMARY_TAGS:
            by_tag.setdefault(av.tag, {})[av.currency or ""] = av.value

    base = next(
        (c for c in by_tag.get("NetLiquidation", {}) if c and c != "BASE"), None
    )
    summary: Dict[str, Any] = {}
    for tag, values in by_tag.items():
        if "BASE" in values:
            raw = values["BASE"]
        elif base in values:
            raw = values[base]
        elif len(values) == 1:
            raw = next(iter(values.values()))
        else:
            logger.warning(f"{tag}: no BASE/base-currency row in {sorted(values)}")
            continue
        try:
            summary[tag] = float(raw)
        except (ValueError, TypeError):
            summary[tag] = raw
    if base:
        summary["Currency"] = base
    return summary


class IBKRClient:
    """IBKR API client with automatic reconnection and error handling.

    Use ``IBKRClient.shared(component)`` in long-running processes; construct
    directly only for a one-off connection with its own client id.
    """

    def __init__(
        self, component: Optional[str] = None, client_id: Optional[int] = None
    ):
        """``component``: dashboard | scheduler | research | execution — picks the
        fixed client id (settings.ibkr.client_id_<component>); ``client_id`` overrides.
        """
        self.ib = IB()
        self.component = component
        self.client_id = (
            client_id
            if client_id is not None
            else settings.ibkr.client_id_for(component)
        )
        self.connected = False
        self.connection_attempts = 0
        self.max_retries = 5
        self.retry_delay = 5  # seconds
        self._handlers_setup = False
        self._setup_event_handlers()

    @classmethod
    def shared(cls, component: str = "research") -> "IBKRClient":
        """One connection per component per process (a second connection with the same
        client id would kick the first off). ``disconnect()`` on a shared client is a
        no-op unless ``force=True``: callers that "clean up" after a request must not
        close the connection everyone else is using."""
        client = _SHARED.get(component)
        if client is None:
            client = cls(component=component)
            client._shared = True
            _SHARED[component] = client
        return client

    def _setup_event_handlers(self):
        """Set up event handlers for connection, disconnection, and errors."""
        if self._handlers_setup:
            return
        self.ib.disconnectedEvent += self._on_disconnect
        self.ib.errorEvent += self._on_error
        self.ib.connectedEvent += self._on_connected
        self._handlers_setup = True

    def _on_connected(self):
        """Handle successful connection event."""
        logger.info("IBKR connection established (clientId=%s)", self.client_id)
        self.connected = True

    def _on_disconnect(self):
        """Handle disconnection event."""
        logger.warning("Disconnected from IBKR")
        self.connected = False

    def _on_error(self, reqId, errorCode, errorString, contract):
        """Handle error events from IBKR."""
        # 326  = client id already in use
        # 502  = couldn't connect to TWS/Gateway; 504 = not connected
        # 1100 = connectivity lost; 1101/1102 = restored
        # 2119 = socket established but login failed
        # 2104/2106/2158 = market / historical / sec-def data farm OK (informational)
        # 162  = historical data pacing violation or no data; 354/10167 = no market data subscription
        if errorCode == 326:
            logger.error(
                "IBKR client id %s already in use — another process uses this component's id",
                self.client_id,
            )
            self.connected = False
        elif errorCode in [502, 504, 1100]:
            logger.warning(f"IBKR connection error (code {errorCode}): {errorString}")
            self.connected = False
        elif errorCode == 2119:
            logger.error(f"IBKR login failed (code {errorCode}): {errorString}")
            self.connected = False
        elif errorCode in [1101, 1102]:
            logger.info(f"IBKR connection restored (code {errorCode}): {errorString}")
            self.connected = True
        elif errorCode in [354, 10167, 10168]:
            logger.info(
                f"IBKR market data not subscribed (code {errorCode}): {errorString}"
            )
        elif errorCode >= 2000:
            logger.debug(f"IBKR server message (code {errorCode}): {errorString}")
        else:
            logger.warning(f"IBKR error (code {errorCode}): {errorString}")

    async def connect(self) -> bool:
        """Connect to IBKR with circuit breaker protection."""
        try:
            if ibkr_circuit_breaker:
                if ibkr_circuit_breaker.state.value == "open":
                    from datetime import datetime as _dt

                    if ibkr_circuit_breaker.last_failure_time:
                        elapsed = (
                            _dt.utcnow() - ibkr_circuit_breaker.last_failure_time
                        ).total_seconds()
                        if elapsed < ibkr_circuit_breaker.recovery_timeout:
                            logger.warning(
                                f"Circuit breaker OPEN — retry in {int(ibkr_circuit_breaker.recovery_timeout - elapsed)}s"
                            )
                            return False
                        ibkr_circuit_breaker.state = CircuitState.HALF_OPEN

                result = await self._connect_impl()

                if result:
                    ibkr_circuit_breaker.failure_count = 0
                    if ibkr_circuit_breaker.state.value == "half_open":
                        ibkr_circuit_breaker.success_count += 1
                        if ibkr_circuit_breaker.success_count >= 2:
                            ibkr_circuit_breaker.state = CircuitState.CLOSED
                else:
                    ibkr_circuit_breaker.failure_count += 1
                    from datetime import datetime as _dt

                    ibkr_circuit_breaker.last_failure_time = _dt.utcnow()
                    if (
                        ibkr_circuit_breaker.failure_count
                        >= ibkr_circuit_breaker.failure_threshold
                    ):
                        ibkr_circuit_breaker.state = CircuitState.OPEN
                        logger.warning(
                            f"Circuit breaker OPEN after {ibkr_circuit_breaker.failure_count} failures"
                        )
                return result
            return await self._connect_impl()
        except Exception as e:
            logger.error(f"Circuit breaker prevented connection: {e}")
            return False

    async def _connect_impl(self) -> bool:
        """Connect to IB Gateway / TWS (read-only unless settings.ibkr.readonly is False)."""
        if self.connected and self.ib.isConnected():
            return True

        self._setup_event_handlers()

        for attempt in range(self.max_retries):
            try:
                logger.info(
                    "Connecting to IBKR at %s:%s clientId=%s readonly=%s (attempt %d/%d)",
                    settings.ibkr.host,
                    settings.ibkr.port,
                    self.client_id,
                    settings.ibkr.readonly,
                    attempt + 1,
                    self.max_retries,
                )
                await self.ib.connectAsync(
                    host=settings.ibkr.host,
                    port=settings.ibkr.port,
                    clientId=self.client_id,
                    timeout=settings.ibkr.timeout,
                    readonly=settings.ibkr.readonly,
                )
                if self.ib.isConnected():
                    self.connected = True
                    self.connection_attempts = 0
                    # 3 = delayed (free); live needs a market data subscription
                    self.ib.reqMarketDataType(settings.ibkr.market_data_type)
                    for _ in range(10):  # account data streams in after connect
                        if self.ib.accountValues():
                            break
                        await asyncio.sleep(0.5)
                    else:
                        logger.warning(
                            "Account data not received within 5 s — queries may return empty results"
                        )
                    return True
                logger.warning(
                    "Connection call returned but connection not established"
                )
                self.connected = False

            except Exception as e:
                self.connection_attempts += 1
                logger.warning(
                    "Connection attempt %d failed: %s — is IB Gateway running and logged in, "
                    "API enabled, port %s correct, and client id %s free?",
                    attempt + 1,
                    e,
                    settings.ibkr.port,
                    self.client_id,
                )
                if attempt < self.max_retries - 1:
                    await asyncio.sleep(self.retry_delay)
                else:
                    logger.error("Failed to connect to IBKR after all retries")
                    return False

        return False

    async def connect_historical_only(
        self,
        host: Optional[str] = None,
        port: Optional[int] = None,
        timeout: Optional[float] = None,
    ) -> bool:
        """Open the API socket without ib_insync's startup sync: no positions, open
        orders, executions or account updates are requested. For jobs that only pull
        historical market data (e.g. the L5.6 ETF cross-check). No retries, no
        circuit breaker: the caller reports a refused connection and stops."""
        if self.connected and self.ib.isConnected():
            return True
        host = host or settings.ibkr.host
        port = int(port or settings.ibkr.port)
        try:
            await self.ib.client.connectAsync(
                host, port, self.client_id, timeout or settings.ibkr.timeout
            )
        except Exception as e:  # noqa: BLE001
            logger.warning(
                "Historical-only connection to %s:%s (clientId=%s) failed: %s",
                host,
                port,
                self.client_id,
                e,
            )
            self.ib.client.disconnect()
            return False
        self.connected = self.ib.isConnected()
        return self.connected

    async def ensure_connected(self) -> bool:
        """Ensure connection is active, reconnect if necessary."""
        if not self.connected or not self.ib.isConnected():
            logger.info(
                "Connection lost or not established, attempting to reconnect..."
            )
            self.connected = False
            return await self.connect()
        return True

    async def disconnect(self, force: bool = False):
        """Disconnect from IBKR (ignored for a shared client unless ``force``)."""
        if getattr(self, "_shared", False) and not force:
            logger.debug("disconnect() ignored on the shared %s client", self.component)
            return
        if self.ib.isConnected():
            try:
                self.ib.disconnect()
                logger.info("Disconnected from IBKR")
            except Exception as e:
                logger.error(f"Error disconnecting: {e}")
        self.connected = False

    # ------------------------------------------------------------------ account

    def _account(self, account_id: Optional[str]) -> str:
        if account_id:
            return account_id
        accounts = self.ib.managedAccounts()
        if accounts:
            return accounts[0]
        return os.getenv("IBKR_ACCOUNT_ID", "") or getattr(
            settings.ibkr, "account_id", ""
        )

    async def get_account_summary(
        self, account_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """Account summary (base currency values)."""
        if not await self.ensure_connected():
            raise ConnectionError("Not connected to IBKR")

        account = self._account(account_id)
        # BASE row per tag, else the base-currency row (core.ibkr_client
        # pick_base_account_values); adds "Currency"
        summary = pick_base_account_values(self.ib.accountValues(account))
        summary["AccountId"] = account or None
        return summary

    async def get_positions(
        self, account_id: Optional[str] = None
    ) -> list[Dict[str, Any]]:
        """Current positions with IB's mark, market value and unrealized PnL."""
        if not await self.ensure_connected():
            raise ConnectionError("Not connected to IBKR")

        result = []
        for item in self.ib.portfolio(self._account(account_id)):
            c = item.contract
            result.append(
                {
                    "account": item.account,
                    "contract": {
                        "conId": c.conId,
                        "symbol": c.symbol,
                        "localSymbol": c.localSymbol,
                        "secType": c.secType,
                        "currency": c.currency,
                        "exchange": c.exchange or c.primaryExchange,
                        "multiplier": c.multiplier or None,
                        "expiry": c.lastTradeDateOrContractMonth or None,
                        "strike": _num(c.strike) or None,
                        "right": c.right or None,
                        "lastTradeDateOrContractMonth": c.lastTradeDateOrContractMonth
                        or None,
                    },
                    "position": _num(item.position),
                    # IB averageCost includes the multiplier for futures and options
                    "avgCost": _num(item.averageCost),
                    "marketPrice": _num(item.marketPrice),
                    "marketValue": _num(item.marketValue),
                    "unrealizedPnL": _num(item.unrealizedPNL),
                    "realizedPnL": _num(item.realizedPNL),
                }
            )
        return result

    async def get_pnl(
        self, account_id: Optional[str] = None, wait_seconds: float = 5.0
    ) -> Dict[str, Any]:
        """Account P&L from IB's PnL subscription (``reqPnL``).

        IB reports ``dailyPnL`` (today), ``unrealizedPnL`` and ``realizedPnL`` (as
        defined by IB's account PnL). Values IB has not sent yet are None — never 0.
        The previous implementation derived realized PnL as NetLiquidation − cash −
        cost basis − unrealized, which is ~0 by construction.
        """
        if not await self.ensure_connected():
            raise ConnectionError("Not connected to IBKR")

        account = self._account(account_id)
        summary = await self.get_account_summary(account)
        pnl = self.ib.reqPnL(account)
        try:
            deadline = time.monotonic() + wait_seconds
            while time.monotonic() < deadline and _num(pnl.dailyPnL) is None:
                await asyncio.sleep(0.2)
            daily, unrealized, realized = (
                _num(pnl.dailyPnL),
                _num(pnl.unrealizedPnL),
                _num(pnl.realizedPnL),
            )
        finally:
            self.ib.cancelPnL(account)

        total = (
            None if unrealized is None or realized is None else unrealized + realized
        )
        return {
            "accountId": account or None,
            "netLiquidation": summary.get("NetLiquidation"),
            "totalCash": summary.get("TotalCashValue"),
            "dailyPnL": daily,
            "unrealizedPnL": unrealized,
            "realizedPnL": realized,
            "totalPnL": total,
            "timestamp": time.time(),
        }

    async def get_trades(
        self, account_id: Optional[str] = None
    ) -> list[Dict[str, Any]]:
        """Executions IB still holds (``reqExecutions``): the current trading day, or up
        to 7 days if enabled in Gateway settings. Full history comes from Flex."""
        if not await self.ensure_connected():
            raise ConnectionError("Not connected to IBKR")

        account = self._account(account_id)
        fills = await self.ib.reqExecutionsAsync(
            ExecutionFilter(acctCode=account or "")
        )
        result = []
        for fill in fills:
            if account and fill.execution.acctNumber != account:
                continue
            ex, c = fill.execution, fill.contract
            report = fill.commissionReport
            result.append(
                {
                    "account": ex.acctNumber,
                    "contract": {
                        "conId": c.conId,
                        "symbol": c.symbol,
                        "localSymbol": c.localSymbol,
                        "secType": c.secType,
                        "currency": c.currency,
                    },
                    "execution": {
                        "execId": ex.execId,
                        "time": ex.time.isoformat() if ex.time else None,
                        "side": ex.side,
                        "shares": _num(ex.shares),
                        "price": _num(ex.price),
                        "cumQty": _num(ex.cumQty),
                        "avgPrice": _num(ex.avgPrice),
                    },
                    "commission": _num(report.commission) if report else None,
                    "realizedPnL": _num(report.realizedPNL) if report else None,
                }
            )
        return result

    # ---------------------------------------------------------------- contracts

    def _create_contract(
        self,
        symbol: str,
        sec_type: str = "STK",
        exchange: str = "SMART",
        currency: str = "USD",
        expiry: Optional[str] = None,
        strike: Optional[float] = None,
        opt_type: Optional[str] = None,
        multiplier: Optional[str] = None,
    ) -> Contract:
        """Build an IB contract. Unsupported types or missing option terms raise
        ValueError (they used to fall back to a Stock silently)."""
        currency = currency or "USD"
        sec_type = (sec_type or "").upper()
        if sec_type == "STK":
            return Stock(symbol, exchange or "SMART", currency)
        if sec_type == "CASH":
            # symbol is the full pair, e.g. "EURUSD"
            return Forex(symbol, exchange or "IDEALPRO")
        if sec_type == "IND":
            return Index(symbol, exchange or "CBOE", currency)
        if sec_type == "FUT":
            if expiry:
                return Future(symbol, expiry, exchange or "CME", currency=currency)
            return ContFuture(symbol, exchange or "CME", currency=currency)
        if sec_type in ("OPT", "FOP"):
            if not (expiry and strike and opt_type):
                raise ValueError(
                    f"{sec_type} {symbol}: expiry, strike and opt_type (C/P) are required"
                )
            right = opt_type.upper()[0]
            if sec_type == "OPT":
                return Option(
                    symbol,
                    expiry,
                    float(strike),
                    right,
                    exchange or "SMART",
                    multiplier or "",
                    currency,
                )
            return FuturesOption(
                symbol,
                expiry,
                float(strike),
                right,
                exchange or "CME",
                multiplier or "",
                currency,
            )
        raise ValueError(f"Unsupported sec_type {sec_type!r} for {symbol}")

    # ---------------------------------------------------------- historical data

    async def get_historical_data(
        self,
        symbol: str,
        sec_type: str = "STK",
        exchange: str = "SMART",
        currency: str = "USD",
        duration: str = "1 Y",
        interval: str = "1 day",
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
        outside_rth: bool = False,
        expiry: Optional[str] = None,
        what_to_show: Optional[str] = None,
    ) -> pd.DataFrame:
        """Fetch historical OHLCV bars.

        With ``start_date`` the request duration is derived from [start_date,
        end_date] (end defaults to now) instead of the fixed ``duration``. Intraday
        bar dates are UTC; daily bars are exchange dates. IB paces historical
        requests (error 162) — callers looping over many symbols must space them.

        Returns: DataFrame with columns date, open, high, low, close, volume.
        """
        if not await self.ensure_connected():
            raise ConnectionError("Not connected to IBKR")

        if start_date is not None:
            duration = duration_for_range(start_date, end_date or datetime.now())
        if not _DURATION_RE.match(duration):
            raise ValueError(f"Invalid duration {duration!r}: expected '<n> S|D|W|M|Y'")
        if interval not in HISTORICAL_INTERVALS:
            raise ValueError(
                f"Invalid interval {interval!r}. Valid: {HISTORICAL_INTERVALS}"
            )

        contract = self._create_contract(
            symbol, sec_type, exchange, currency, expiry=expiry
        )
        if what_to_show is None:
            what_to_show = "MIDPOINT" if sec_type == "CASH" else "TRADES"

        try:
            bars = await self.ib.reqHistoricalDataAsync(
                contract=contract,
                endDateTime=end_date.strftime("%Y%m%d %H:%M:%S") if end_date else "",
                durationStr=duration,
                barSizeSetting=interval,
                whatToShow=what_to_show,
                useRTH=not outside_rth,
                formatDate=2,  # intraday bars as UTC datetimes
            )
        except Exception as e:
            logger.error(f"Error fetching historical data for {symbol}: {e}")
            raise

        if not bars:
            logger.warning(f"No historical data returned for {symbol}")
            return pd.DataFrame(
                columns=["date", "open", "high", "low", "close", "volume"]
            )

        df = pd.DataFrame(
            [
                {
                    "date": bar.date,
                    "open": bar.open,
                    "high": bar.high,
                    "low": bar.low,
                    "close": bar.close,
                    "volume": bar.volume,
                }
                for bar in bars
            ]
        )
        dates = pd.to_datetime(df["date"], utc=True).dt.tz_localize(None)
        if start_date is not None:
            df = df[dates >= pd.Timestamp(start_date)]
        logger.info(f"Fetched {len(df)} bars for {symbol} ({sec_type})")
        return df.reset_index(drop=True)

    async def get_realtime_bars(
        self,
        symbol: str,
        sec_type: str = "STK",
        exchange: str = "SMART",
        currency: str = "USD",
        duration: str = "5 D",
        interval: str = "1 min",
    ) -> pd.DataFrame:
        """Most recent bars (a one-shot historical request; no streaming subscription
        is left open)."""
        return await self.get_historical_data(
            symbol,
            sec_type,
            exchange,
            currency,
            duration=duration,
            interval=interval,
            outside_rth=True,
        )

    async def get_quote(
        self,
        symbol: str,
        sec_type: str = "STK",
        exchange: str = "SMART",
        currency: str = "USD",
        wait_seconds: float = 3.0,
        **contract_terms: Any,
    ) -> Dict[str, Any]:
        """Current quote (delayed unless a live subscription exists — see
        settings.ibkr.market_data_type). The subscription is always cancelled."""
        if not await self.ensure_connected():
            raise ConnectionError("Not connected to IBKR")

        contract = self._create_contract(
            symbol, sec_type, exchange, currency, **contract_terms
        )
        ticker = self.ib.reqMktData(contract, "", False, False)
        try:
            deadline = time.monotonic() + wait_seconds
            while time.monotonic() < deadline:
                if any(
                    _num(x) is not None
                    for x in (ticker.bid, ticker.ask, ticker.last, ticker.close)
                ):
                    break
                await asyncio.sleep(0.1)
            return {
                "symbol": symbol,
                "bid": _num(ticker.bid),
                "ask": _num(ticker.ask),
                "last": _num(ticker.last),
                "bid_size": _num(ticker.bidSize),
                "ask_size": _num(ticker.askSize),
                "last_size": _num(ticker.lastSize),
                "volume": _num(ticker.volume),
                "close": _num(ticker.close),
                "high": _num(ticker.high),
                "low": _num(ticker.low),
                "market_data_type": getattr(ticker, "marketDataType", None),
                "timestamp": datetime.now().isoformat(),
            }
        finally:
            self.ib.cancelMktData(contract)

    async def search_symbols(
        self, symbol: str, exchange: str = "SMART"
    ) -> List[Dict[str, Any]]:
        """Search IB's symbol database."""
        if not await self.ensure_connected():
            raise ConnectionError("Not connected to IBKR")
        try:
            descriptions = await self.ib.reqMatchingSymbolsAsync(symbol)
        except Exception as e:
            logger.error(f"Error searching symbols for {symbol}: {e}")
            return []
        return [
            {
                "symbol": d.contract.symbol,
                "sec_type": d.contract.secType,
                "exchange": d.contract.primaryExchange,
                "currency": d.contract.currency,
                "derivative_sec_types": list(d.derivativeSecTypes or []),
                "contract_id": d.contract.conId,
            }
            for d in descriptions or []
        ]

    async def get_contract_details(
        self,
        symbol: str,
        exchange: str = "SMART",
        currency: str = "USD",
        sec_type: str = "STK",
        **contract_terms: Any,
    ) -> List[Dict[str, Any]]:
        """Contract details for any supported sec_type (was hard-wired to stocks)."""
        if not await self.ensure_connected():
            raise ConnectionError("Not connected to IBKR")

        contract = self._create_contract(
            symbol, sec_type, exchange, currency, **contract_terms
        )
        try:
            details = await self.ib.reqContractDetailsAsync(contract)
        except Exception as e:
            logger.error(f"Error getting contract details for {symbol}: {e}")
            return []
        return [
            {
                "contract_id": d.contract.conId,
                "symbol": d.contract.symbol,
                "local_symbol": d.contract.localSymbol,
                "sec_type": d.contract.secType,
                "exchange": d.contract.exchange,
                "primary_exchange": d.contract.primaryExchange,
                "currency": d.contract.currency,
                "strike": _num(d.contract.strike) or None,
                "expiry": d.contract.lastTradeDateOrContractMonth or None,
                "right": d.contract.right or None,
                "multiplier": d.contract.multiplier or None,
                "market_name": d.marketName,
                "min_tick": _num(d.minTick),
                "order_types": d.orderTypes,
                "valid_exchanges": d.validExchanges,
                "long_name": d.longName,
                "industry": d.industry,
                "category": d.category,
                "subcategory": d.subcategory,
            }
            for d in details
        ]

    async def get_options_chain(
        self,
        underlying_symbol: str,
        exchange: str = "SMART",
        currency: str = "USD",
        underlying_sec_type: str = "STK",
    ) -> Dict[str, Any]:
        """Expirations and strikes for options on a stock / ETF / index (sec-def params)."""
        if not await self.ensure_connected():
            raise ConnectionError("Not connected to IBKR")

        details = await self.get_contract_details(
            underlying_symbol, exchange, currency, sec_type=underlying_sec_type
        )
        if not details:
            logger.warning(f"No contract details found for {underlying_symbol}")
            return {}
        try:
            chains = await self.ib.reqSecDefOptParamsAsync(
                underlyingSymbol=underlying_symbol,
                futFopExchange="",
                underlyingSecType=underlying_sec_type,
                underlyingConId=details[0]["contract_id"],
            )
        except Exception as e:
            logger.error(f"Error getting options chain for {underlying_symbol}: {e}")
            return {}
        if not chains:
            logger.warning(f"No options chain found for {underlying_symbol}")
            return {}
        return {
            "underlying": underlying_symbol,
            "exchanges": [c.exchange for c in chains],
            "expirations": sorted({e for c in chains for e in c.expirations}),
            "strikes": sorted({float(s) for c in chains for s in c.strikes}),
            "chains": [
                {
                    "exchange": c.exchange,
                    "expirations": sorted(c.expirations),
                    "strikes": sorted(float(s) for s in c.strikes),
                    "underlying_con_id": c.underlyingConId,
                    "trading_class": c.tradingClass,
                    "multiplier": c.multiplier,
                }
                for c in chains
            ],
        }

    async def get_futures_chain(
        self, symbol: str, exchange: str = "CME", currency: str = "USD"
    ) -> Dict[str, Any]:
        """Listed contract months of a future (e.g. "ES", "CL" on NYMEX)."""
        if not await self.ensure_connected():
            raise ConnectionError("Not connected to IBKR")
        try:
            details = await self.ib.reqContractDetailsAsync(
                Future(symbol, exchange=exchange, currency=currency)
            )
        except Exception as e:
            logger.error(f"Error getting futures chain for {symbol}: {e}")
            return {}
        contracts = [
            {
                "contract_id": d.contract.conId,
                "symbol": d.contract.symbol,
                "local_symbol": d.contract.localSymbol,
                "exchange": d.contract.exchange,
                "expiry": d.contract.lastTradeDateOrContractMonth,
                "multiplier": d.contract.multiplier,
                "long_name": d.longName,
            }
            for d in details
            if d.contract.lastTradeDateOrContractMonth
        ]
        return {
            "symbol": symbol,
            "exchange": exchange,
            "currency": currency,
            "expirations": sorted({c["expiry"] for c in contracts}),
            "contracts": sorted(contracts, key=lambda c: c["expiry"]),
        }

    # --------------------------------------------------------------------- news

    async def get_news_articles(
        self,
        symbol: str,
        sec_type: str = "STK",
        exchange: str = "SMART",
        currency: str = "USD",
        provider_code: str = "IBKR",
        max_articles: int = 10,
    ) -> List[Dict[str, Any]]:
        """Recent headlines for a contract (``reqHistoricalNews``).

        ``provider_code``: one code, several joined by "+", or "ALL" (also the legacy
        default "IBKR") for every provider the account is entitled to (``reqNewsProviders``). Free providers
        are typically BRFG / BRFUPDN / DJNL; others need subscriptions.
        Returns dicts: id, title, source, timestamp (datetime), summary, url.
        """
        if not await self.ensure_connected():
            raise ConnectionError("Not connected to IBKR")

        contract = self._create_contract(symbol, sec_type, exchange, currency)
        try:
            qualified = await self.ib.qualifyContractsAsync(contract)
            if not qualified or not qualified[0].conId:
                logger.warning(f"Could not qualify {symbol} ({sec_type}) for news")
                return []
            providers = await self.ib.reqNewsProvidersAsync()
            entitled = [p.code for p in providers or []]
            if provider_code.upper() in ("ALL", "IBKR"):  # "IBKR" = legacy default
                codes = entitled
            else:
                codes = [c for c in provider_code.split("+") if c in entitled]
            if not codes:
                logger.warning(
                    f"No entitled news provider among {provider_code!r} (entitled: {entitled})"
                )
                return []
            news = await self.ib.reqHistoricalNewsAsync(
                qualified[0].conId, "+".join(codes), "", "", max_articles
            )
        except Exception as e:
            logger.error(f"Error fetching news for {symbol}: {e}")
            raise

        articles = [
            {
                "id": n.articleId,
                "title": n.headline,
                "source": n.providerCode,
                "timestamp": n.time,
                "summary": "",
                "url": "",
            }
            for n in news or []
        ]
        logger.info(f"Fetched {len(articles)} news articles for {symbol}")
        return articles

    async def get_news_for_contract(
        self,
        symbol: str,
        sec_type: str = "STK",
        exchange: str = "SMART",
        currency: str = "USD",
    ) -> pd.DataFrame:
        """Headlines as a DataFrame: date, title, source, url."""
        articles = await self.get_news_articles(
            symbol=symbol, sec_type=sec_type, exchange=exchange, currency=currency
        )
        if not articles:
            return pd.DataFrame(columns=["date", "title", "source", "url"])
        df = pd.DataFrame(articles)
        df["date"] = pd.to_datetime(df["timestamp"], errors="coerce")
        return df[["date", "title", "source", "url"]]

    async def get_market_bulletins(
        self, all_messages: bool = True, wait_seconds: float = 2.0
    ) -> List[Dict[str, Any]]:
        """IB news bulletins (exchange notices, halts). Subscribes, waits, reads,
        cancels — ib_insync has no async bulletin request."""
        if not await self.ensure_connected():
            raise ConnectionError("Not connected to IBKR")

        self.ib.reqNewsBulletins(all_messages)
        try:
            await asyncio.sleep(wait_seconds)
            bulletins = list(self.ib.newsBulletins())
        finally:
            self.ib.cancelNewsBulletins()
        result = [
            {
                "msg_id": b.msgId,
                "msg_type": b.msgType,
                "message": b.message,
                "exchange": b.origExchange,
            }
            for b in bulletins
        ]
        logger.info(f"Fetched {len(result)} market bulletins")
        return result

    def __del__(self):
        """Close the socket synchronously (no event loop needed)."""
        try:
            if self.ib.isConnected():
                self.ib.disconnect()
        except Exception:
            pass


# ============== News Provider Constants ==============

# Common news provider codes; the account's entitled list comes from reqNewsProviders.
NEWS_PROVIDERS = {
    "BRFG": "Briefing.com General Market Columns (free)",
    "BRFUPDN": "Briefing.com Analyst Actions (free)",
    "DJNL": "Dow Jones Newsletters (free)",
    "DJ-N": "Dow Jones News Service",
    "DJ-RT": "Dow Jones Trader News",
    "BZ": "Benzinga Pro",
    "FLY": "Fly on the Wall",
    "MT": "Midnight Trader",
    "IBKR": "All providers the account is entitled to (legacy default)",
}
