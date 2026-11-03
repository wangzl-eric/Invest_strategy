"""Manual strategy tags for trades (dashboard plan B2).

Trades placed by the execution runner are tagged from their IBKR order reference
(core.strategy_tags, plan B1). Everything else — historical and discretionary
trades — is tagged here, from this CLI or the History tab's Strategy column
(``PATCH /api/trades/{id}/strategy``). An untagged trade reads as ``discretionary``.

    python -m dashboard.backend.tags summary
    python -m dashboard.backend.tags list --symbol SPY --from 2026-01-01 --source default
    python -m dashboard.backend.tags set my_book --symbol SPY --from 2026-01-01 --dry-run
    python -m dashboard.backend.tags clear --exec-id 0000e0d5.0001.01.01

``set`` and ``clear`` need a selector, so a bare command cannot retag every trade.
A trade whose order carried a different strategy is skipped unless ``--force``: the
order reference is what was actually sent. Output never includes the account id.
"""

import argparse
import sys
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Iterable, List, Optional, Sequence, Tuple

from sqlalchemy.orm import Session

from core.models import Trade
from core.strategy_tags import (
    SOURCE_DEFAULT,
    effective_strategy,
    parse_order_ref,
    strategy_source,
    validate_strategy_id,
)


@dataclass
class TagResult:
    """Outcome of a set / clear over a selection of trades."""

    changed: int = 0
    unchanged: int = 0
    skipped: int = 0  # order reference names another strategy, no --force


def select_trades(
    db: Session,
    *,
    exec_ids: Optional[Sequence[str]] = None,
    symbol: Optional[str] = None,
    start: Optional[datetime] = None,
    end: Optional[datetime] = None,
    account_id: Optional[str] = None,
) -> List[Trade]:
    """Trades matching every given filter, oldest first. ``end`` is inclusive of the day."""
    query = db.query(Trade)
    if exec_ids:
        query = query.filter(Trade.exec_id.in_(exec_ids))
    if symbol:
        query = query.filter(Trade.symbol == symbol)
    if start:
        query = query.filter(Trade.exec_time >= start)
    if end:
        query = query.filter(Trade.exec_time < end + timedelta(days=1))
    if account_id:
        query = query.filter(Trade.account_id == account_id)
    return query.order_by(Trade.exec_time, Trade.id).all()


def source_of(trade: Trade) -> str:
    return strategy_source(trade.strategy_id, trade.order_ref)


def set_strategy(
    trades: Iterable[Trade], strategy_id: str, *, force: bool = False
) -> TagResult:
    """Tag ``trades``; the caller commits. ValueError on an invalid ``strategy_id``."""
    strategy_id = validate_strategy_id(strategy_id)
    result = TagResult()
    for trade in trades:
        from_order = parse_order_ref(trade.order_ref)[0]
        if trade.strategy_id == strategy_id:
            result.unchanged += 1
        elif from_order and from_order != strategy_id and not force:
            result.skipped += 1
        else:
            trade.strategy_id = strategy_id
            result.changed += 1
    return result


def clear_strategy(trades: Iterable[Trade]) -> TagResult:
    """Drop manual tags: back to the order's own tag, else untagged. Caller commits."""
    result = TagResult()
    for trade in trades:
        original = parse_order_ref(trade.order_ref)[0]
        if trade.strategy_id == original:
            result.unchanged += 1
        else:
            trade.strategy_id = original
            result.changed += 1
    return result


def summarize(trades: Iterable[Trade]) -> List[Tuple[str, str, int]]:
    """``(strategy, source, trade count)`` rows; each trade is in exactly one row."""
    counts = Counter((effective_strategy(t.strategy_id), source_of(t)) for t in trades)
    return [(strategy, source, n) for (strategy, source), n in sorted(counts.items())]


