"""API route handlers."""
import io
import logging
import os
from datetime import date, datetime, timedelta
from typing import List, Optional

import numpy as np
from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from fastapi.responses import StreamingResponse
from sqlalchemy import desc
from sqlalchemy.orm import Session

from core.account_performance import account_performance, default_account
from core.config import FlexQueryDefinition, settings
from core.data_processor import DataProcessor
from core.database import get_db
from core.db_utils import import_all_flex_data
from core.flex_fetch import BLOCKED, BUSY, MANUAL, NOT_CONFIGURED
from core.flex_fetch import SUCCESS as FETCH_SUCCESS
from core.flex_fetch import run_fetch
from core.flex_importer import import_flex_query_result
from core.flex_query_client import FlexQueryError
from core.fx import FxTable, account_base_currency
from core.ibkr_client import IBKRClient
from core.instruments import instruments_by_conid, position_values
from core.live_snapshots import choose_account_summary, latest_live_snapshot
from core.models import AccountSnapshot, PnLHistory, Trade
from core.positions import latest_positions
from core.provenance import (
    Provenance,
    eod_provenance,
    et_instant,
    for_source,
    hkt_display,
    utc_instant,
)
from core.returns import daily_twr, load_nav_and_flows, portfolio_metrics, twr_index
from core.strategy_tags import effective_strategy
from dashboard.backend.api.schemas import (
    AccountSummaryResponse,
    PerformanceMetricResponse,
    PnLResponse,
    PnLTimeSeriesPoint,
    PositionResponse,
    TradeResponse,
    TradeStrategyResponse,
    TradeStrategyUpdate,
)
from dashboard.backend.auth import (
    get_current_user_or_api_key,
    get_user_accounts,
    get_user_primary_account,
)
from dashboard.backend.cache import cache_manager
from dashboard.backend.data_fetcher import DataFetcher
from dashboard.backend.export import (
    export_combined_report,
    export_performance_excel,
    export_pnl_excel,
    export_trades_excel,
    get_export_filename,
)
from dashboard.backend.tags import clear_strategy, set_strategy, source_of

logger = logging.getLogger(__name__)

router = APIRouter()

data_processor = DataProcessor()


def model_to_dict(model_instance, exclude_fields: Optional[List[str]] = None):
    """Convert SQLAlchemy model to dict."""
    exclude_fields = exclude_fields or []
    result = {}
    for c in model_instance.__table__.columns:
        if c.name not in exclude_fields:
            value = getattr(model_instance, c.name)
            # Convert None to None (keep as is for Optional fields)
            result[c.name] = value
    return result


def _finite_or_none(value) -> Optional[float]:
    """JSON-safe metric: None for NaN/inf/None."""
    try:
        value = float(value)
    except (TypeError, ValueError):
        return None
    return value if np.isfinite(value) else None


def _fx_method(base: str, target: str) -> str:
    return "" if base == target else f"; fx={base}->{target} at each date's Flex rate"


def _set_provenance(response: Response, prov: Provenance) -> dict:
    """Attach provenance headers; returns the dict for a `provenance` body field."""
    response.headers.update(prov.headers())
    return prov.to_dict()


def _currency_context(db: Session, account_id: Optional[str], ccy: Optional[str]):
    """(FxTable, base currency, display currency); 400 if no rates for the pair."""
    base = account_base_currency(db, account_id)
    target = (ccy or base).upper()
    fx = FxTable.from_db(db)
    if target != base and fx.rate(base, target, datetime.utcnow()) is None:
        raise HTTPException(
            status_code=400, detail=f"No FX rates available for {base} -> {target}"
        )
    return fx, base, target


