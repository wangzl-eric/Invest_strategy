"""Backfill the full IBKR account history from the Flex activity query (plan P0.2).

The Flex Web Service accepts a date-range override (``fd``/``td``) of at most 365 days, so the
history is fetched in consecutive windows of <= 365 days through the same activity query the
dashboard uses, saved as raw XML, and imported with ``core.flex_importer.import_flex_xml_file``
(idempotent: re-importing a window adds nothing).

Safety rules (IBKR locks the account's Flex access for hours after repeated failures, error 1025):
  * one SendRequest per window, never retried; any Flex error stops the run
  * a pause between windows (default 15 s; IBKR allows 10 requests/minute)
  * windows already saved on disk are not fetched again, so a stopped run resumes where it left off

Output: data/flex_reports/backfill/<query_id>/<from>_<to>.xml (gitignored — real account data).
Prints counts only, never account IDs or amounts.

Usage:
  PYTHONPATH=. python scripts/backfill_flex_history.py --dry-run
  PYTHONPATH=. python scripts/backfill_flex_history.py --start 2025-01-01
  PYTHONPATH=. python scripts/backfill_flex_history.py --import-only
"""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
import sys
import time
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import List, Optional, Tuple

PROJECT_ROOT = Path(__file__).resolve().parent.parent
BACKFILL_DIR = PROJECT_ROOT / "data" / "flex_reports" / "backfill"

# Default start of the backfill; set --start to the account opening date
DEFAULT_START = date(2025, 1, 1)

logger = logging.getLogger("backfill_flex_history")


def chunk_windows(
    start: date, end: date, max_days: int = 365
) -> List[Tuple[date, date]]:
    """Split [start, end] into consecutive, non-overlapping inclusive windows of <= max_days."""
    if start > end:
        raise ValueError(f"start {start} is after end {end}")
    windows = []
    cursor = start
    while cursor <= end:
        window_end = min(cursor + timedelta(days=max_days - 1), end)
        windows.append((cursor, window_end))
        cursor = window_end + timedelta(days=1)
    return windows


def window_path(query_id: str, window: Tuple[date, date]) -> Path:
    from_date, to_date = window
    return BACKFILL_DIR / query_id / f"{from_date:%Y%m%d}_{to_date:%Y%m%d}.xml"


def default_activity_query_id() -> Optional[str]:
    """First configured Flex query of type 'activity'."""
    from core.config import settings

    for query in settings.flex_query.get_all_queries():
        if query.type == "activity":
            return query.id
    return None


def fetch_window(client, query_id: str, window: Tuple[date, date], path: Path) -> None:
    """Fetch one window (single attempt) and save the raw XML."""
    from_date, to_date = window
    result = asyncio.run(
        client.fetch_statement(
            query_id,
            query_name="backfill",
            save_raw=False,
            from_date=from_date,
            to_date=to_date,
        )
    )
    if not result.raw_xml or not result.raw_xml.lstrip().startswith("<"):
        raise RuntimeError(f"window {from_date}..{to_date}: response is not XML")
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".xml.part")
    tmp.write_text(result.raw_xml, encoding="utf-8")
    tmp.replace(path)


def run(args: argparse.Namespace) -> int:
    from core.flex_query_client import FlexQueryClient, FlexQueryError

    query_id = args.query_id or default_activity_query_id()
    if not query_id:
        logger.error("No activity query configured; pass --query-id")
        return 2

    windows = chunk_windows(args.start, args.end)
    paths = [window_path(query_id, w) for w in windows]

    print(f"query {query_id}: {len(windows)} window(s) {args.start} .. {args.end}")
    for (from_date, to_date), path in zip(windows, paths):
        state = "saved" if path.exists() else "to fetch"
        print(f"  {from_date} .. {to_date}  [{state}]")
    if args.dry_run:
        return 0

    if not args.import_only:
        from core.config import settings

        if not settings.flex_query.token:
            logger.error("FLEX_TOKEN is not set (.env)")
            return 2
        client = FlexQueryClient(token=settings.flex_query.token)
        fetched = 0
        for window, path in zip(windows, paths):
            if path.exists() and not args.refetch:
                continue
            if fetched:
                time.sleep(args.pause)
            print(f"fetching {window[0]} .. {window[1]} ...", flush=True)
            try:
                fetch_window(client, query_id, window, path)
            except FlexQueryError as exc:
                print(
                    f"STOPPED: IBKR error {exc.error_code}: {exc.message}\n"
                    "Saved windows are kept; rerun later to resume. Do not retry in a loop "
                    "(repeated failures lock Flex access for hours, error 1025)."
                )
                return 1
            fetched += 1

    if args.no_import:
        return 0

    from core.database import init_db
    from core.flex_importer import import_flex_xml_file

    init_db()
    totals: dict = {}
    for window, path in zip(windows, paths):
        if not path.exists():
            print(f"  {window[0]} .. {window[1]}: not on disk, skipped")
            continue
        stats = import_flex_xml_file(str(path))
        counts = {k: v for k, v in stats.items() if isinstance(v, int)}
        for key, value in counts.items():
            totals[key] = totals.get(key, 0) + value
        print(f"  {window[0]} .. {window[1]}: {json.dumps(counts)}")
    print(f"imported totals: {json.dumps(totals)}")
    return 0


def _parse_date(text: str) -> date:
    return datetime.strptime(text, "%Y-%m-%d").date()


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--start", type=_parse_date, default=DEFAULT_START)
    parser.add_argument(
        "--end",
        type=_parse_date,
        default=date.today() - timedelta(days=1),
        help="last statement date (default: yesterday; today's statement is incomplete)",
    )
    parser.add_argument("--query-id", help="default: the configured activity query")
    parser.add_argument(
        "--pause", type=float, default=15.0, help="seconds between windows"
    )
    parser.add_argument(
        "--dry-run", action="store_true", help="list windows only; no network, no DB"
    )
    parser.add_argument(
        "--import-only", action="store_true", help="import saved windows; no network"
    )
    parser.add_argument("--no-import", action="store_true", help="fetch and save only")
    parser.add_argument(
        "--refetch", action="store_true", help="fetch windows even if already saved"
    )
    args = parser.parse_args(argv)
    if args.import_only and args.no_import:
        parser.error("--import-only and --no-import are mutually exclusive")

    logging.basicConfig(level=logging.WARNING, format="%(levelname)s %(message)s")
    return run(args)


if __name__ == "__main__":
    sys.exit(main())
