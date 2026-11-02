"""Strategy sub-books (dashboard plan B3): positions rebuilt from tagged trades.

Each strategy's book on a day is the running sum of its trades up to that day; an
untagged trade counts for ``discretionary``. Books are compared with the account's
Flex end-of-day positions, the owner's source of truth, and the difference per symbol
is ``unassigned``. So by construction, per symbol per day::

    sum of the strategy books + unassigned = account quantity

``unassigned`` is zero only when the trades explain the account. A non-zero value is
a position with no trade behind it in the database: opened before the imported
history, or moved by a corporate action or a transfer. It is reported, never spread
over the strategies. Only days with a Flex position batch are checked.

Dates: ``exec_time`` is US/Eastern, so a trade outside US hours can fall on the day
before its Flex report date, which shows as a one-day ``unassigned``.

Currency conversions (``sec_type`` CASH) are skipped: they change cash, not a
position, so the Flex position batch has no row for them.
"""

from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from typing import Dict, List, Optional

from core.models import Position, PositionSnapshot, Trade
from core.positions import SOURCE_FLEX
from core.strategy_tags import effective_strategy

UNASSIGNED = "unassigned"

# Below this a quantity is float noise from summing fractional fills
QTY_TOLERANCE = 1e-6

CASH_SEC_TYPE = "CASH"

# Flex stores BUY / SELL, the TWS path stores the execution's BOT / SLD
_SIDE_SIGN = {"BUY": 1.0, "BOT": 1.0, "SELL": -1.0, "SLD": -1.0}


@dataclass
class DayBook:
    """One day: strategy -> symbol -> quantity, the account's, and the difference."""

    day: date
    books: Dict[str, Dict[str, float]]
    account: Dict[str, float]
    unassigned: Dict[str, float]


def signed_quantity(trade: Trade) -> float:
    """``shares`` with its sign; an unknown side counts 0, so it shows as unassigned."""
    return _SIDE_SIGN.get((trade.side or "").upper(), 0.0) * (trade.shares or 0.0)


def _is_flat(quantity: float) -> bool:
    return abs(quantity) < QTY_TOLERANCE


def _account_days(
    db, account_id: str, start: Optional[date], end: Optional[date]
) -> Dict[date, Dict[str, float]]:
    """day -> symbol -> quantity for each Flex batch; a batch can be empty (flat)."""
    snapshots = db.query(
        PositionSnapshot.snapshot_id, PositionSnapshot.taken_at
    ).filter(
        PositionSnapshot.account_id == account_id,
        PositionSnapshot.source == SOURCE_FLEX,
    )
    if start:
        snapshots = snapshots.filter(
            PositionSnapshot.taken_at >= datetime.combine(start, time(0, 0))
        )
    if end:
        snapshots = snapshots.filter(
            PositionSnapshot.taken_at <= datetime.combine(end, time(0, 0))
        )
    day_of = {sid: taken_at.date() for sid, taken_at in snapshots}
    days: Dict[date, Dict[str, float]] = {d: {} for d in sorted(day_of.values())}
    rows = (
        db.query(Position.snapshot_id, Position.symbol, Position.quantity)
        .join(PositionSnapshot, Position.snapshot_id == PositionSnapshot.snapshot_id)
        .filter(
            PositionSnapshot.account_id == account_id,
            PositionSnapshot.source == SOURCE_FLEX,
        )
    )
    for snapshot_id, symbol, quantity in rows:
        day = day_of.get(snapshot_id)
        if day is not None:
            days[day][symbol] = days[day].get(symbol, 0.0) + quantity
    return days


def strategy_books(
    db,
    account_id: str,
    start: Optional[date] = None,
    end: Optional[date] = None,
) -> List[DayBook]:
    """The sub-books on every Flex batch day in ``[start, end]``, oldest first.

    Trades before ``start`` still count: a book is the sum of all earlier trades.
    """
    days = _account_days(db, account_id, start, end)
    trades = (
        db.query(Trade)
        .filter(Trade.account_id == account_id)
        .order_by(Trade.exec_time, Trade.id)
        .all()
    )
    trades = [t for t in trades if t.sec_type != CASH_SEC_TYPE]

    running: Dict[str, Dict[str, float]] = defaultdict(lambda: defaultdict(float))
    next_trade = 0
    out = []
    for day, account in days.items():
        day_end = datetime.combine(day + timedelta(days=1), time(0, 0))
        while next_trade < len(trades) and trades[next_trade].exec_time < day_end:
            trade = trades[next_trade]
            strategy = effective_strategy(trade.strategy_id)
            running[strategy][trade.symbol] += signed_quantity(trade)
            next_trade += 1

        books = {
            strategy: {s: q for s, q in held.items() if not _is_flat(q)}
            for strategy, held in running.items()
        }
        books = {strategy: held for strategy, held in books.items() if held}
        booked: Dict[str, float] = defaultdict(float)
        for held in books.values():
            for symbol, quantity in held.items():
                booked[symbol] += quantity
        gaps = {
            symbol: account.get(symbol, 0.0) - booked.get(symbol, 0.0)
            for symbol in set(account) | set(booked)
        }
        out.append(
            DayBook(
                day=day,
                books=books,
                account={s: q for s, q in account.items() if not _is_flat(q)},
                unassigned={s: q for s, q in gaps.items() if not _is_flat(q)},
            )
        )
    return out


def books_summary(days: List[DayBook]) -> dict:
    """The newest day as one row per symbol, plus how every checked day reconciled."""
    if not days:
        return {
            "as_of": None,
            "source": SOURCE_FLEX,
            "strategies": [],
            "rows": [],
            "balanced": None,
            "days_checked": 0,
            "days_unassigned": 0,
            "first_unassigned_day": None,
            "last_unassigned_day": None,
        }
    latest = days[-1]
    symbols = set(latest.account) | set(latest.unassigned)
    for held in latest.books.values():
        symbols |= set(held)
    rows = [
        {
            "symbol": symbol,
            "books": {
                strategy: held[symbol]
                for strategy, held in latest.books.items()
                if symbol in held
            },
            UNASSIGNED: latest.unassigned.get(symbol, 0.0),
            "account": latest.account.get(symbol, 0.0),
        }
        for symbol in sorted(symbols)
    ]
    broken = [d.day for d in days if d.unassigned]
    return {
        "as_of": latest.day.isoformat(),
        "source": SOURCE_FLEX,
        "strategies": sorted(latest.books),
        "rows": rows,
        "balanced": not latest.unassigned,
        "days_checked": len(days),
        "days_unassigned": len(broken),
        "first_unassigned_day": broken[0].isoformat() if broken else None,
        "last_unassigned_day": broken[-1].isoformat() if broken else None,
    }
