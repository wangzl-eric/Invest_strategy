"""One-off migration (plan A5): put pre-batch position rows into position snapshots.

Before A5 every reader took "the latest row per symbol", so a closed position kept
showing. Rows are now read per batch (core.positions). This tags the existing rows:
midnight rows -> one ``flex`` batch per account and report date; TWS rows -> one
``tws_legacy`` batch per fetch (rows a few seconds apart). Nothing is deleted;
idempotent. Back up the database first.

Prints counts only.

Usage:
  PYTHONPATH=. python scripts/migrate_position_snapshots.py --dry-run
  PYTHONPATH=. python scripts/migrate_position_snapshots.py
"""

import argparse
import json
import sys


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument(
        "--dry-run", action="store_true", help="count batches; change nothing"
    )
    args = parser.parse_args(argv)

    from core.database import get_db_context, init_db
    from core.positions import assign_legacy_snapshots, choose_snapshot

    init_db()  # position_snapshots table, positions.snapshot_id column
    with get_db_context() as db:
        stats = assign_legacy_snapshots(db, dry_run=args.dry_run)
        print(f"{'would assign' if args.dry_run else 'assigned'}: {json.dumps(stats)}")
        if not args.dry_run:
            snap, label = choose_snapshot(db)
            if snap is not None:
                print(
                    f"/positions now shows: {label} batch as of {snap.taken_at:%Y-%m-%d}"
                )
    return 0


if __name__ == "__main__":
    sys.exit(main())