@router.get("/account/summary", response_model=AccountSummaryResponse)
async def get_account_summary(
    response: Response,
    account_id: Optional[str] = Query(None, description="Account ID"),
    current_user: Optional = Depends(get_current_user_or_api_key),
    ccy: Optional[str] = Query(
        None, description="Display currency, e.g. HKD or USD (default: account base)"
    ),
    db: Session = Depends(get_db),
):
    """Get latest account summary."""
    try:
        # If user is authenticated, filter by their accounts
        if current_user:
            user_accounts = get_user_accounts(current_user, db)
            user_account_ids = [acc.account_id for acc in user_accounts]

            if account_id:
                # Verify user has access to this account
                if account_id not in user_account_ids:
                    raise HTTPException(
                        status_code=status.HTTP_403_FORBIDDEN,
                        detail="Access denied to this account",
                    )
            else:
                # Use primary account or first account
                primary = get_user_primary_account(current_user, db)
                account_id = (
                    primary.account_id
                    if primary
                    else (user_account_ids[0] if user_account_ids else None)
                )

        # End-of-day close (Flex) vs today's live TWS reading: show the live one only
        # once it is newer than the last close, labelled as provisional.
        query = db.query(AccountSnapshot).order_by(desc(AccountSnapshot.timestamp))
        if account_id:
            query = query.filter(AccountSnapshot.account_id == account_id)
        eod = query.first()
        live = latest_live_snapshot(db, account_id or (eod.account_id if eod else None))

        summary = choose_account_summary(eod, live)
        if not summary:
            raise HTTPException(status_code=404, detail="No account snapshot found")

        # Both Flex and TWS account values are in the account's base currency
        fx, base, target = _currency_context(db, summary["account_id"], ccy)
        for key in (
            "total_cash_value",
            "net_liquidation",
            "buying_power",
            "gross_position_value",
            "available_funds",
            "excess_liquidity",
            "equity",
        ):
            summary[key] = fx.convert(summary[key], base, target, summary["timestamp"])
        summary["currency"] = target
        method = (
            "flex_equity_summary"
            if summary["source"] == "flex"
            else "tws_account_values (BASE rows)"
        ) + _fx_method(base, target)
        summary["provenance"] = _set_provenance(
            response,
            for_source(summary["source"], summary["timestamp"], target, method),
        )

        return AccountSummaryResponse(**summary)

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching account summary: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/positions", response_model=List[PositionResponse])
async def get_positions(
    response: Response,
    account_id: Optional[str] = Query(None, description="Account ID"),
    as_of: Optional[date] = Query(
        None,
        description="Holdings from the latest Flex statement on or before this date",
    ),
    ccy: Optional[str] = Query(
        None, description="Display currency, e.g. HKD or USD (default: account base)"
    ),
    db: Session = Depends(get_db),
):
    """Holdings from one position batch (core.positions): the newest by default
    (today's TWS batch once newer than the last Flex statement, labelled
    provisional), or the Flex statement on or before ``as_of``."""
    try:
        snapshot, snapshot_source, result = latest_positions(db, account_id, as_of)
        if snapshot is not None:
            snapshot_source = snapshot_source or "flex"

        fx, base, target = _currency_context(db, account_id, ccy)
        instruments = instruments_by_conid(db, [p.conid for p in result])
        # Underlying prices for option exposure: from held positions in the underlying
        held_price = {
            p.symbol: p.market_price
            for p in result
            if p.market_price and (p.sec_type or "STK").upper() in ("STK", "ETF")
        }
        out = []
        for p in result:
            row = model_to_dict(p)
            local = p.currency or base
            inst = instruments.get(p.conid) if p.conid else None
            category = (inst.asset_category if inst else None) or p.sec_type
            underlying = inst.underlying_symbol if inst else None
            values = position_values(
                p.quantity,
                p.market_price,
                category,
                multiplier=p.multiplier or (inst.multiplier if inst else None),
                unrealized_pnl=p.unrealized_pnl,
                underlying_price=held_price.get(underlying) if underlying else None,
            )
            row.update(
                snapshot_source=snapshot_source,
                snapshot_taken_at=snapshot.taken_at,
                multiplier=values["multiplier"],
                asset_category=category,
                underlying_symbol=underlying,
                strike=inst.strike if inst else None,
                expiry=inst.expiry if inst else None,
                put_call=inst.put_call if inst else None,
                nav_value=values["nav_value"],
                exposure=values["exposure"],
                value_currency=target,
            )
            for key in ("market_value", "unrealized_pnl", "nav_value", "exposure"):
                row[f"{key}_converted"] = fx.convert(
                    row[key], local, target, p.timestamp
                )
            out.append(PositionResponse(**row))
        _set_provenance(
            response,
            for_source(
                snapshot_source,
                snapshot.taken_at if snapshot else None,
                target,
                "position_batch; value=qty*price*multiplier" + _fx_method(base, target),
            ),
        )
        return out

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching positions: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/pnl", response_model=List[PnLResponse])
async def get_pnl(
    response: Response,
    account_id: Optional[str] = Query(None, description="Account ID"),
    start_date: Optional[datetime] = Query(None, description="Start date"),
    end_date: Optional[datetime] = Query(None, description="End date"),
    limit: int = Query(100, description="Maximum number of records"),
    ccy: Optional[str] = Query(
        None, description="Display currency, e.g. HKD or USD (default: account base)"
    ),
    db: Session = Depends(get_db),
):
    """Get PnL history."""
    try:
        logger.info(
            "Handling /pnl request",
            extra={
                "account_id": account_id,
                "start_date": start_date.isoformat() if start_date else None,
                "end_date": end_date.isoformat() if end_date else None,
                "limit": limit,
            },
        )

        query = db.query(PnLHistory).order_by(desc(PnLHistory.date))

        if account_id:
            query = query.filter(PnLHistory.account_id == account_id)
        if start_date:
            query = query.filter(PnLHistory.date >= start_date)
        if end_date:
            query = query.filter(PnLHistory.date <= end_date)

        pnl_records = query.limit(limit).all()

        logger.info(
            "Fetched PnL records",
            extra={
                "record_count": len(pnl_records),
                "first_date": pnl_records[0].date.isoformat() if pnl_records else None,
                "last_date": pnl_records[-1].date.isoformat() if pnl_records else None,
            },
        )

        # pnl_history is in the account's base currency; convert at each row's date
        fx, base, target = _currency_context(db, account_id, ccy)
        rows = []
        for p in pnl_records:
            row = model_to_dict(p)
            for key in (
                "realized_pnl",
                "unrealized_pnl",
                "total_pnl",
                "net_liquidation",
                "total_cash",
            ):
                row[key] = fx.convert(row[key], base, target, p.date)
            row["currency"] = target
            rows.append(PnLResponse(**row))

        if not rows:
            logger.warning("No PnL records found for query")
        latest_day = max((p.date for p in pnl_records), default=None)
        _set_provenance(
            response,
            eod_provenance(
                latest_day, "flex", target, "flex_eod_nav" + _fx_method(base, target)
            ),
        )
        return rows

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching PnL: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/pnl/history", response_model=List[PnLTimeSeriesPoint])
async def get_pnl_history(
    response: Response,
    account_id: Optional[str] = Query(None, description="Account ID"),
    start_date: Optional[datetime] = Query(None, description="Start date"),
    end_date: Optional[datetime] = Query(None, description="End date"),
    freq: str = Query(
        "raw",
        description='Aggregation frequency: "raw" for all snapshots, "D" for one point per day (last snapshot)',
    ),
):
    """
    Get cleaned PnL/equity time series for charts.

    This endpoint wraps `DataProcessor.get_pnl_time_series` and returns a
    normalized time series that the frontend can consume directly.
    """
    try:
        if not account_id:
            # Fallback: try to infer latest account_id from snapshots
            with next(get_db()) as db:
                latest_snapshot = (
                    db.query(AccountSnapshot)
                    .order_by(desc(AccountSnapshot.timestamp))
                    .first()
                )
                if latest_snapshot:
                    account_id = latest_snapshot.account_id

        if not account_id:
            raise HTTPException(
                status_code=400,
                detail="account_id is required and could not be inferred from data",
            )

        series = data_processor.get_pnl_time_series(
            account_id=account_id,
            start_date=start_date,
            end_date=end_date,
            freq=freq,
        )

        # Convert dicts to PnLTimeSeriesPoint models
        result: List[PnLTimeSeriesPoint] = []
        for point in series:
            result.append(
                PnLTimeSeriesPoint(
                    timestamp=datetime.fromisoformat(point["timestamp"]),
                    realized_pnl=point["realized_pnl"],
                    unrealized_pnl=point["unrealized_pnl"],
                    total_pnl=point["total_pnl"],
                    net_liquidation=point.get("net_liquidation"),
                    total_cash=point.get("total_cash"),
                )
            )

        with next(get_db()) as db:
            base = account_base_currency(db, account_id)
        _set_provenance(
            response,
            eod_provenance(
                result[-1].timestamp if result else None,
                "flex",
                base,
                "flex_eod_nav",
            ),
        )
        return result

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching PnL history: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/performance", response_model=List[PerformanceMetricResponse])
async def get_performance(
    response: Response,
    account_id: Optional[str] = Query(None, description="Account ID"),
    start_date: Optional[datetime] = Query(None, description="Start date"),
    end_date: Optional[datetime] = Query(None, description="End date"),
    limit: int = Query(100, description="Maximum number of records"),
    ccy: Optional[str] = Query(
        None, description="Display currency, e.g. HKD or USD (default: account base)"
    ),
    db: Session = Depends(get_db),
):
    """Daily performance, newest first, computed on read from the Flex EOD NAV.

    TWR net of deposits/withdrawals and ratios over the window up to each day
    (core.account_performance, cached until the NAV/flows/trades change). Never
    empty when the account has two or more NAV days.
    """
    try:
        account_id = account_id or default_account(db)
        if not account_id:
            return []
        fx, base, target = _currency_context(db, account_id, ccy)
        rows = account_performance(
            db,
            account_id,
            start_date,
            end_date,
            currency=target if target != base else None,
        )
        newest = list(reversed(rows))[: max(limit, 0)]

        _set_provenance(
            response,
            eod_provenance(
                rows[-1]["date"] if rows else None,
                "flex",
                target,
                "twr_on_read_from_flex_eod_nav" + _fx_method(base, target),
            ),
        )
        return [
            PerformanceMetricResponse(account_id=account_id, **row) for row in newest
        ]

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error computing performance metrics: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/trades", response_model=List[TradeResponse])
async def get_trades(
    response: Response,
    account_id: Optional[str] = Query(None, description="Account ID"),
    symbol: Optional[str] = Query(None, description="Symbol filter"),
    start_date: Optional[datetime] = Query(None, description="Start date"),
    end_date: Optional[datetime] = Query(None, description="End date"),
    limit: int = Query(100, description="Maximum number of records"),
    ccy: Optional[str] = Query(
        None, description="Display currency, e.g. HKD or USD (default: account base)"
    ),
    db: Session = Depends(get_db),
):
    """Get trade history."""
    try:
        query = db.query(Trade).order_by(desc(Trade.exec_time))

        if account_id:
            query = query.filter(Trade.account_id == account_id)
        if symbol:
            query = query.filter(Trade.symbol == symbol)
        if start_date:
            query = query.filter(Trade.exec_time >= start_date)
        if end_date:
            query = query.filter(Trade.exec_time <= end_date)

        trades = query.limit(limit).all()

        fx, base, target = _currency_context(db, account_id, ccy)
        out = []
        for tr in trades:
            row = model_to_dict(tr)
            row["value_currency"] = target
            row["strategy_id"] = effective_strategy(tr.strategy_id)
            row["strategy_source"] = source_of(tr)
            if tr.realized_pnl_base is not None:
                row["realized_pnl_converted"] = fx.convert(
                    tr.realized_pnl_base, tr.base_currency or base, target, tr.exec_time
                )
            else:
                row["realized_pnl_converted"] = fx.convert(
                    tr.realized_pnl, tr.currency or base, target, tr.exec_time
                )
            out.append(TradeResponse(**row))
        latest = max((tr.exec_time for tr in trades), default=None)
        response.headers.update(
            Provenance(
                as_of=et_instant(latest),
                as_of_kind="instant",
                source="flex",
                currency=target,
                method="flex_trades; prices in trade currency; exec_time=US/Eastern"
                + _fx_method(base, target),
                label=f"trades to {latest:%Y-%m-%d} (Flex)" if latest else "no data",
            ).headers()
        )
        return out

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching trades: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.patch("/trades/{trade_id}/strategy", response_model=TradeStrategyResponse)
async def update_trade_strategy(
    trade_id: int, body: TradeStrategyUpdate, db: Session = Depends(get_db)
):
    """Tag one trade by hand (blank drops the tag). An explicit edit overrides the order's tag."""
    trade = db.get(Trade, trade_id)
    if trade is None:
        raise HTTPException(status_code=404, detail="Trade not found")
    try:
        if (body.strategy_id or "").strip():
            set_strategy([trade], body.strategy_id, force=True)
        else:
            clear_strategy([trade])
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
    db.commit()
    return TradeStrategyResponse(
        id=trade.id,
        strategy_id=effective_strategy(trade.strategy_id),
        strategy_source=source_of(trade),
    )