def _parse_date(value: str) -> datetime:
    return datetime.strptime(value, "%Y-%m-%d")


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m dashboard.backend.tags",
        description="Manual strategy tags for trades (default: discretionary).",
    )
    filters = argparse.ArgumentParser(add_help=False)
    filters.add_argument("--exec-id", action="append", dest="exec_ids")
    filters.add_argument("--symbol")
    filters.add_argument("--from", dest="start", type=_parse_date, metavar="YYYY-MM-DD")
    filters.add_argument("--to", dest="end", type=_parse_date, metavar="YYYY-MM-DD")
    filters.add_argument("--account", dest="account_id")
    filters.add_argument(
        "--source",
        choices=["default", "manual", "order_ref"],
        help="only trades whose tag comes from here (default = untagged)",
    )

    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("summary", parents=[filters], help="trades per strategy")
    list_cmd = commands.add_parser("list", parents=[filters], help="list trades")
    list_cmd.add_argument("--limit", type=int, default=50, help="newest N (0 = all)")

    set_cmd = commands.add_parser("set", parents=[filters], help="tag trades")
    set_cmd.add_argument("strategy_id")
    set_cmd.add_argument(
        "--force", action="store_true", help="also retag trades tagged by their order"
    )
    set_cmd.add_argument("--dry-run", action="store_true")

    clear_cmd = commands.add_parser("clear", parents=[filters], help="drop manual tags")
    clear_cmd.add_argument("--dry-run", action="store_true")
    return parser


def _selection(db: Session, args: argparse.Namespace) -> List[Trade]:
    trades = select_trades(
        db,
        exec_ids=args.exec_ids,
        symbol=args.symbol,
        start=args.start,
        end=args.end,
        account_id=args.account_id,
    )
    if args.source:
        trades = [t for t in trades if source_of(t) == args.source]
    return trades


def _has_selector(args: argparse.Namespace) -> bool:
    return any((args.exec_ids, args.symbol, args.start, args.end, args.source))


def _print_summary(trades: List[Trade]) -> None:
    rows = summarize(trades)
    width = max((len(strategy) for strategy, _, _ in rows), default=8)
    for strategy, source, n in rows:
        print(f"{strategy:<{width}}  {source:<9}  {n:>6}")
    untagged = sum(n for _, source, n in rows if source == SOURCE_DEFAULT)
    print(f"{len(trades)} trades, {untagged} untagged (read as discretionary)")


def _print_trades(trades: List[Trade], limit: int) -> None:
    shown = trades[-limit:] if limit else trades
    for t in shown:
        print(
            f"{t.exec_time:%Y-%m-%d %H:%M}  {t.exec_id:<24}  {t.symbol:<8} "
            f"{t.side or '':<4} {t.shares:>12,.2f}  "
            f"{effective_strategy(t.strategy_id)} ({source_of(t)})"
        )
    if len(shown) < len(trades):
        print(f"... newest {len(shown)} of {len(trades)}; --limit 0 shows all")


def main(argv: Optional[List[str]] = None) -> int:
    from core.database import get_db_context, init_db

    parser = _build_parser()
    args = parser.parse_args(argv)
    if args.command in ("set", "clear") and not _has_selector(args):
        parser.error(
            f"{args.command} needs --exec-id, --symbol, --from, --to or --source"
        )

    init_db()  # older databases get the tag columns
    with get_db_context() as db:
        trades = _selection(db, args)
        if args.command == "summary":
            _print_summary(trades)
            return 0
        if args.command == "list":
            _print_trades(trades, args.limit)
            return 0

        try:
            result = (
                set_strategy(trades, args.strategy_id, force=args.force)
                if args.command == "set"
                else clear_strategy(trades)
            )
        except ValueError as e:
            print(f"error: {e}", file=sys.stderr)
            return 2
        if args.dry_run:
            db.rollback()
        verb = "would change" if args.dry_run else "changed"
        print(
            f"{verb} {result.changed}, unchanged {result.unchanged}, "
            f"skipped {result.skipped} (tagged by their order; --force to retag)"
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
