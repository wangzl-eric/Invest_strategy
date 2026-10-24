"""Intraday (live) account readings, kept apart from the end-of-day history.

The end-of-day tables (``pnl_history``, ``account_snapshots``) hold one Flex row per
account per report date at midnight; returns and every historical chart read them.
TWS / IB Gateway readings are provisional and go to ``live_snapshots`` instead:

* ``record_live_snapshot`` writes one reading and prunes ``tws`` rows older than
  ``LIVE_RETENTION_DAYS``;
* ``latest_live_snapshot`` returns the newest reading that has a given field;
* ``move_intraday_rows_to_live`` is the one-off migration of the intraday rows that
  older code wrote into the end-of-day tables (kept as ``tws_legacy``, never pruned);
* ``choose_account_summary`` picks what the account card shows: a live reading newer
  than the last Flex close (``tws_provisional``), else the Flex close (``flex``).
"""

from datetime import datetime, time, timedelta
from typing import Any, Dict, Optional

from sqlalchemy import desc
from sqlalchemy.orm import Session

from core.models import AccountSnapshot, LiveSnapshot, PnLHistory

LIVE_RETENTION_DAYS = 30
SOURCE_TWS = "tws"
SOURCE_TWS_LEGACY = "tws_legacy"


def record_live_snapshot(
    db: Session,
    account_id: str,
    timestamp: Optional[datetime] = None,
    **values: Any,
) -> LiveSnapshot:
    """Store one TWS reading and prune this account's expired ``tws`` rows."""
    timestamp = timestamp or datetime.utcnow()
    snapshot = LiveSnapshot(
        account_id=account_id, timestamp=timestamp, source=SOURCE_TWS, **values
    )
    db.add(snapshot)
    cutoff = timestamp - timedelta(days=LIVE_RETENTION_DAYS)
    db.query(LiveSnapshot).filter(
        LiveSnapshot.account_id == account_id,
        LiveSnapshot.source == SOURCE_TWS,
        LiveSnapshot.timestamp < cutoff,
    ).delete(synchronize_session=False)
    db.flush()
    return snapshot


def latest_live_snapshot(
    db: Session, account_id: Optional[str] = None, field: str = "net_liquidation"
) -> Optional[LiveSnapshot]:
    """Newest reading (any account if ``account_id`` is None) with ``field`` set."""
    query = db.query(LiveSnapshot).filter(getattr(LiveSnapshot, field).isnot(None))
    if account_id:
        query = query.filter(LiveSnapshot.account_id == account_id)
    return query.order_by(desc(LiveSnapshot.timestamp)).first()


def _is_intraday(value: Optional[datetime]) -> bool:
    """End-of-day rows are stamped exactly at midnight; anything else is intraday."""
    return value is not None and value.time() != time(0, 0)


def move_intraday_rows_to_live(db: Session, dry_run: bool = False) -> Dict[str, int]:
    """Move intraday rows out of the end-of-day tables into ``live_snapshots``.

    Copies each non-midnight ``pnl_history`` / ``account_snapshots`` row into
    ``live_snapshots`` (source ``tws_legacy``) and deletes the original, in the
    caller's transaction. Idempotent: a second run finds nothing to move.
    """
    # Filtered in Python: portable across SQLite / PostgreSQL, and the tables are small
    pnl_rows = [r for r in db.query(PnLHistory).all() if _is_intraday(r.date)]
    snap_rows = [
        r for r in db.query(AccountSnapshot).all() if _is_intraday(r.timestamp)
    ]
    stats = {"pnl_history": len(pnl_rows), "account_snapshots": len(snap_rows)}
    if dry_run:
        return stats

    for row in pnl_rows:
        db.add(
            LiveSnapshot(
                account_id=row.account_id,
                timestamp=row.date,
                source=SOURCE_TWS_LEGACY,
                net_liquidation=row.net_liquidation,
                total_cash=row.total_cash,
                realized_pnl=row.realized_pnl,
                unrealized_pnl=row.unrealized_pnl,
                total_pnl=row.total_pnl,
            )
        )
        db.delete(row)
    for row in snap_rows:
        db.add(
            LiveSnapshot(
                account_id=row.account_id,
                timestamp=row.timestamp,
                source=SOURCE_TWS_LEGACY,
                net_liquidation=row.net_liquidation,
                total_cash=row.total_cash_value,
                buying_power=row.buying_power,
                gross_position_value=row.gross_position_value,
                available_funds=row.available_funds,
                excess_liquidity=row.excess_liquidity,
            )
        )
        db.delete(row)
    db.flush()
    return stats


def choose_account_summary(
    eod: Optional[AccountSnapshot], live: Optional[LiveSnapshot]
) -> Optional[Dict[str, Any]]:
    """Account card values: live if it is from after the last Flex close, else Flex.

    A Flex row is stamped at midnight of its report date and covers that whole
    day, so a live reading only supersedes it from the next calendar day on.
    """
    use_live = live is not None and (
        eod is None or live.timestamp.date() > eod.timestamp.date()
    )
    if use_live:
        return {
            "account_id": live.account_id,
            "timestamp": live.timestamp,
            "total_cash_value": live.total_cash,
            "net_liquidation": live.net_liquidation,
            "buying_power": live.buying_power,
            "gross_position_value": live.gross_position_value,
            "available_funds": live.available_funds,
            "excess_liquidity": live.excess_liquidity,
            "equity": live.net_liquidation,
            "source": "tws_provisional",
        }
    if eod is None:
        return None
    return {
        "account_id": eod.account_id,
        "timestamp": eod.timestamp,
        "total_cash_value": eod.total_cash_value,
        "net_liquidation": eod.net_liquidation,
        "buying_power": eod.buying_power,
        "gross_position_value": eod.gross_position_value,
        "available_funds": eod.available_funds,
        "excess_liquidity": eod.excess_liquidity,
        "equity": eod.equity,
        "source": "flex",
    }
