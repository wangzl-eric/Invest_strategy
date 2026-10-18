"""FX layer: daily IBKR Flex conversion rates, as-of lookup, and currency conversion.

IBKR reports, for every report date, ``1 <currency> = rate <base currency>`` for each
currency the account has seen. ``FxTable`` answers any pair on any date from those:

* direct (``USD -> HKD``), inverse (``HKD -> USD``) and crosses through a common
  currency (``EUR -> USD`` via ``EUR -> HKD -> USD``);
* **as-of**: the latest rate on or before the date (weekends, holidays); before the
  first stored rate, the earliest one is used and the result is flagged.

Base-currency amounts are converted to the display currency with the rate of the
amount's own date (NAV of day *t* at the rate of day *t*).
"""

import bisect
from collections import defaultdict
from datetime import date, datetime
from typing import Dict, Iterable, List, Optional, Tuple

import pandas as pd

DEFAULT_BASE_CURRENCY = "HKD"


def _day(value) -> date:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, pd.Timestamp):
        return value.date()
    return value


class FxTable:
    """In-memory daily rates; ``rate(src, dst, day)`` with as-of semantics."""

    def __init__(self, rows: Iterable[Tuple[object, str, str, float]] = ()):
        # (src, dst) -> sorted list of (day, rate)
        self._pairs: Dict[Tuple[str, str], List[Tuple[date, float]]] = defaultdict(list)
        for day, src, dst, rate in rows:
            if rate and rate > 0 and src and dst:
                self._pairs[(src, dst)].append((_day(day), float(rate)))
        for series in self._pairs.values():
            series.sort()
        self._days = {pair: [d for d, _ in s] for pair, s in self._pairs.items()}

    @classmethod
    def from_db(cls, db) -> "FxTable":
        from core.models import FxRate

        return cls(
            db.query(
                FxRate.date, FxRate.from_currency, FxRate.to_currency, FxRate.rate
            ).all()
        )

    def currencies(self) -> set:
        return {c for pair in self._pairs for c in pair}

    def _direct(self, src: str, dst: str, day: date) -> Optional[float]:
        series = self._pairs.get((src, dst))
        if not series:
            return None
        i = bisect.bisect_right(self._days[(src, dst)], day) - 1
        return series[max(i, 0)][1]  # before the first rate: earliest one

    def rate(self, src: str, dst: str, on) -> Optional[float]:
        """Units of ``dst`` per 1 ``src`` on ``on`` (as-of); None if no path."""
        if not src or not dst:
            return None
        if src == dst:
            return 1.0
        day = _day(on)
        direct = self._direct(src, dst, day)
        if direct is not None:
            return direct
        inverse = self._direct(dst, src, day)
        if inverse:
            return 1.0 / inverse
        # Cross through any currency both sides quote against (normally the base)
        for (a, via), _ in self._pairs.items():
            if a != src:
                continue
            leg2 = self._direct(dst, via, day)
            if leg2:
                return self._direct(src, via, day) / leg2
        return None

    def convert(self, amount, src: str, dst: str, on) -> Optional[float]:
        if amount is None:
            return None
        r = self.rate(src, dst, on)
        return None if r is None else float(amount) * r

    def convert_series(self, series: pd.Series, src: str, dst: str) -> pd.Series:
        """Convert a date-indexed series, each value at its own date's rate."""
        if src == dst or series.empty:
            return series.copy()
        rates = [self.rate(src, dst, ts) for ts in series.index]
        if any(r is None for r in rates):
            raise ValueError(f"no FX path {src} -> {dst}")
        return series * pd.Series(rates, index=series.index, dtype=float)


def upsert_fx_rates(db, rows: Iterable[Tuple[datetime, str, str, float]]) -> int:
    """Insert Flex conversion rates not yet stored; returns the number inserted.

    Rates for a (date, pair) already stored are left as they are: IBKR's daily
    rate for a past report date does not change between statements.
    """
    from core.models import FxRate

    rows = list(rows)
    if not rows:
        return 0
    days = [_day(r[0]) for r in rows]
    lo, hi = min(days), max(days)
    existing = {
        (_day(d), s, t)
        for d, s, t in db.query(
            FxRate.date, FxRate.from_currency, FxRate.to_currency
        ).filter(
            FxRate.date >= datetime.combine(lo, datetime.min.time()),
            FxRate.date <= datetime.combine(hi, datetime.min.time()),
        )
    }
    added = 0
    for day, src, dst, rate in rows:
        key = (_day(day), src, dst)
        if key in existing:
            continue
        existing.add(key)
        db.add(
            FxRate(
                date=datetime.combine(key[0], datetime.min.time()),
                from_currency=src,
                to_currency=dst,
                rate=rate,
            )
        )
        added += 1
    db.flush()
    return added


def account_base_currency(db, account_id: Optional[str] = None) -> str:
    """The account's IBKR base currency, as recorded on imported Flex rows."""
    from core.models import CashTransaction, Trade

    for model in (CashTransaction, Trade):
        q = db.query(model.base_currency).filter(model.base_currency.isnot(None))
        if account_id:
            q = q.filter(model.account_id == account_id)
        row = q.order_by(model.id.desc()).first()
        if row and row[0]:
            return row[0]
    return DEFAULT_BASE_CURRENCY
