"""Flex Query & Portfolio Analyst CSV importers.

Import historical PnL/equity data into the pnl_history table.
Import trade history from Flex Query responses.

Usage:
    from core.flex_importer import import_portfolio_analyst_csv, import_trades_from_flex
    rows = import_portfolio_analyst_csv("report.csv", "U1234567")

    # Import from Flex Query
    from core.flex_query_client import FlexQueryClient
    client = FlexQueryClient(token="your_token")
    result = await client.fetch_statement(query_id="123456")
    count = import_trades_from_flex(result.trades)

    # Import a saved Activity Flex XML (no API call)
    python -m core.flex_importer data/flex_reports/<date>/activity/<file>.xml
"""
import logging
from datetime import datetime, timedelta
from pathlib import Path
from typing import TYPE_CHECKING, Dict, Iterable, List, Optional

import pandas as pd
from sqlalchemy import func, or_

from core.database import get_db_context
from core.fx import upsert_fx_rates
from core.instruments import upsert_instruments
from core.models import (
    AccountSnapshot,
    CashTransaction,
    MTMPerformanceSummary,
    PnLHistory,
    Position,
    Trade,
)
from core.positions import flex_snapshot
from core.strategy_tags import parse_order_ref

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

    from core.flex_query_client import (
        FlexCashTransaction,
        FlexEquitySummary,
        FlexMTMPerformance,
        FlexPosition,
        FlexQueryResult,
        FlexTrade,
    )

logger = logging.getLogger(__name__)


def calculate_and_update_returns(account_id: str, db) -> None:
    """Store time-weighted daily_return and cumulative_return on pnl_history rows.

    Uses the shared returns engine (core.returns): flows at end of day, i.e.
    ``(NAV_t - NAV_{t-1} - deposits/withdrawals in (t-1, t]) / NAV_{t-1}``, with
    external flows read from cash_transactions. The first NAV row has no return
    (NULL) and a cumulative return of 0.
    """
    from core.returns import daily_twr, load_nav_and_flows, twr_index

    records = (
        db.query(PnLHistory)
        .filter(PnLHistory.account_id == account_id)
        .order_by(PnLHistory.date.asc())
        .all()
    )
    if not records:
        return

    nav, flows = load_nav_and_flows(db, account_id)
    returns = daily_twr(nav, flows)
    cumulative = twr_index(returns) - 1.0
    by_day_return = {ts.date(): float(v) for ts, v in returns.items()}
    by_day_cum = {ts.date(): float(v) for ts, v in cumulative.items()}

    last_cum = 0.0
    for record in records:  # date order
        day = record.date.date()
        record.daily_return = by_day_return.get(day)
        # Days without a return (first day, no NAV) carry the running cumulative
        last_cum = by_day_cum.get(day, last_cum)
        record.cumulative_return = last_cum


