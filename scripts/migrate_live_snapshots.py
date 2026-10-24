"""One-off migration (plan A1): move intraday TWS rows out of the end-of-day tables.

Older code wrote TWS readings (every ~15 min and on each Refresh) into ``pnl_history``
and ``account_snapshots``, mixing them with the one-per-day Flex rows that returns are
computed from. This copies every non-midnight row into ``live_snapshots`` (source
``tws_legacy``, exempt from pruning), deletes it from the end-of-day table, then
recomputes the flow-adjusted daily P&L and stored returns (previously chained through
the intraday rows), in one transaction. Idempotent. Back up the database first.

Prints counts only.

Usage:
  PYTHONPATH=. python scripts/migrate_live_snapshots.py --dry-run
  PYTHONPATH=. python scripts/migrate_live_snapshots.py
"""

import argparse
import json
import sys

from sqlalchemy import func


def _rows_per_day(db, model, column) -> int:
    """Largest number of rows on any one calendar day (1 = clean daily series)."""
    counts = (
        db.query(func.count())
        .select_from(model)
        .group_by(model.account_id, func.date(column))
        .all()
    )
    return max((c[0] for c in counts), default=0)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument(
        "--dry-run", action="store_true", help="count rows to move; change nothing"
    )
    args = parser.parse_args(argv)

    from core.database import get_db_context, init_db
    from core.flex_importer import recompute_daily_pnl_and_returns
    from core.live_snapshots import move_intraday_rows_to_live
    from core.models import AccountSnapshot, PnLHistory

    init_db()  # creates live_snapshots if missing
    with get_db_context() as db:
        moved = move_intraday_rows_to_live(db, dry_run=args.dry_run)
        verb = "would move" if args.dry_run else "moved"
        print(f"{verb}: {json.dumps(moved)}")
        if not args.dry_run:
            # Daily P&L / returns were chained through the removed intraday rows
            accounts = [r[0] for r in db.query(PnLHistory.account_id).distinct()]
            recomputed = sum(
                recompute_daily_pnl_and_returns(db, acct) for acct in accounts
            )
            print(f"recomputed daily P&L and returns on {recomputed} NAV rows")
            print(
                "max rows per account-day after: "
                + json.dumps(
                    {
                        "pnl_history": _rows_per_day(db, PnLHistory, PnLHistory.date),
                        "account_snapshots": _rows_per_day(
                            db, AccountSnapshot, AccountSnapshot.timestamp
                        ),
                    }
                )
            )
    return 0


if __name__ == "__main__":
    sys.exit(main())
