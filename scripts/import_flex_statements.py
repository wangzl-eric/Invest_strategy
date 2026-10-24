"""Import Flex activity statements downloaded from Client Portal (plan P0.2: history backfill).

The Flex Web Service only serves the query's saved period (at most the last 365 days): its
date-range override (fd/td) returned error 1001 on every request for this account, so history
older than that is downloaded once by hand — Client Portal → Flex Queries → Run with a custom
date range, XML format — and imported here.

Each file must be an XML activity statement. Its period is read from the statement itself, files
are imported oldest first (daily NAV P&L chains onto the previous day), and re-importing the same
or an overlapping statement adds nothing (``core.flex_importer`` upserts by key).

Prints dates and counts only — never account IDs or amounts. Keep downloaded statements out of
git: they hold real account data (save them under the gitignored data/flex_reports/).

Usage:
  PYTHONPATH=. python scripts/import_flex_statements.py ~/Downloads/statement.xml --dry-run
  PYTHONPATH=. python scripts/import_flex_statements.py ~/Downloads/2025.xml data/flex_reports/x.xml
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path
from typing import List, Optional, Tuple

logger = logging.getLogger("import_flex_statements")


class StatementError(ValueError):
    """The file is not a usable Flex XML activity statement."""


def load_statement(path: Path):
    """Read and parse one downloaded statement, rejecting anything that is not one."""
    from core.flex_query_client import FlexQueryClient

    if not path.is_file():
        raise StatementError(f"{path}: file not found")
    text = path.read_text(encoding="utf-8", errors="replace").lstrip()
    if not text.startswith("<FlexQueryResponse"):
        raise StatementError(
            f"{path}: not a Flex XML statement (download the query in XML format)"
        )
    if "<ErrorCode>" in text[:2000]:
        raise StatementError(f"{path}: IBKR error response, not a statement")
    result = FlexQueryClient(token="").parse_statement(text)
    if result.from_date is None or result.to_date is None:
        raise StatementError(f"{path}: statement has no fromDate/toDate")
    result.saved_file_path = str(path)
    return result


def summarize(result) -> dict:
    """Section counts for one parsed statement (no amounts)."""
    return {
        "trades": len(result.trades),
        "positions": len(result.positions),
        "nav_days": len(result.equity_summary),
        "cash_transactions": len(result.cash_transactions),
        "mtm_rows": len(result.mtm_performance),
    }


def run(paths: List[Path], dry_run: bool = False) -> int:
    loaded: List[Tuple[Path, object]] = []
    for path in paths:
        try:
            loaded.append((path, load_statement(path)))
        except StatementError as exc:
            print(f"ERROR {exc}")
            return 2

    loaded.sort(key=lambda item: item[1].from_date)
    for path, result in loaded:
        print(
            f"{path.name}: {result.from_date:%Y-%m-%d} .. {result.to_date:%Y-%m-%d} "
            f"{json.dumps(summarize(result))}"
        )
    if dry_run:
        return 0

    from core.database import init_db
    from core.flex_importer import import_flex_query_result

    init_db()
    totals: dict = {}
    for path, result in loaded:
        stats = import_flex_query_result(result)
        counts = {k: v for k, v in stats.items() if isinstance(v, int)}
        for key, value in counts.items():
            totals[key] = totals.get(key, 0) + value
        print(f"imported {path.name}: {json.dumps(counts)}")
    print(f"totals: {json.dumps(totals)}")
    return 0


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument(
        "files", nargs="+", type=Path, help="Flex XML statements to import"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="parse and show each statement's period and counts; no DB writes",
    )
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s %(message)s")
    return run([p.expanduser() for p in args.files], dry_run=args.dry_run)


if __name__ == "__main__":
    sys.exit(main())