def import_mark_to_market_performance_csv(
    csv_path: str,
    account_id: Optional[str] = None,
) -> dict:
    """
    Import IBKR Flex Query 'mark-to-market performance' CSV into `pnl_history` as DAILY rows.

    Legacy: kept for backfilling historical CSVs (scripts/backfill_mtm_from_csv.py).
    The live path reads daily NAV from the activity statement XML instead
    (EquitySummaryByReportDateInBase, see import_activity_sections).

    This Flex export commonly comes as repeated 2-line blocks:
      - header line
      - data line
    where each block represents one day (FromDate == ToDate).

    We upsert by (account_id, date) where date is normalized to midnight.

    Returns:
        dict with imported / updated / skipped counts and date range.
    """
    path = Path(csv_path)
    if not path.exists():
        raise FileNotFoundError(f"CSV not found: {csv_path}")

    text = path.read_text(encoding="utf-8", errors="replace")
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]

    imported = 0
    updated = 0
    skipped = 0
    dates: list[datetime] = []

    def _parse_date_yyyymmdd(s: str) -> Optional[datetime]:
        s = str(s).strip().strip('"')
        if len(s) != 8 or not s.isdigit():
            return None
        try:
            dt = datetime.strptime(s, "%Y%m%d")
            return dt.replace(hour=0, minute=0, second=0, microsecond=0)
        except Exception:
            return None

    def _to_float(s: str) -> Optional[float]:
        s = str(s).strip().strip('"')
        if s == "" or s.lower() == "nan":
            return None
        try:
            return float(s)
        except Exception:
            return None

    # Iterate header/data pairs
    i = 0
    account_ids_updated = set()
    with get_db_context() as db:
        while i < len(lines) - 1:
            header = lines[i]
            if not header.startswith('"ClientAccountID"'):
                i += 1
                continue

            data = lines[i + 1]
            # Parse using pandas' CSV parsing for quotes/commas
            try:
                cols = (
                    pd.read_csv(pd.io.common.StringIO(header), header=None)
                    .iloc[0]
                    .tolist()
                )
                vals = (
                    pd.read_csv(pd.io.common.StringIO(data), header=None)
                    .iloc[0]
                    .tolist()
                )
                row = {str(c).strip().strip('"'): str(v) for c, v in zip(cols, vals)}
            except Exception:
                i += 2
                continue

            row_account = row.get("ClientAccountID", "").strip().strip('"')
            acct = account_id or row_account
            if not acct:
                i += 2
                continue

            from_dt = _parse_date_yyyymmdd(row.get("FromDate", ""))
            to_dt = _parse_date_yyyymmdd(row.get("ToDate", ""))
            if not to_dt:
                i += 2
                continue

            # Only import daily rows; if FromDate/ToDate represent a range, skip here.
            if from_dt and from_dt != to_dt:
                skipped += 1
                i += 2
                continue

            ending = _to_float(row.get("EndingValue", ""))
            mtm = _to_float(row.get("Mtm", "")) or 0.0
            realized = _to_float(row.get("Realized", "")) or 0.0
            change_unreal = _to_float(row.get("ChangeInUnrealized", "")) or 0.0
            dividends = _to_float(row.get("Dividends", "")) or 0.0
            interest = _to_float(row.get("Interest", "")) or 0.0
            broker_fees = _to_float(row.get("BrokerFees", "")) or 0.0
            advisor_fees = _to_float(row.get("AdvisorFees", "")) or 0.0
            client_fees = _to_float(row.get("ClientFees", "")) or 0.0

            # Total PnL is the sum of all components
            total_pnl = float(
                mtm
                + realized
                + change_unreal
                + dividends
                + interest
                + broker_fees
                + advisor_fees
                + client_fees
            )

            # Split between realized/unrealized only where meaningful.
            realized_pnl = float(realized)
            unrealized_pnl = float(total_pnl - realized_pnl)

            existing = (
                db.query(PnLHistory)
                .filter(
                    PnLHistory.account_id == acct,
                    PnLHistory.date == to_dt,
                )
                .first()
            )

            if existing:
                existing.realized_pnl = realized_pnl
                existing.unrealized_pnl = unrealized_pnl
                existing.total_pnl = total_pnl
                existing.mtm = float(mtm)
                if ending is not None:
                    existing.net_liquidation = float(ending)
                updated += 1
            else:
                db.add(
                    PnLHistory(
                        account_id=acct,
                        date=to_dt,
                        realized_pnl=realized_pnl,
                        unrealized_pnl=unrealized_pnl,
                        total_pnl=total_pnl,
                        mtm=float(mtm),
                        net_liquidation=float(ending) if ending is not None else None,
                        total_cash=None,
                    )
                )
                imported += 1

            dates.append(to_dt)
            account_ids_updated.add(acct)
            i += 2

        # After importing all records, calculate and update returns for all affected accounts
        for acct in account_ids_updated:
            try:
                calculate_and_update_returns(acct, db)
                logger.info(f"Calculated returns for account {acct}")
            except Exception as e:
                logger.warning(f"Error calculating returns for account {acct}: {e}")

        db.commit()

    dates_sorted = sorted(set(dates))
    return {
        "imported": imported,
        "updated": updated,
        "skipped": skipped,
        "account_id": account_id,
        "min_date": dates_sorted[0].date().isoformat() if dates_sorted else None,
        "max_date": dates_sorted[-1].date().isoformat() if dates_sorted else None,
        "source_file": str(path),
    }


