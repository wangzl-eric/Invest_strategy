"""Minimum holding period for ETFs off the exempt list (owner decision DX38, UP-5).

The owner may buy an ETF that is not on the personal-trading exempt list, but must
then hold it for a minimum number of **calendar** days. The owner's reading
(2026-11-16): the clock runs **per lot**, from each purchase, and a sale uses the
oldest shares first (**FIFO**). A sale may only use shares bought ``hold_days`` or
more calendar days before the sale date; the rest of the sale waits until those
lots are old enough. Shorts are handled symmetrically: a cover may only use short
lots opened ``hold_days`` or more days earlier.

What happens to a sale that has to wait: the shares (or, in the vectorized engine,
the weight) **stay in the name**. Every other instrument still trades to its
target, so the book can be briefly above its target gross exposure; any cash
shortfall is financed through the engine's cash leg (the risk-free rate plus the
financing spread). A trade that would flip a position's sign only flips once the
whole old position may be closed.

``LotBook`` is the one implementation used by the native broker (share lots) and
by ``apply_min_hold`` (weight lots, the vectorized engine and the native parity
mode). The reference loop in ``backtests.equivalence`` has its own, separate copy
so that the cross-engine reconciliation stays an independent check.

Which instruments carry a hold is decided at run time by
``core.universe.TradableRegistry.hold_map``; the map names ETFs off the exempt
list, so it is never written to an artifact, report or log (counts only).
"""

from __future__ import annotations

from collections import deque
from typing import Deque, Dict, List, Mapping, Optional, Sequence, Set

import numpy as np
import pandas as pd

EPS = 1e-9


def _sign(x: float) -> float:
    return 1.0 if x > 0 else -1.0


class LotBook:
    """Open lots per instrument and the sale clamp of the minimum hold.

    Lots are ``[date, signed quantity]`` in the direction of the position; their
    sum equals the position. Instruments without a hold are not tracked.
    """

    def __init__(self, hold_days: Optional[Mapping[str, int]] = None) -> None:
        self.hold: Dict[str, int] = {
            k: int(v) for k, v in (hold_days or {}).items() if v and int(v) > 0
        }
        self.lots: Dict[str, Deque[List]] = {}
        #: instruments whose last trade was cut short by the hold
        self.deferred: Set[str] = set()

    def __bool__(self) -> bool:
        return bool(self.hold)

    def aged(self, symbol: str, now: pd.Timestamp) -> float:
        """Quantity (absolute) held at least the minimum hold at ``now``."""
        h = self.hold.get(symbol, 0)
        return sum(
            abs(q)
            for d, q in self.lots.get(symbol, ())
            if (pd.Timestamp(now) - pd.Timestamp(d)).days >= h
        )

    def allowed(
        self, symbol: str, position: float, delta: float, now: pd.Timestamp
    ) -> float:
        """The part of a signed trade ``delta`` the hold allows at ``now``."""
        if self.hold.get(symbol, 0) <= 0 or abs(delta) < EPS:
            return delta
        if abs(position) < EPS or delta * position > 0:  # opening or adding
            self.deferred.discard(symbol)
            return delta
        closing = min(abs(delta), abs(position))
        aged = self.aged(symbol, now)
        if aged + EPS >= closing:
            self.deferred.discard(symbol)
            return delta
        self.deferred.add(symbol)
        return -_sign(position) * aged  # close what is old enough, never flip

    def book(
        self, symbol: str, position: float, delta: float, now: pd.Timestamp
    ) -> None:
        """Record an executed trade ``delta`` on a position of ``position``."""
        if self.hold.get(symbol, 0) <= 0 or abs(delta) < EPS:
            return
        lots = self.lots.setdefault(symbol, deque())
        if abs(position) < EPS or delta * position > 0:
            lots.append([pd.Timestamp(now), delta])
            return
        to_close = min(abs(delta), abs(position))
        while to_close > EPS and lots:  # FIFO: oldest lot first
            q = abs(lots[0][1])
            if q <= to_close + EPS:
                lots.popleft()
                to_close -= q
            else:
                lots[0][1] = _sign(lots[0][1]) * (q - to_close)
                to_close = 0.0
        rest = abs(delta) - abs(position)
        if rest > EPS:  # the trade flipped the position: one new lot
            lots.clear()
            lots.append([pd.Timestamp(now), _sign(delta) * rest])
        if not lots:
            self.lots.pop(symbol, None)


def apply_min_hold(
    weights: pd.DataFrame,
    hold_days: Optional[Mapping[str, int]],
    trade_dates: Sequence[pd.Timestamp],
) -> pd.DataFrame:
    """Effective weights with the minimum hold applied (weight lots).

    ``weights`` are the weights held on each row (no NaN); ``trade_dates[i]`` is
    the date of the trade that sets row ``i`` (the fill date). A reduction in an
    instrument with a hold keeps the weight that is not yet old enough; it is
    released on the first row at which it is.
    """
    if not hold_days:
        return weights
    cols = [c for c in weights.columns if hold_days.get(c, 0) and hold_days[c] > 0]
    if not cols:
        return weights
    dates = pd.DatetimeIndex(trade_dates)
    if len(dates) != len(weights):
        raise ValueError("trade_dates must have one date per weights row")
    book = LotBook({c: hold_days[c] for c in cols})
    out = weights.copy()
    for c in cols:
        target = weights[c].to_numpy(dtype=float)
        held = np.empty_like(target)
        cur = 0.0
        for i, x in enumerate(target):
            delta = book.allowed(c, cur, x - cur, dates[i])
            book.book(c, cur, delta, dates[i])
            cur += delta
            held[i] = cur
        out[c] = held
    return out


__all__ = ["EPS", "LotBook", "apply_min_hold"]