@router.post("/fetch-data")
async def fetch_data_now(
    account_id: Optional[str] = Query(None, description="Account ID to fetch data for"),
    store_pnl: bool = Query(
        False,
        description="If True, store PnL records in database. If False, fetch but don't store (for display only)",
    ),
):
    """Manually trigger data fetch from IBKR. By default, fetches fresh data but doesn't store PnL records."""
    try:
        if not account_id:
            account_id = (
                os.getenv("IBKR_ACCOUNT_ID", "")
                or getattr(settings.ibkr, "account_id", "")
                or None
            )
        logger.info(
            f"Manual data fetch triggered for account: {account_id} (store_pnl={store_pnl})"
        )

        # Create IBKR client and data fetcher
        ibkr_client = IBKRClient.shared("dashboard")
        data_fetcher = DataFetcher(ibkr_client)

        # Connect to IBKR
        if not await ibkr_client.connect():
            import socket

            # Check if port is accessible
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(1)
            port_check = sock.connect_ex((settings.ibkr.host, settings.ibkr.port))
            sock.close()

            if port_check != 0:
                detail = (
                    f"Failed to connect to IBKR TWS/Gateway on {settings.ibkr.host}:{settings.ibkr.port}. "
                    f"Port is not accessible.\n\n"
                    f"Troubleshooting steps:\n"
                    f"1. Make sure TWS/Gateway is running and you're logged in\n"
                    f"2. Enable API in TWS/Gateway: Configure → API → Settings\n"
                    f"3. Enable 'Enable ActiveX and Socket Clients'\n"
                    f"4. Set Socket port to {settings.ibkr.port} (7497 for paper, 7496 for live)\n"
                    f"5. Add '127.0.0.1' to 'Trusted IPs'\n"
                    f"6. Restart TWS/Gateway after changing settings\n"
                    f"7. Run 'python scripts/test_ibkr_connection.py' for detailed diagnostics"
                )
            else:
                detail = (
                    f"Failed to connect to IBKR TWS/Gateway on {settings.ibkr.host}:{settings.ibkr.port}. "
                    f"Port is open but connection was refused.\n\n"
                    f"Possible issues:\n"
                    f"1. API might not be enabled in TWS/Gateway\n"
                    f"2. '127.0.0.1' might not be in Trusted IPs\n"
                    f"3. TWS/Gateway needs to be restarted after enabling API\n"
                    f"4. Run 'python scripts/test_ibkr_connection.py' for detailed diagnostics"
                )

            raise HTTPException(status_code=503, detail=detail)

        # Fetch all data (don't store PnL by default)
        result = await data_fetcher.fetch_all(account_id, store_pnl=store_pnl)

        # Disconnect
        await ibkr_client.disconnect()

        message = (
            "Data fetched successfully"
            if not store_pnl
            else "Data fetched and stored successfully"
        )
        return {
            "status": "success",
            "message": message,
            "account_id": result["account_id"],
            "positions_count": len(result["positions"]),
            "trades_count": len(result["trades"]),
            "pnl_fetched": True,
            "pnl_stored": store_pnl,
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching data from IBKR: {e}")
        raise HTTPException(status_code=500, detail=f"Error fetching data: {str(e)}")


# =============================================================================
# Flex Query Endpoints
# =============================================================================


@router.get("/flex-query/status")
async def get_flex_query_status():
    """Check if Flex Query is configured and ready to use."""
    is_configured = settings.flex_query.is_configured
    queries = settings.flex_query.get_all_queries()

    return {
        "configured": is_configured,
        "has_token": bool(settings.flex_query.token),
        "query_count": len(queries),
        "queries": [
            {
                "id": q.id,
                "name": q.name,
                "type": q.type,
                "description": q.description,
            }
            for q in queries
        ],
        "message": (
            f"Flex Query is configured with {len(queries)} report(s)"
            if is_configured
            else "Flex Query not configured. Please set token and queries in config/app_config.yaml"
        ),
    }


def _fetch_summary(run) -> dict:
    """The fetch-policy part of a Flex endpoint response (core.flex_fetch)."""
    return {
        "status": run.status,
        "message": run.message,
        "error_code": run.error_code,
        "blocked_until": utc_instant(run.blocked_until),
        "retry_after": utc_instant(run.retry_after),
    }


def _raise_if_not_sent(run) -> None:
    """400 when Flex is not configured; 429 when the fetch policy refused to send."""
    if run.status == NOT_CONFIGURED:
        raise HTTPException(status_code=400, detail=run.message)
    if run.status in (BLOCKED, BUSY):
        detail = run.message
        if run.retry_after:
            detail += f" Next fetch allowed after {hkt_display(run.retry_after)}."
        raise HTTPException(status_code=429, detail=detail)


def _raise_for_failed_fetch(run) -> None:
    """For single-statement endpoints: raise unless the statement arrived and imported."""
    _raise_if_not_sent(run)
    if run.status != FETCH_SUCCESS:
        status_code = 502 if not run.results else 500
        raise HTTPException(
            status_code=status_code, detail=f"Flex Query error: {run.message}"
        )


@router.post("/flex-query/fetch-all-reports")
async def fetch_all_flex_query_reports(
    auto_import: bool = Query(
        True,
        description="Automatically import new trades to database (deduplicates existing records)",
    ),
    force: bool = Query(
        False,
        description="Send even during a 1025 lockout or within 10 minutes of the last "
        "fetch. Only when you know the lockout has cleared.",
    ),
):
    """Fetch ALL configured Flex Query reports at once.

    This endpoint fetches data from every Flex Query defined in app_config.yaml,
    saves the raw responses organized by date/type, and automatically imports
    new trades to the database (with deduplication).

    Files are saved to: data/flex_reports/{YYYY-MM-DD}/{type}/{name}_{timestamp}.csv
    New trades are automatically appended to the database (duplicates are skipped).

    Goes through core.flex_fetch (plan A8): one request per query, no retries,
    429 while IBKR's lockout (1025) or the 10-minute gap between fetches lasts.
    """
    if not settings.flex_query.token:
        logger.warning("Flex Query fetch rejected: token not configured")
        raise HTTPException(
            status_code=400,
            detail="Flex Web Service token not configured in config/app_config.yaml",
        )
    queries = settings.flex_query.get_all_queries()
    if not queries:
        logger.warning("Flex Query fetch rejected: no queries configured")
        raise HTTPException(
            status_code=400,
            detail="No Flex Queries configured. Add queries to flex_query.queries in config/app_config.yaml",
        )

    logger.info(f"Fetching {len(queries)} Flex Query reports...")
    # One request per query, no retries; refused while a lockout / back-off lasts
    run = await run_fetch(
        MANUAL, import_fn=import_all_flex_data if auto_import else None, force=force
    )
    _raise_if_not_sent(run)

    results = []
    total_imported = 0
    total_skipped = 0
    for outcome in run.results:
        query, result = outcome.query, outcome.result
        full_import_stats = outcome.import_stats or {}
        # One path for every query type: the XML statement carries daily NAV
        # (EquitySummaryByReportDateInBase), cash transactions and
        # MTMPerformanceSummaryInBase alongside trades and positions.
        empty = {"imported": 0, "skipped": 0}
        import_stats = full_import_stats.get("stats", {})
        imported = full_import_stats.get("total_imported", 0)
        skipped = full_import_stats.get("total_skipped", 0)
        total_imported += imported
        total_skipped += skipped
        results.append(
            {
                "query_id": query.id,
                "query_name": query.name,
                "query_type": query.type,
                "status": "success",
                "account_id": result.account_id,
                "from_date": result.from_date.isoformat() if result.from_date else None,
                "to_date": result.to_date.isoformat() if result.to_date else None,
                "trades_count": len(result.trades),
                "positions_count": len(result.positions),
                "saved_to": result.saved_file_path,
                "db_import": {
                    "trades": import_stats.get("trades", empty),
                    "positions": import_stats.get("positions", empty),
                    "pnl": import_stats.get("pnl", empty),
                    "account_snapshots": import_stats.get("account_snapshots", empty),
                    "cash_transactions": import_stats.get("cash_transactions"),
                    "mtm_performance": import_stats.get("mtm_performance"),
                    "total_imported": imported,
                    "total_skipped": skipped,
                },
                "reconciliation": full_import_stats.get("reconciliation"),
            }
        )

    errors = [{**e, "status": "error"} for e in run.errors]
    return {
        "status": "completed",
        "message": f"Fetched {len(results)} of {len(queries)} reports successfully",
        "total_queries": len(queries),
        "successful": len(results),
        "failed": len(errors),
        "fetch": _fetch_summary(run),
        "database": {
            "auto_import": auto_import,
            "total_new_records": total_imported,
            "total_duplicates_skipped": total_skipped,
            "note": (
                "Includes trades, positions, daily PnL history, account "
                "snapshots, cash transactions and MTM performance"
            ),
        },
        "results": results,
        "errors": errors if errors else None,
    }


@router.post("/flex-query/fetch-trades")
async def fetch_trades_from_flex_query(
    query_id: Optional[str] = Query(
        None, description="Flex Query ID (uses config trade_query_id if not provided)"
    ),
    token: Optional[str] = Query(
        None, description="Flex Web Service token (uses config token if not provided)"
    ),
):
    """Fetch historical trade data from IBKR Flex Query Web Service.

    This endpoint fetches trade history that goes beyond the current TWS session,
    allowing you to import historical trades into the database.

    Prerequisites:
    1. Create a Flex Query in IBKR Account Management (Performance & Reports → Flex Queries)
    2. Configure the query to include Trade data
    3. Get a Flex Web Service token (Flex Queries → Configure Flex Web Service)
    4. Either configure in app_config.yaml or pass as parameters
    """
    try:
        # Use provided values or fall back to config
        flex_token = token or settings.flex_query.token
        flex_query_id = (
            query_id
            or settings.flex_query.trade_query_id
            or settings.flex_query.activity_query_id
        )

        if not flex_token:
            logger.warning("Flex Query fetch-trades rejected: token not configured")
            raise HTTPException(
                status_code=400,
                detail=(
                    "Flex Web Service token not configured.\n\n"
                    "To configure:\n"
                    "1. Log into IBKR Account Management\n"
                    "2. Go to: Performance & Reports → Flex Queries\n"
                    "3. Click 'Configure Flex Web Service'\n"
                    "4. Generate a token and add it to config/app_config.yaml"
                ),
            )

        if not flex_query_id:
            logger.warning("Flex Query fetch-trades rejected: query ID not provided")
            raise HTTPException(
                status_code=400,
                detail=(
                    "Flex Query ID not provided.\n\n"
                    "To create a query:\n"
                    "1. Log into IBKR Account Management\n"
                    "2. Go to: Performance & Reports → Flex Queries → Activity Flex Query\n"
                    "3. Create a new query with 'Trades' section enabled\n"
                    "4. Note the Query ID and add it to config/app_config.yaml"
                ),
            )

        logger.info(f"Fetching trades from Flex Query ID: {flex_query_id}")

        # Create client and fetch data
        run = await run_fetch(
            MANUAL,
            queries=[
                FlexQueryDefinition(
                    id=flex_query_id, name="Flex Query", type="activity"
                )
            ],
            token=flex_token,
            import_fn=import_flex_query_result,
        )
        _raise_for_failed_fetch(run)
        result = run.results[0].result
        import_result = run.results[0].import_stats or {}

        return {
            "status": "success",
            "message": "Trade history fetched and imported successfully",
            **import_result,
            "total_trades_in_response": len(result.trades),
            "total_positions_in_response": len(result.positions),
            "raw_data_saved_to": result.saved_file_path,
        }

    except FlexQueryError as e:
        logger.error(f"Flex Query error: {e.message}")
        raise HTTPException(status_code=502, detail=f"Flex Query error: {e.message}")
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching from Flex Query: {e}")
        raise HTTPException(status_code=500, detail=f"Error: {str(e)}")


@router.get("/flex-query/portfolio-summary")
async def get_flex_portfolio_summary(
    query_id: Optional[str] = Query(
        None,
        description="Flex Query ID (uses config activity_query_id if not provided)",
    )
):
    """Get real-time portfolio summary from Flex Query.

    Returns account summary, positions, and P&L data from the latest Flex Query fetch.
    This data includes historical context not available from real-time TWS API.
    """
    try:
        flex_token = settings.flex_query.token
        flex_query_id = (
            query_id
            or settings.flex_query.activity_query_id
            or settings.flex_query.trade_query_id
        )

        if not flex_token or not flex_query_id:
            logger.warning(
                "Flex Query portfolio-summary rejected: token or query_id not configured"
            )
            raise HTTPException(
                status_code=400,
                detail="Flex Query not configured. Set token and query_id in config/app_config.yaml",
            )

        logger.info(f"Fetching portfolio summary from Flex Query ID: {flex_query_id}")

        run = await run_fetch(
            MANUAL,
            queries=[
                FlexQueryDefinition(
                    id=flex_query_id, name="Flex Query", type="activity"
                )
            ],
            token=flex_token,
            import_fn=None,
        )
        _raise_for_failed_fetch(run)
        result = run.results[0].result

        # Parse positions by asset class
        positions_by_class = {}
        for pos in result.positions:
            asset_class = pos.sec_type or "OTHER"
            if asset_class not in positions_by_class:
                positions_by_class[asset_class] = []
            positions_by_class[asset_class].append(
                {
                    "symbol": pos.symbol,
                    "description": pos.description,
                    "quantity": pos.quantity,
                    "market_price": pos.market_price,
                    "market_value": pos.market_value,
                    "cost_basis": pos.cost_basis_money,
                    "unrealized_pnl": pos.unrealized_pnl,
                    "realized_pnl": pos.realized_pnl,
                    "currency": pos.currency,
                }
            )

        return {
            "status": "success",
            "account_id": result.account_id,
            "from_date": result.from_date.isoformat() if result.from_date else None,
            "to_date": result.to_date.isoformat() if result.to_date else None,
            "generated_at": result.generated_at.isoformat()
            if result.generated_at
            else None,
            "summary": {
                "net_liquidation": result.net_liquidation,
                "total_cash": result.total_cash,
                "total_positions": len(result.positions),
                "total_trades": len(result.trades),
            },
            "positions_by_class": positions_by_class,
            "positions": [
                {
                    "symbol": pos.symbol,
                    "description": pos.description,
                    "sec_type": pos.sec_type,
                    "quantity": pos.quantity,
                    "market_price": pos.market_price,
                    "market_value": pos.market_value,
                    "cost_basis": pos.cost_basis_money,
                    "unrealized_pnl": pos.unrealized_pnl,
                    "realized_pnl": pos.realized_pnl,
                    "currency": pos.currency,
                }
                for pos in result.positions
            ],
            "recent_trades": [
                {
                    "symbol": trade.symbol,
                    "side": trade.side,
                    "quantity": trade.quantity,
                    "price": trade.price,
                    "trade_date": trade.trade_date.isoformat()
                    if trade.trade_date
                    else None,
                    "commission": trade.commission,
                    "realized_pnl": trade.realized_pnl,
                }
                for trade in result.trades[:20]  # Last 20 trades
            ],
            "raw_data_saved_to": result.saved_file_path,
        }

    except FlexQueryError as e:
        logger.error(f"Flex Query error: {e.message}")
        raise HTTPException(status_code=502, detail=f"Flex Query error: {e.message}")
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching portfolio summary: {e}")
        raise HTTPException(status_code=500, detail=f"Error: {str(e)}")


@router.post("/flex-query/fetch-all")
async def fetch_all_from_flex_query(
    query_id: Optional[str] = Query(
        None,
        description="Flex Query ID (uses config activity_query_id if not provided)",
    ),
    token: Optional[str] = Query(
        None, description="Flex Web Service token (uses config token if not provided)"
    ),
):
    """Fetch all available data from IBKR Flex Query (trades, positions, cash transactions).

    This is a comprehensive fetch that imports all data from the Flex Query response.
    Use this when you want to sync your entire account history.
    """
    try:
        flex_token = token or settings.flex_query.token
        flex_query_id = (
            query_id
            or settings.flex_query.activity_query_id
            or settings.flex_query.trade_query_id
        )

        if not flex_token or not flex_query_id:
            logger.warning(
                "Flex Query fetch-all rejected: token or query_id not configured"
            )
            raise HTTPException(
                status_code=400,
                detail="Flex Query not configured. Set token and query_id in config or pass as parameters.",
            )

        logger.info(f"Fetching all data from Flex Query ID: {flex_query_id}")

        run = await run_fetch(
            MANUAL,
            queries=[
                FlexQueryDefinition(
                    id=flex_query_id, name="Flex Query", type="activity"
                )
            ],
            token=flex_token,
            import_fn=import_flex_query_result,
        )
        _raise_for_failed_fetch(run)
        result = run.results[0].result
        import_result = run.results[0].import_stats or {}

        return {
            "status": "success",
            "message": "All data fetched and imported successfully",
            **import_result,
            "summary": {
                "trades_in_response": len(result.trades),
                "positions_in_response": len(result.positions),
                "cash_transactions_in_response": len(result.cash_transactions),
                "net_liquidation": result.net_liquidation,
                "total_cash": result.total_cash,
            },
            "raw_data_saved_to": result.saved_file_path,
        }

    except FlexQueryError as e:
        logger.error(f"Flex Query error: {e.message}")
        raise HTTPException(status_code=502, detail=f"Flex Query error: {e.message}")
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching from Flex Query: {e}")
        raise HTTPException(status_code=500, detail=f"Error: {str(e)}")


# =============================================================================
# Risk Analytics Endpoints
# =============================================================================


@router.get("/risk/metrics")
async def get_risk_metrics(
    account_id: Optional[str] = Query(None, description="Account ID"),
    confidence_level: float = Query(
        0.95, ge=0.0, le=1.0, description="Confidence level for VaR/CVaR"
    ),
    start_date: Optional[datetime] = Query(
        None, description="Start date for returns calculation"
    ),
    end_date: Optional[datetime] = Query(
        None, description="End date for returns calculation"
    ),
):
    """Get comprehensive risk metrics including VaR, CVaR, beta, and more."""
    try:
        from alpha_research.portfolio.risk_analytics import portfolio_metrics

        # Get returns data
        returns_df = data_processor.calculate_daily_returns(
            account_id, start_date, end_date
        )

        if returns_df.empty or len(returns_df) < 2:
            raise HTTPException(
                status_code=400, detail="Insufficient data for risk metrics calculation"
            )

        returns = returns_df["daily_return"].dropna()

        # Calculate risk metrics (without benchmark for now)
        metrics = portfolio_metrics(
            returns=returns, confidence_level=confidence_level, benchmark_returns=None
        )

        # Add additional metrics
        if len(returns) > 0:
            metrics["volatility"] = float(returns.std() * np.sqrt(252))  # Annualized
            metrics["mean_return"] = float(returns.mean())

        return {
            "account_id": account_id,
            "confidence_level": confidence_level,
            "metrics": metrics,
            "period": {
                "start_date": start_date.isoformat() if start_date else None,
                "end_date": end_date.isoformat() if end_date else None,
                "data_points": len(returns),
            },
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error calculating risk metrics: {e}")
        raise HTTPException(status_code=500, detail=f"Error: {str(e)}")


@router.get("/risk/var")
async def get_var(
    account_id: Optional[str] = Query(None, description="Account ID"),
    confidence_level: float = Query(
        0.95, ge=0.0, le=1.0, description="Confidence level"
    ),
    method: str = Query(
        "historical",
        regex="^(historical|parametric)$",
        description="VaR calculation method",
    ),
):
    """Calculate Value at Risk (VaR) for the portfolio."""
    try:
        from alpha_research.portfolio.risk_analytics import (
            historical_var,
            parametric_var,
        )

        returns_df = data_processor.calculate_daily_returns(account_id)

        if returns_df.empty or len(returns_df) < 2:
            raise HTTPException(
                status_code=400, detail="Insufficient data for VaR calculation"
            )

        returns = returns_df["daily_return"].dropna()

        if method == "historical":
            var = historical_var(returns, confidence_level)
        else:
            var = parametric_var(returns, confidence_level)

        return {
            "account_id": account_id,
            "var": var,
            "confidence_level": confidence_level,
            "method": method,
            "var_percent": var * 100 if var != 0 else 0.0,
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error calculating VaR: {e}")
        raise HTTPException(status_code=500, detail=f"Error: {str(e)}")


@router.get("/risk/cvar")
async def get_cvar(
    account_id: Optional[str] = Query(None, description="Account ID"),
    confidence_level: float = Query(
        0.95, ge=0.0, le=1.0, description="Confidence level"
    ),
):
    """Calculate Conditional VaR (CVaR) / Expected Shortfall."""
    try:
        from alpha_research.portfolio.risk_analytics import conditional_var

        returns_df = data_processor.calculate_daily_returns(account_id)

        if returns_df.empty or len(returns_df) < 2:
            raise HTTPException(
                status_code=400, detail="Insufficient data for CVaR calculation"
            )

        returns = returns_df["daily_return"].dropna()
        cvar = conditional_var(returns, confidence_level)

        return {
            "account_id": account_id,
            "cvar": cvar,
            "confidence_level": confidence_level,
            "cvar_percent": cvar * 100 if cvar != 0 else 0.0,
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error calculating CVaR: {e}")
        raise HTTPException(status_code=500, detail=f"Error: {str(e)}")


@router.get("/risk/stress-test")
async def get_stress_test(
    account_id: Optional[str] = Query(None, description="Account ID"),
    scenarios: Optional[str] = Query(
        None,
        description="Comma-separated list of shock percentages (e.g., -0.05,-0.10)",
    ),
):
    """Perform stress testing with various shock scenarios."""
    try:
        pass

        returns_df = data_processor.calculate_daily_returns(account_id)

        if returns_df.empty or len(returns_df) < 2:
            raise HTTPException(
                status_code=400, detail="Insufficient data for stress testing"
            )

        returns = returns_df["daily_return"].dropna()

        # Parse scenarios
        if scenarios:
            scenario_list = [float(s.strip()) for s in scenarios.split(",")]
        else:
            scenario_list = [-0.01, -0.05, -0.10, -0.20]  # Default scenarios

        # Perform stress test
        mean_return = returns.mean()
        results = {}
        for shock in scenario_list:
            shocked_return = mean_return + shock
            results[f"{shock * 100:.0f}%"] = float(shocked_return)

        return {
            "account_id": account_id,
            "scenarios": results,
            "data_points": len(returns),
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error performing stress test: {e}")
        raise HTTPException(status_code=500, detail=f"Error: {str(e)}")


# =============================================================================
# Export Endpoints
# =============================================================================


@router.get("/export/trades")
async def export_trades(
    account_id: Optional[str] = Query(None, description="Account ID"),
    start_date: Optional[datetime] = Query(None, description="Start date"),
    end_date: Optional[datetime] = Query(None, description="End date"),
):
    """Export trades to Excel format."""
    try:
        data = export_trades_excel(account_id, start_date, end_date)
        filename = get_export_filename("trades", account_id)

        return StreamingResponse(
            io.BytesIO(data),
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": f"attachment; filename={filename}"},
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error exporting trades: {e}")
        raise HTTPException(status_code=500, detail=f"Error: {str(e)}")


@router.get("/export/performance")
async def export_performance(
    account_id: Optional[str] = Query(None, description="Account ID"),
    start_date: Optional[datetime] = Query(None, description="Start date"),
    end_date: Optional[datetime] = Query(None, description="End date"),
):
    """Export performance metrics to Excel format."""
    try:
        data = export_performance_excel(account_id, start_date, end_date)
        filename = get_export_filename("performance", account_id)

        return StreamingResponse(
            io.BytesIO(data),
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": f"attachment; filename={filename}"},
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error exporting performance: {e}")
        raise HTTPException(status_code=500, detail=f"Error: {str(e)}")


@router.get("/export/pnl")
async def export_pnl(
    account_id: Optional[str] = Query(None, description="Account ID"),
    start_date: Optional[datetime] = Query(None, description="Start date"),
    end_date: Optional[datetime] = Query(None, description="End date"),
):
    """Export PnL history to Excel format."""
    try:
        data = export_pnl_excel(account_id, start_date, end_date)
        filename = get_export_filename("pnl", account_id)

        return StreamingResponse(
            io.BytesIO(data),
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": f"attachment; filename={filename}"},
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error exporting PnL: {e}")
        raise HTTPException(status_code=500, detail=f"Error: {str(e)}")


@router.get("/export/report")
async def export_report(
    account_id: Optional[str] = Query(None, description="Account ID"),
    start_date: Optional[datetime] = Query(None, description="Start date"),
    end_date: Optional[datetime] = Query(None, description="End date"),
):
    """Export combined report with multiple sheets (trades, performance, PnL)."""
    try:
        data = export_combined_report(account_id, start_date, end_date)
        filename = get_export_filename("report", account_id)

        return StreamingResponse(
            io.BytesIO(data),
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": f"attachment; filename={filename}"},
        )
    except Exception as e:
        logger.error(f"Error exporting report: {e}")
        raise HTTPException(status_code=500, detail=f"Error: {str(e)}")


# =============================================================================
# Performance Analytics Endpoints
# =============================================================================


@router.get("/performance/analytics")
async def get_performance_analytics(
    response: Response,
    account_id: Optional[str] = Query(None, description="Account ID"),
    start_date: Optional[datetime] = Query(None, description="Start date"),
    end_date: Optional[datetime] = Query(None, description="End date"),
    include_benchmark: bool = Query(
        True, description="Include S&P 500 benchmark comparison"
    ),
    rolling_window: int = Query(30, description="Rolling window for metrics (days)"),
    ccy: Optional[str] = Query(
        None, description="Display currency, e.g. HKD or USD (default: account base)"
    ),
    db: Session = Depends(get_db),
):
    """Get comprehensive performance analytics including returns, metrics, and benchmark comparison."""
    # Try to get from cache first
    cache_key = f"performance:analytics:{account_id}:{start_date}:{end_date}:{include_benchmark}:{rolling_window}:{ccy}"
    cached_result = cache_manager.get(cache_key)
    if cached_result is not None:
        if cached_result.get("provenance"):
            response.headers.update(Provenance(**cached_result["provenance"]).headers())
        return cached_result

    import pandas as pd

    from dashboard.backend.api.schemas import (
        BenchmarkComparisonResponse,
        BenchmarkTimeSeriesData,
        DistributionStatistics,
        HistogramData,
        PerformanceAnalyticsResponse,
        ReturnsDistributionResponse,
        RollingMetricsResponse,
    )
    from dashboard.backend.benchmark_service import (
        calculate_rolling_metrics,
        get_benchmark_comparison,
        get_returns_distribution,
    )

    try:
        # Get account_id if not provided
        if not account_id:
            latest_snapshot = (
                db.query(AccountSnapshot)
                .order_by(desc(AccountSnapshot.timestamp))
                .first()
            )
            if latest_snapshot:
                account_id = latest_snapshot.account_id

        if not account_id:
            raise HTTPException(
                status_code=400,
                detail="account_id is required and could not be inferred from data",
            )

        # Get PnL history from database
        query = (
            db.query(PnLHistory)
            .filter(PnLHistory.account_id == account_id)
            .order_by(PnLHistory.date)
        )

        if start_date:
            query = query.filter(PnLHistory.date >= start_date)
        if end_date:
            query = query.filter(PnLHistory.date <= end_date)

        pnl_records = query.all()

        if len(pnl_records) < 2:
            return PerformanceAnalyticsResponse(
                account_id=account_id,
                data_points=len(pnl_records),
                error="Insufficient data for analytics calculation",
            )

        # Build DataFrame from PnL history
        df = pd.DataFrame(
            [
                {
                    "date": r.date,
                    "net_liquidation": r.net_liquidation or 0,
                    "total_pnl": r.total_pnl or 0,
                    "realized_pnl": r.realized_pnl or 0,
                    "unrealized_pnl": r.unrealized_pnl or 0,
                    "total_cash": r.total_cash,
                }
                for r in pnl_records
            ]
        )

        df["date"] = pd.to_datetime(df["date"])
        df = df.sort_values("date")
        # Deduplicate to one record per calendar date (keep last intraday entry)
        df["cal_date"] = df["date"].dt.date
        df = df.drop_duplicates(subset=["cal_date"], keep="last")
        df["date"] = pd.to_datetime(df["cal_date"])
        df = df.drop(columns=["cal_date"])
        df = df.set_index("date")

        # Time-weighted daily returns net of deposits/withdrawals, and the metric
        # suite shared with the research backtests (core.returns / core.performance)
        fx, base, target = _currency_context(db, account_id, ccy)
        nav, flows = load_nav_and_flows(
            db, account_id, start_date, end_date, currency=target
        )
        returns = daily_twr(nav, flows)
        if len(returns) < 2:
            return PerformanceAnalyticsResponse(
                account_id=account_id,
                data_points=len(returns),
            )
        metrics = portfolio_metrics(nav, flows)
        twr, risk, ra = metrics["twr"], metrics["risk"], metrics["risk_adjusted"]

        df = df.loc[df.index.isin(returns.index)].copy()
        df["daily_return"] = returns.reindex(df.index)
        if target != base:  # equity curve in the display currency, at each day's rate
            df["net_liquidation"] = (
                nav.groupby(nav.index.normalize()).last().reindex(df.index)
            )
            df["total_pnl"] = [
                fx.convert(v, base, target, day) for day, v in df["total_pnl"].items()
            ]
        cumulative = twr_index(returns)

        total_return = twr["total_return"]
        annualized_return = twr["annualized_return"]  # elapsed calendar time
        volatility = risk["annual_volatility"]
        sharpe = ra["sharpe"]
        sortino = ra["sortino"]
        max_drawdown = risk["max_drawdown"]
        calmar = annualized_return / abs(max_drawdown) if max_drawdown < 0 else 0.0
        money_weighted = metrics["money_weighted"]
        net_flows = metrics["flows"]["net"]

        # Build returns series for frontend
        cum_returns = cumulative - 1  # convert growth factor to return
        returns_series = []
        for idx, row in df.iterrows():
            returns_series.append(
                {
                    "date": idx.strftime("%Y-%m-%d"),
                    "daily_return": float(row["daily_return"])
                    if not pd.isna(row["daily_return"])
                    else 0,
                    "cumulative_return": float(cum_returns.loc[idx]),
                }
            )

        # Build equity series
        equity_series = []
        for idx, row in df.iterrows():
            equity_series.append(
                {
                    "date": idx.strftime("%Y-%m-%d"),
                    "net_liquidation": float(row["net_liquidation"]),
                    "total_pnl": float(row["total_pnl"]),
                }
            )

        # Get distribution
        dist_data = get_returns_distribution(returns)
        distribution = ReturnsDistributionResponse(
            histogram=HistogramData(
                bins=dist_data["histogram"]["bins"],
                counts=dist_data["histogram"]["counts"],
            ),
            statistics=DistributionStatistics(**dist_data["statistics"]),
            percentiles=dist_data["percentiles"],
        )

        # Get rolling metrics
        rolling_data = calculate_rolling_metrics(returns, window=rolling_window)
        rolling_metrics = RollingMetricsResponse(**rolling_data)

        # Get benchmark comparison
        benchmark_comparison = None
        if include_benchmark:
            benchmark_data = get_benchmark_comparison(
                returns,
                start_date=df.index[0].to_pydatetime(),
                end_date=df.index[-1].to_pydatetime(),
            )

            if "error" not in benchmark_data or benchmark_data.get("time_series"):
                time_series_data = benchmark_data.get("time_series", {})
                benchmark_comparison = BenchmarkComparisonResponse(
                    portfolio_sharpe=benchmark_data.get("portfolio_sharpe"),
                    benchmark_sharpe=benchmark_data.get("benchmark_sharpe"),
                    beta=benchmark_data.get("beta"),
                    alpha=benchmark_data.get("alpha"),
                    information_ratio=benchmark_data.get("information_ratio"),
                    tracking_error=benchmark_data.get("tracking_error"),
                    correlation=benchmark_data.get("correlation"),
                    data_points=benchmark_data.get("data_points", 0),
                    portfolio_cumulative_return=benchmark_data.get(
                        "portfolio_cumulative_return"
                    ),
                    benchmark_cumulative_return=benchmark_data.get(
                        "benchmark_cumulative_return"
                    ),
                    time_series=BenchmarkTimeSeriesData(
                        dates=time_series_data.get("dates", []),
                        portfolio_cumulative=time_series_data.get(
                            "portfolio_cumulative", []
                        ),
                        benchmark_cumulative=time_series_data.get(
                            "benchmark_cumulative", []
                        ),
                    )
                    if time_series_data
                    else None,
                    error=benchmark_data.get("error"),
                )

        result = PerformanceAnalyticsResponse(
            account_id=account_id,
            period_start=df.index[0].strftime("%Y-%m-%d"),
            period_end=df.index[-1].strftime("%Y-%m-%d"),
            data_points=len(df),
            # NaN (e.g. Sortino with no losing day) is not valid JSON -> null
            total_return=_finite_or_none(total_return),
            annualized_return=_finite_or_none(annualized_return),
            volatility=_finite_or_none(volatility),
            sharpe_ratio=_finite_or_none(sharpe),
            money_weighted_return=_finite_or_none(money_weighted["annualized"]),
            money_weighted_return_period=_finite_or_none(money_weighted["period"]),
            net_external_flows=_finite_or_none(net_flows),
            currency=target,
            provenance=_set_provenance(
                response,
                eod_provenance(
                    df.index[-1],
                    "flex",
                    target,
                    "twr_end_of_day_flows; ratios=core.performance(252/yr, rf=0); "
                    "mwr=irr_act365" + _fx_method(base, target),
                ),
            ),
            sortino_ratio=_finite_or_none(sortino),
            max_drawdown=_finite_or_none(max_drawdown),
            calmar_ratio=_finite_or_none(calmar),
            returns_series=returns_series,
            equity_series=equity_series,
            distribution=distribution,
            rolling_metrics=rolling_metrics,
            benchmark_comparison=benchmark_comparison,
        )

        # Cache the result for 60 seconds
        try:
            cache_manager.set(cache_key, result.dict(), ttl=60)
        except Exception as e:
            logger.warning(f"Failed to cache result: {e}")

        return result

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error calculating performance analytics: {e}")
        raise HTTPException(status_code=500, detail=f"Error: {str(e)}")


@router.get("/benchmark/sp500")
async def get_sp500_benchmark(
    start_date: Optional[datetime] = Query(None, description="Start date"),
    end_date: Optional[datetime] = Query(None, description="End date"),
    days: int = Query(
        365, description="Number of days of data (if dates not specified)"
    ),
):
    """Get S&P 500 benchmark data for comparison charts."""
    import pandas as pd

    from dashboard.backend.api.schemas import SP500DataPoint, SP500DataResponse
    from dashboard.backend.benchmark_service import get_sp500_data

    try:
        # Set default date range
        if end_date is None:
            end_date = datetime.now()
        if start_date is None:
            start_date = end_date - timedelta(days=days)

        # Fetch data
        df = get_sp500_data(start_date, end_date)

        if df.empty:
            return SP500DataResponse(
                data=[],
                start_date=start_date.strftime("%Y-%m-%d"),
                end_date=end_date.strftime("%Y-%m-%d"),
            )

        # Build response
        data_points = []
        for _, row in df.iterrows():
            data_points.append(
                SP500DataPoint(
                    date=row["date"].strftime("%Y-%m-%d"),
                    close=float(row["close"]),
                    daily_return=float(row["daily_return"])
                    if not pd.isna(row["daily_return"])
                    else None,
                    cumulative_return=float(row["cumulative_return"])
                    if not pd.isna(row["cumulative_return"])
                    else None,
                )
            )

        # Calculate total and annualized return
        total_return = float(df["cumulative_return"].iloc[-1]) if len(df) > 0 else None
        days_in_data = (
            (df["date"].iloc[-1] - df["date"].iloc[0]).days if len(df) > 1 else 0
        )
        annualized_return = (
            float((1 + total_return) ** (365 / max(days_in_data, 1)) - 1)
            if total_return and days_in_data > 0
            else None
        )

        return SP500DataResponse(
            symbol="^GSPC",
            name="S&P 500",
            data=data_points,
            start_date=df["date"].iloc[0].strftime("%Y-%m-%d") if len(df) > 0 else None,
            end_date=df["date"].iloc[-1].strftime("%Y-%m-%d") if len(df) > 0 else None,
            total_return=total_return,
            annualized_return=annualized_return,
        )

    except Exception as e:
        logger.error(f"Error fetching S&P 500 data: {e}")
        raise HTTPException(status_code=500, detail=f"Error: {str(e)}")