def import_pnl_csv(
    csv_path: str,
    account_id: str,
    date_column: str = "date",
    net_liq_column: str = "net_liquidation",
    total_cash_column: Optional[str] = None,
    realized_column: Optional[str] = None,
    unrealized_column: Optional[str] = None,
    date_format: Optional[str] = None,
) -> int:
    """
    Import Flex-exported PnL CSV into database.

    Returns number of records imported/updated.
    """
    path = Path(csv_path)
    if not path.exists():
        raise FileNotFoundError(f"CSV not found: {csv_path}")

    logger.info(f"Importing PnL CSV: {path} → account {account_id}")

    df = pd.read_csv(path)
    if date_column not in df.columns:
        raise ValueError(
            f"Column '{date_column}' not found. Available: {list(df.columns)}"
        )

    # Parse dates
    df["_date"] = (
        pd.to_datetime(df[date_column], format=date_format)
        if date_format
        else pd.to_datetime(df[date_column])
    )

    count = 0
    with get_db_context() as db:
        for _, row in df.iterrows():
            # Safely convert date (iterrows() returns scalar values)
            date_val = row["_date"]

            # Skip NA values
            try:
                if pd.isna(date_val):  # type: ignore
                    continue
            except (ValueError, TypeError):
                # If pd.isna fails, try direct check
                if date_val is None:
                    continue

            # Convert to datetime
            try:
                if isinstance(date_val, pd.Timestamp):
                    dt = date_val.to_pydatetime()
                elif isinstance(date_val, datetime):
                    dt = date_val
                else:
                    dt_val = pd.to_datetime(date_val)
                    if isinstance(dt_val, pd.Timestamp):
                        dt = dt_val.to_pydatetime()
                    else:
                        # Fallback: convert to string then parse
                        dt = pd.to_datetime(str(date_val)).to_pydatetime()
            except (ValueError, TypeError, AttributeError) as e:
                logger.warning(
                    f"Skipping row with invalid date: {date_val}, error: {e}"
                )
                continue

            # Extract values with proper None handling
            net_liq = _safe_float(row, net_liq_column)
            total_cash = (
                _safe_float(row, total_cash_column) if total_cash_column else None
            )
            realized = _safe_float(row, realized_column) if realized_column else 0.0
            unrealized = (
                _safe_float(row, unrealized_column) if unrealized_column else 0.0
            )

            # Handle None values in arithmetic
            if realized is None:
                realized = 0.0
            if unrealized is None:
                unrealized = 0.0
            total_pnl = realized + unrealized

            # Upsert
            existing = (
                db.query(PnLHistory).filter_by(account_id=account_id, date=dt).first()
            )

            if existing:
                existing.realized_pnl = float(realized)  # type: ignore
                existing.unrealized_pnl = float(unrealized)  # type: ignore
                existing.total_pnl = float(total_pnl)  # type: ignore
                if net_liq is not None:
                    existing.net_liquidation = float(net_liq)  # type: ignore
                if total_cash is not None:
                    existing.total_cash = float(total_cash)  # type: ignore
            else:
                db.add(
                    PnLHistory(
                        account_id=account_id,
                        date=dt,
                        realized_pnl=float(realized),
                        unrealized_pnl=float(unrealized),
                        total_pnl=float(total_pnl),
                        net_liquidation=float(net_liq) if net_liq is not None else None,
                        total_cash=float(total_cash)
                        if total_cash is not None
                        else None,
                    )
                )
            count += 1

    logger.info(f"Imported {count} rows from {path}")
    return count


