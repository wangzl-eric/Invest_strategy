"""Position snapshots: holdings are read as whole batches, never "latest row per symbol".

Each TWS fetch and each Flex statement's as-of date is one batch
(``position_snapshots`` header + the ``positions`` rows tagged with its id), so a
closed position simply is not in the next batch.

Which batch is shown (owner decisions, dashboard plan A5, 2026-10-18):

* default — the newest, labelled: a TWS batch from a calendar day after the last
  Flex statement (``tws_provisional``), else the latest Flex batch (``flex``);
* ``as_of=<date>`` — the latest Flex batch on or before that date.

Rules:

* an empty TWS fetch records **no** batch: right after connecting TWS can report an
  empty portfolio before account updates arrive; the next Flex statement (which is
  authoritative) records an empty batch if the account really holds nothing;
* ``tws`` batches are pruned after ``LIVE_RETENTION_DAYS`` (rows included);
  ``flex`` and ``tws_legacy`` batches are kept.
"""

from datetime import date, datetime, time, timedelta
from typing import Dict, List, Optional, Tuple

from sqlalchemy import desc

from core.live_snapshots import LIVE_RETENTION_DAYS
from core.models import Position, PositionSnapshot

SOURCE_FLEX = "flex"
SOURCE_TWS = "tws"
SOURCE_TWS_LEGACY = "tws_legacy"
LEGACY_BATCH_GAP_SECONDS = 5


def _midnight(value) -> datetime:
    day = value.date() if isinstance(value, datetime) else value
    return datetime.combine(day, time(0, 0))


def flex_snapshot(db, account_id: str, report_date) -> PositionSnapshot:
    """Get or create the Flex batch for an account's statement as-of date."""
    taken_at = _midnight(report_date)
    snapshot_id = f"flex:{account_id}:{taken_at:%Y%m%d}"
    snap = (
        db.query(PositionSnapshot)
        .filter(PositionSnapshot.snapshot_id == snapshot_id)
        .first()
    )
    if snap is None:
        snap = PositionSnapshot(
            snapshot_id=snapshot_id,
            account_id=account_id,
            taken_at=taken_at,
            source=SOURCE_FLEX,
        )
        db.add(snap)
        db.flush()
    return snap


def new_tws_snapshot(
    db, account_id: str, taken_at: Optional[datetime] = None
) -> PositionSnapshot:
    """Create a TWS batch and prune this account's expired TWS batches."""
    taken_at = taken_at or datetime.utcnow()
    snap = PositionSnapshot(
        snapshot_id=f"tws:{account_id}:{taken_at:%Y%m%dT%H%M%S%f}",
        account_id=account_id,
        taken_at=taken_at,
        source=SOURCE_TWS,
    )
    db.add(snap)
    cutoff = taken_at - timedelta(days=LIVE_RETENTION_DAYS)
    expired = [
        s.snapshot_id
        for s in db.query(PositionSnapshot.snapshot_id).filter(
            PositionSnapshot.account_id == account_id,
            PositionSnapshot.source == SOURCE_TWS,
            PositionSnapshot.taken_at < cutoff,
        )
    ]
    if expired:
        db.query(Position).filter(Position.snapshot_id.in_(expired)).delete(
            synchronize_session=False
        )
        db.query(PositionSnapshot).filter(
            PositionSnapshot.snapshot_id.in_(expired)
        ).delete(synchronize_session=False)
    db.flush()
    return snap


def _latest(db, account_id: Optional[str], sources, before=None):
    q = db.query(PositionSnapshot).filter(PositionSnapshot.source.in_(sources))
    if account_id:
        q = q.filter(PositionSnapshot.account_id == account_id)
    if before is not None:
        q = q.filter(PositionSnapshot.taken_at <= before)
    return q.order_by(desc(PositionSnapshot.taken_at)).first()


def choose_snapshot(
    db, account_id: Optional[str] = None, as_of: Optional[date] = None
) -> Tuple[Optional[PositionSnapshot], Optional[str]]:
    """(batch, label) to show; label is "flex" or "tws_provisional"."""
    if as_of is not None:
        snap = _latest(db, account_id, [SOURCE_FLEX], before=_midnight(as_of))
        return snap, (SOURCE_FLEX if snap else None)
    flex = _latest(db, account_id, [SOURCE_FLEX])
    live = _latest(db, account_id or (flex.account_id if flex else None), [SOURCE_TWS])
    if live is not None and (
        flex is None or live.taken_at.date() > flex.taken_at.date()
    ):
        return live, "tws_provisional"
    return flex, (SOURCE_FLEX if flex else None)


def latest_positions(
    db, account_id: Optional[str] = None, as_of: Optional[date] = None
) -> Tuple[Optional[PositionSnapshot], Optional[str], List[Position]]:
    """The holdings to show: (batch, label, its position rows)."""
    snap, label = choose_snapshot(db, account_id, as_of)
    if snap is None:
        return None, None, []
    rows = (
        db.query(Position)
        .filter(Position.snapshot_id == snap.snapshot_id)
        .order_by(Position.symbol)
        .all()
    )
    return snap, label, rows


def assign_legacy_snapshots(db, dry_run: bool = False) -> Dict[str, int]:
    """One-off: put pre-A5 position rows (snapshot_id NULL) into batches.

    Midnight rows are Flex rows -> one ``flex`` batch per account and date. Other
    rows are TWS fetches -> consecutive rows of an account less than
    ``LEGACY_BATCH_GAP_SECONDS`` apart form one ``tws_legacy`` batch. Idempotent.
    """
    rows = (
        db.query(Position)
        .filter(Position.snapshot_id.is_(None))
        .order_by(Position.account_id, Position.timestamp)
        .all()
    )
    flex_rows = [r for r in rows if r.timestamp.time() == time(0, 0)]
    tws_rows = [r for r in rows if r.timestamp.time() != time(0, 0)]

    flex_keys = {(r.account_id, r.timestamp.date()) for r in flex_rows}
    batches: List[List[Position]] = []
    for r in tws_rows:
        last = batches[-1][-1] if batches else None
        if (
            last is not None
            and last.account_id == r.account_id
            and (r.timestamp - last.timestamp).total_seconds()
            < LEGACY_BATCH_GAP_SECONDS
        ):
            batches[-1].append(r)
        else:
            batches.append([r])
    stats = {
        "flex_batches": len(flex_keys),
        "flex_rows": len(flex_rows),
        "tws_legacy_batches": len(batches),
        "tws_legacy_rows": len(tws_rows),
    }
    if dry_run:
        return stats

    for r in flex_rows:
        r.snapshot_id = flex_snapshot(db, r.account_id, r.timestamp).snapshot_id
    for batch in batches:
        first = batch[0]
        snap = PositionSnapshot(
            snapshot_id=f"tws_legacy:{first.account_id}:{first.timestamp:%Y%m%dT%H%M%S%f}",
            account_id=first.account_id,
            taken_at=first.timestamp,
            source=SOURCE_TWS_LEGACY,
        )
        db.add(snap)
        for r in batch:
            r.snapshot_id = snap.snapshot_id
    db.flush()
    return stats