def import_portfolio_analyst_csv(
    csv_path: str,
    account_id: str,
    date_column: str = "Date",
    equity_column: str = "Equity",
    return_column: Optional[str] = None,
    net_liq_column: Optional[str] = None,
    date_format: Optional[str] = None,
) -> int:
    """
    Import Portfolio Analyst Custom Report CSV.

    Handles common PA report formats with equity/return columns.
    Calculates PnL from equity changes if return_column not provided.

    Returns number of records imported/updated.
    """
    path = Path(csv_path)
    if not path.exists():
        raise FileNotFoundError(f"CSV not found: {csv_path}")

    logger.info(f"Importing PA CSV: {path} → account {account_id}")

    df = pd.read_csv(path)

    # Validate columns
    net_liq_col = net_liq_column or equity_column
    for col, name in [(date_column, "date"), (net_liq_col, "equity")]:
        if col not in df.columns:
            raise ValueError(
                f"Column '{col}' ({name}) not found. Available: {list(df.columns)}"
            )

    # Parse and sort by date
    df["_date"] = (
        pd.to_datetime(df[date_column], format=date_format)
        if date_format
        else pd.to_datetime(df[date_column])
    )
    df = df.sort_values("_date").reset_index(drop=True)

    # Calculate returns
    df["_equity"] = pd.to_numeric(df[net_liq_col], errors="coerce")
    if return_column and return_column in df.columns:
        df["_return_pct"] = pd.to_numeric(df[return_column], errors="coerce")
    else:
        df["_return_pct"] = df["_equity"].ffill().pct_change(fill_method=None) * 100

    count = 0
    with get_db_context() as db:
        for idx, row in df.iterrows():
            # Safely convert date (iterrows() returns scalar values)
            date_val = row["_date"]

            # Skip NA values
            try:
                if pd.isna(date_val):  # type: ignore
                    continue
            except (ValueError, TypeError):
                # If pd.isna fails, try direct check
                if date_val is None:
                    continue

            # Convert to datetime
            try:
                if isinstance(date_val, pd.Timestamp):
                    dt = date_val.to_pydatetime()
                elif isinstance(date_val, datetime):
                    dt = date_val
                else:
                    dt_val = pd.to_datetime(date_val)
                    if isinstance(dt_val, pd.Timestamp):
                        dt = dt_val.to_pydatetime()
                    else:
                        # Fallback: convert to string then parse
                        dt = pd.to_datetime(str(date_val)).to_pydatetime()
            except (ValueError, TypeError, AttributeError) as e:
                logger.warning(
                    f"Skipping row with invalid date: {date_val}, error: {e}"
                )
                continue

            net_liq = _safe_float(row, "_equity")

            # Calculate PnL from return
            unrealized_pnl = 0.0
            try:
                idx_int = int(idx) if isinstance(idx, (int, float, str)) else 0
                if idx_int > 0:
                    prev_idx = idx_int - 1
                    if prev_idx >= 0 and prev_idx < len(df):
                        prev_equity_val = df.loc[prev_idx, "_equity"]
                        return_pct_val = row.get("_return_pct", 0.0)

                        # Check if values are valid (iterrows() returns scalars, but be safe)
                        try:
                            prev_equity_scalar = float(prev_equity_val) if not pd.isna(prev_equity_val) else None  # type: ignore
                            return_pct_scalar = float(return_pct_val) if not pd.isna(return_pct_val) else None  # type: ignore

                            if (
                                prev_equity_scalar is not None
                                and return_pct_scalar is not None
                            ):
                                unrealized_pnl = (
                                    return_pct_scalar / 100.0
                                ) * prev_equity_scalar
                        except (ValueError, TypeError, OverflowError):
                            unrealized_pnl = 0.0
            except (ValueError, TypeError, IndexError, KeyError):
                unrealized_pnl = 0.0

            # Ensure unrealized_pnl is a float
            unrealized_pnl = (
                float(unrealized_pnl) if unrealized_pnl is not None else 0.0
            )

            # Upsert
            existing = (
                db.query(PnLHistory).filter_by(account_id=account_id, date=dt).first()
            )

            if existing:
                if net_liq is not None:
                    existing.net_liquidation = float(net_liq)  # type: ignore[assignment]
                existing.unrealized_pnl = unrealized_pnl  # type: ignore[assignment]
                existing.total_pnl = unrealized_pnl  # type: ignore[assignment]
            else:
                db.add(
                    PnLHistory(
                        account_id=account_id,
                        date=dt,
                        realized_pnl=0.0,
                        unrealized_pnl=unrealized_pnl,
                        total_pnl=unrealized_pnl,
                        net_liquidation=float(net_liq) if net_liq is not None else None,  # type: ignore[arg-type]
                        total_cash=None,
                    )
                )
            count += 1

    logger.info(f"Imported {count} rows from {path}")
    return count


def _safe_float(row, col: str) -> Optional[float]:
    """Safely extract float from row."""
    if col not in row.index:
        return None
    val = row[col]
    if pd.isna(val):
        return None
    try:
        result = float(val)
        # Check for NaN or Inf
        if pd.isna(result) or (
            isinstance(result, float)
            and (result == float("inf") or result == float("-inf"))
        ):
            return None
        return result
    except (ValueError, TypeError, OverflowError):
        return None


def trade_exec_id(flex_trade: "FlexTrade") -> Optional[str]:
    """The trades.exec_id a Flex trade row is stored under; None if it is skipped.

    Rows without a symbol, and summary rows (zero quantity and price), are not
    trades. Rows without an IBKR execution or trade id get a key built from their
    details. Shared with core.reconciliation so both count the same trades.
    """
    if not flex_trade.symbol or flex_trade.symbol == "nan":
        return None
    if flex_trade.quantity == 0 and flex_trade.price == 0:
        return None
    exec_id = flex_trade.exec_id or flex_trade.trade_id
    if not exec_id or exec_id.strip() == "" or exec_id == "nan":
        exec_id = f"{flex_trade.symbol}_{flex_trade.trade_date.strftime('%Y%m%d%H%M%S')}_{flex_trade.side}_{abs(flex_trade.quantity)}"
    return exec_id


def import_trades_from_flex(
    trades: List["FlexTrade"], base_currency: Optional[str] = None
) -> int:
    """Import trades from Flex Query response into database.

    Args:
        trades: List of FlexTrade objects from FlexQueryClient
        base_currency: Account base currency (from the statement)

    Returns:
        Number of trades imported (excludes duplicates)
    """
    if not trades:
        logger.info("No trades to import")
        return 0

    count = 0
    seen = set()
    with get_db_context() as db:
        for flex_trade in trades:
            exec_id = trade_exec_id(flex_trade)
            if exec_id is None:
                logger.debug(f"Skipping non-trade row for {flex_trade.symbol!r}")
                continue

            # Check if trade already exists by exec_id (in DB or this batch)
            stored = db.query(Trade).filter(Trade.exec_id == exec_id).first()
            existing = exec_id in seen or stored is not None
            seen.add(exec_id)

            strategy_id, _ = parse_order_ref(flex_trade.order_ref)
            if existing:
                # Older imports did not store the contract id: fill the link only
                if stored is not None and stored.conid is None and flex_trade.conid:
                    stored.conid = flex_trade.conid
                # Same for the strategy tag; never overwrite one (e.g. a manual tag)
                if stored is not None and stored.strategy_id is None and strategy_id:
                    stored.strategy_id = strategy_id
                    stored.order_ref = flex_trade.order_ref
                logger.debug(f"Trade {exec_id} already exists, skipping")
                continue

            # Create new trade record
            trade = Trade(
                account_id=flex_trade.account_id,
                exec_id=exec_id,
                exec_time=flex_trade.trade_date,
                symbol=flex_trade.symbol,
                sec_type=flex_trade.sec_type,
                currency=flex_trade.currency,
                side=flex_trade.side,
                shares=abs(flex_trade.quantity),
                price=flex_trade.price,
                avg_price=flex_trade.price,
                cum_qty=abs(flex_trade.quantity),
                proceeds=flex_trade.proceeds,
                commission=abs(flex_trade.commission),
                taxes=flex_trade.tax,
                cost_basis=flex_trade.cost_basis,
                realized_pnl=flex_trade.realized_pnl,
                realized_pnl_base=flex_trade.realized_pnl
                * (flex_trade.fx_rate_to_base or 1.0),
                fx_rate_to_base=flex_trade.fx_rate_to_base or 1.0,
                multiplier=flex_trade.multiplier,
                conid=flex_trade.conid,
                order_type=flex_trade.order_type,
                underlying=flex_trade.underlying_symbol,
                trade_id=flex_trade.trade_id or None,
                base_currency=base_currency or None,
                order_ref=flex_trade.order_ref or None,
                strategy_id=strategy_id,
            )

            db.add(trade)
            count += 1

        db.flush()

    logger.info(f"Imported {count} new trades from Flex Query")
    return count


def import_positions_from_flex(
    positions: List["FlexPosition"],
    account_id: Optional[str] = None,
    as_of: Optional[datetime] = None,
    section_present: bool = False,
) -> int:
    """Import positions from Flex Query response into database.

    Each statement as-of date is one position batch (core.positions). When the
    statement has an <OpenPositions> section but no rows, an empty batch is
    recorded for ``as_of``: the account held nothing that day.

    Args:
        positions: List of FlexPosition objects from FlexQueryClient
        account_id, as_of, section_present: statement account, as-of date, and
            whether it carried an <OpenPositions> section

    Returns:
        Number of positions imported/updated
    """
    if not positions and not (section_present and account_id and as_of):
        logger.info("No positions to import")
        return 0

    count = 0
    seen = set()
    with get_db_context() as db:
        if section_present and account_id and as_of:
            flex_snapshot(db, account_id, as_of)
        for flex_pos in positions:
            # Positions are point-in-time snapshots: one per (account, symbol,
            # report date), so re-importing the same statement adds nothing.
            key = (flex_pos.account_id, flex_pos.symbol, flex_pos.report_date.date())
            if key in seen:
                continue
            seen.add(key)
            snapshot_id = flex_snapshot(
                db, flex_pos.account_id, flex_pos.report_date
            ).snapshot_id
            # Match only this Flex batch (or legacy rows without one): a TWS row
            # for the same symbol and day belongs to its own batch and must not
            # keep the Flex row out (found by the A7 positions check)
            existing = (
                db.query(Position)
                .filter(
                    Position.account_id == flex_pos.account_id,
                    Position.symbol == flex_pos.symbol,
                    func.date(Position.timestamp) == flex_pos.report_date.date(),
                    or_(
                        Position.snapshot_id == snapshot_id,
                        Position.snapshot_id.is_(None),
                    ),
                )
                .first()
            )
            if existing:
                # Older imports did not store contract details: fill the links only
                if existing.snapshot_id is None:
                    existing.snapshot_id = snapshot_id
                if existing.conid is None and flex_pos.conid:
                    existing.conid = flex_pos.conid
                if existing.multiplier is None and flex_pos.multiplier:
                    existing.multiplier = flex_pos.multiplier
                continue

            position = Position(
                account_id=flex_pos.account_id,
                timestamp=flex_pos.report_date,
                symbol=flex_pos.symbol,
                sec_type=flex_pos.sec_type,
                currency=flex_pos.currency,
                exchange="",  # Not provided in Flex Query
                conid=flex_pos.conid,
                multiplier=flex_pos.multiplier,
                snapshot_id=snapshot_id,
                quantity=flex_pos.quantity,
                avg_cost=flex_pos.cost_basis_price,
                market_price=flex_pos.market_price,
                market_value=flex_pos.market_value,
                unrealized_pnl=flex_pos.unrealized_pnl,
            )

            db.add(position)
            count += 1

        db.flush()

    logger.info(f"Imported {count} new positions from Flex Query")
    return count


# ============================================================================
# Activity statement sections (EquitySummaryByReportDateInBase, CashTransaction,
# MTMPerformanceSummaryInBase)
# ============================================================================


def _midnight(dt: datetime) -> datetime:
    return dt.replace(hour=0, minute=0, second=0, microsecond=0)


def _upsert_cash_transactions(
    db: "Session",
    transactions: Iterable["FlexCashTransaction"],
    base_currency: Optional[str] = None,
) -> Dict[str, int]:
    """Upsert cash transactions keyed by (account_id, transactionID)."""
    stats = {"imported": 0, "updated": 0, "skipped": 0}
    seen = set()
    for txn in transactions:
        if not txn.transaction_id:
            # Without IBKR's id there is no stable key to dedupe on
            logger.warning(f"Skipping cash transaction without id: {txn.description}")
            stats["skipped"] += 1
            continue
        key = (txn.account_id, txn.transaction_id)
        if key in seen:
            stats["skipped"] += 1
            continue
        seen.add(key)

        values = dict(
            date_time=txn.date,
            report_date=_midnight(txn.report_date or txn.date),
            settle_date=txn.settle_date,
            type=txn.transaction_type,
            is_external_flow=txn.is_external_flow,
            description=txn.description,
            symbol=txn.symbol,
            conid=txn.conid,
            asset_category=txn.asset_category,
            currency=txn.currency,
            amount=txn.amount,
            fx_rate_to_base=txn.fx_rate_to_base,
            amount_in_base=txn.amount_in_base,
            base_currency=base_currency,
        )
        existing = (
            db.query(CashTransaction)
            .filter(
                CashTransaction.account_id == txn.account_id,
                CashTransaction.transaction_id == txn.transaction_id,
            )
            .first()
        )
        if existing:
            changed = False
            for col, val in values.items():
                if getattr(existing, col) != val:
                    setattr(existing, col, val)
                    changed = True
            stats["updated" if changed else "skipped"] += 1
        else:
            db.add(
                CashTransaction(
                    account_id=txn.account_id,
                    transaction_id=txn.transaction_id,
                    **values,
                )
            )
            stats["imported"] += 1
    db.flush()
    return stats


def _upsert_equity_summary(
    db: "Session", rows: Iterable["FlexEquitySummary"]
) -> Dict[str, Dict[str, int]]:
    """Upsert daily NAV into pnl_history and account_snapshots.

    One row per (account, reportDate at midnight) in each table. The
    pnl_history row keeps ``total_cash`` NULL: that marks it as a Flex row
    whose ``total_pnl`` is flow-adjusted (see calculate_and_update_returns).
    Cash goes to account_snapshots.total_cash_value instead.
    """
    stats = {
        "pnl": {"imported": 0, "updated": 0},
        "account_snapshots": {"imported": 0, "updated": 0},
    }
    for row in rows:
        day = _midnight(row.report_date)

        pnl = (
            db.query(PnLHistory)
            .filter(PnLHistory.account_id == row.account_id, PnLHistory.date == day)
            .first()
        )
        if pnl:
            pnl.net_liquidation = row.total
            pnl.total_cash = None
            stats["pnl"]["updated"] += 1
        else:
            db.add(
                PnLHistory(
                    account_id=row.account_id,
                    date=day,
                    net_liquidation=row.total,
                    total_cash=None,
                    realized_pnl=0.0,
                    unrealized_pnl=0.0,
                    total_pnl=0.0,  # filled by _recompute_flow_adjusted_pnl
                )
            )
            stats["pnl"]["imported"] += 1

        snap_values = dict(
            net_liquidation=row.total,
            equity=row.total,
            total_cash_value=row.cash,
            gross_position_value=row.total_long - row.total_short,
        )
        snap = (
            db.query(AccountSnapshot)
            .filter(
                AccountSnapshot.account_id == row.account_id,
                AccountSnapshot.timestamp == day,
            )
            .first()
        )
        if snap:
            for col, val in snap_values.items():
                setattr(snap, col, val)
            stats["account_snapshots"]["updated"] += 1
        else:
            db.add(
                AccountSnapshot(account_id=row.account_id, timestamp=day, **snap_values)
            )
            stats["account_snapshots"]["imported"] += 1
    db.flush()
    return stats


def _recompute_flow_adjusted_pnl(
    db: "Session", account_id: str, days: Iterable[datetime]
) -> int:
    """Set total_pnl = NAV_t - NAV_prev - external flows in (prev, t].

    Runs from DB state (not the statement alone) so the result does not
    depend on import order: the previous NAV may come from an earlier import
    and flows may fall on a weekend between two NAV days. All amounts are in
    base currency. The first NAV row of an account has no predecessor, so its
    P&L is left at 0.
    """
    days = sorted({_midnight(d) for d in days})
    if not days:
        return 0

    prev = (
        db.query(PnLHistory)
        .filter(
            PnLHistory.account_id == account_id,
            PnLHistory.date < days[0],
            PnLHistory.net_liquidation.isnot(None),
        )
        .order_by(PnLHistory.date.desc())
        .first()
    )
    rows = (
        db.query(PnLHistory)
        .filter(
            PnLHistory.account_id == account_id,
            PnLHistory.date >= days[0],
            PnLHistory.date <= days[-1],
            PnLHistory.net_liquidation.isnot(None),
        )
        .order_by(PnLHistory.date.asc())
        .all()
    )
    flows = (
        db.query(CashTransaction.report_date, CashTransaction.amount_in_base)
        .filter(
            CashTransaction.account_id == account_id,
            CashTransaction.is_external_flow.is_(True),
            CashTransaction.report_date > (prev.date if prev else days[0]),
            CashTransaction.report_date < days[-1] + timedelta(days=1),
        )
        .all()
    )

    target = set(days)
    updated = 0
    for row in rows:
        if row.date in target:
            if prev is None:
                row.total_pnl = 0.0
            else:
                net_flow = sum(amt for d, amt in flows if prev.date < d <= row.date)
                row.total_pnl = row.net_liquidation - prev.net_liquidation - net_flow
            updated += 1
        prev = row
    db.flush()
    return updated


def recompute_daily_pnl_and_returns(db: "Session", account_id: str) -> int:
    """Recompute flow-adjusted daily P&L and stored returns over the whole history.

    Needed after rows are removed from pnl_history (e.g. the A1 migration that moved
    intraday TWS readings out): each day's P&L chains onto the previous remaining
    close. Returns the number of NAV rows recomputed.
    """
    days = [
        row[0]
        for row in db.query(PnLHistory.date)
        .filter(
            PnLHistory.account_id == account_id,
            PnLHistory.net_liquidation.isnot(None),
        )
        .all()
    ]
    count = _recompute_flow_adjusted_pnl(db, account_id, days)
    calculate_and_update_returns(account_id, db)
    db.flush()
    return count


def _replace_mtm_performance(
    db: "Session",
    rows: Iterable["FlexMTMPerformance"],
    account_id: str,
    from_date: datetime,
    to_date: datetime,
    base_currency: Optional[str] = None,
) -> Dict[str, int]:
    """Replace the MTM performance rows of one statement period.

    Returns ``imported`` (rows new to the period) and ``updated`` (rows that
    replaced an existing row with the same key).
    """
    from_day, to_day = _midnight(from_date), _midnight(to_date)
    period = db.query(MTMPerformanceSummary).filter(
        MTMPerformanceSummary.account_id == account_id,
        MTMPerformanceSummary.from_date == from_day,
        MTMPerformanceSummary.to_date == to_day,
    )
    old_keys = {key for (key,) in period.with_entities(MTMPerformanceSummary.row_key)}
    period.delete(synchronize_session=False)
    seen: set = set()
    for r in rows:
        row_key = r.conid or r.description or r.symbol
        if row_key in seen:
            logger.warning(
                f"Duplicate MTM performance row for {row_key}; keeping first"
            )
            continue
        seen.add(row_key)
        db.add(
            MTMPerformanceSummary(
                account_id=r.account_id or account_id,
                from_date=from_day,
                to_date=to_day,
                row_key=row_key,
                symbol=r.symbol,
                description=r.description,
                conid=r.conid or None,
                asset_category=r.asset_category or None,
                underlying_symbol=r.underlying_symbol,
                base_currency=base_currency,
                prev_close_quantity=r.prev_close_quantity,
                prev_close_price=r.prev_close_price,
                close_quantity=r.close_quantity,
                close_price=r.close_price,
                transaction_mtm=r.transaction_mtm,
                prior_open_mtm=r.prior_open_mtm,
                commissions=r.commissions,
                other=r.other,
                total=r.total,
                total_with_accruals=r.total_with_accruals,
            )
        )
    db.flush()
    return {"imported": len(seen - old_keys), "updated": len(seen & old_keys)}


def import_activity_sections(result: "FlexQueryResult") -> dict:
    """Import NAV, cash transactions and MTM performance from a statement.

    Idempotent: re-importing the same statement updates rows in place and
    adds nothing. Order matters inside one transaction: cash flows land first
    so the daily P&L can strip them out of the NAV change.
    """
    stats: dict = {
        "cash_transactions": {"imported": 0, "updated": 0, "skipped": 0},
        "pnl": {"imported": 0, "updated": 0},
        "account_snapshots": {"imported": 0, "updated": 0},
        "mtm_performance": {"imported": 0, "updated": 0},
    }
    if not (
        result.cash_transactions or result.equity_summary or result.mtm_performance
    ):
        return stats

    base = result.base_currency
    with get_db_context() as db:
        if result.cash_transactions:
            stats["cash_transactions"] = _upsert_cash_transactions(
                db, result.cash_transactions, base
            )

        if result.equity_summary:
            stats.update(_upsert_equity_summary(db, result.equity_summary))
            by_account: Dict[str, List[datetime]] = {}
            for row in result.equity_summary:
                by_account.setdefault(row.account_id, []).append(row.report_date)
            for acct, days in by_account.items():
                _recompute_flow_adjusted_pnl(db, acct, days)
                calculate_and_update_returns(acct, db)

        if result.mtm_performance:
            stats["mtm_performance"] = _replace_mtm_performance(
                db,
                result.mtm_performance,
                result.account_id,
                result.from_date,
                result.to_date,
                base,
            )

    logger.info(f"Imported activity sections for {result.account_id}: {stats}")
    return stats


def import_flex_query_result(result: "FlexQueryResult") -> dict:
    """Import all data from a Flex Query result.

    Args:
        result: FlexQueryResult from FlexQueryClient

    Returns:
        Dictionary with counts of imported items
    """
    trades_count = import_trades_from_flex(
        result.trades, base_currency=result.base_currency
    )
    positions_count = import_positions_from_flex(
        result.positions,
        account_id=result.account_id,
        as_of=result.to_date,
        section_present=result.has_positions_section,
    )
    sections = import_activity_sections(result)
    with get_db_context() as db:
        fx_count = upsert_fx_rates(db, result.conversion_rates)
        instrument_stats = upsert_instruments(db, result.instruments, source="flex")

    # Statements without daily NAV rows: fall back to one closing-NAV row
    pnl_count = sections["pnl"]["imported"]
    if not result.equity_summary and result.net_liquidation is not None:
        with get_db_context() as db:
            day = _midnight(result.to_date)
            existing = (
                db.query(PnLHistory)
                .filter(
                    PnLHistory.account_id == result.account_id,
                    PnLHistory.date >= day,
                    PnLHistory.date < day + timedelta(days=1),
                )
                .first()
            )

            if not existing:
                db.add(
                    PnLHistory(
                        account_id=result.account_id,
                        date=result.to_date,
                        realized_pnl=0.0,  # Not directly available from summary
                        unrealized_pnl=0.0,
                        total_pnl=0.0,
                        net_liquidation=result.net_liquidation,
                        total_cash=result.total_cash,
                    )
                )
                db.flush()
                pnl_count = 1

    reconciliation = reconcile_import(result)

    return {
        "trades_imported": trades_count,
        "positions_imported": positions_count,
        "pnl_records_imported": pnl_count,
        "cash_transactions_imported": sections["cash_transactions"]["imported"],
        "mtm_performance_rows": sections["mtm_performance"]["imported"],
        "fx_rates_imported": fx_count,
        "instruments_imported": instrument_stats["inserted"],
        "sections": sections,
        "account_id": result.account_id,
        "base_currency": result.base_currency,
        "from_date": result.from_date.isoformat(),
        "to_date": result.to_date.isoformat(),
        "reconciliation": reconciliation,
    }


def reconcile_import(result: "FlexQueryResult") -> Optional[dict]:
    """Run the reconciliation checks (core.reconciliation) on an imported statement.

    Runs after the import is committed and never raises: a failure here is logged
    and leaves the import as it is.
    """
    # Imported here: core.reconciliation imports this module
    from core.reconciliation import run_reconciliation

    try:
        with get_db_context() as db:
            return run_reconciliation(db, result)
    except Exception:
        logger.exception("Reconciliation after Flex import failed")
        return None


def import_flex_xml_file(path: str) -> dict:
    """Parse a saved Flex XML statement and import it (no API call)."""
    from core.flex_query_client import FlexQueryClient

    text = Path(path).read_text(encoding="utf-8")
    result = FlexQueryClient(token="").parse_statement(text)
    result.saved_file_path = str(path)
    return import_flex_query_result(result)


if __name__ == "__main__":
    import json
    import sys

    from core.database import init_db

    logging.basicConfig(level=logging.INFO)
    if len(sys.argv) != 2:
        sys.exit("usage: python -m core.flex_importer <statement.xml>")
    init_db()
    stats = import_flex_xml_file(sys.argv[1])
    # Counts only; amounts stay in the DB
    print(json.dumps({k: v for k, v in stats.items() if k != "account_id"}, indent=2))
