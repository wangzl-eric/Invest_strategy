"""Futures economics for the native engine (UP-6, F1–F2; owner decisions DX40).

A futures position is **margined**: there is no exchange of notional. What moves cash is

* **daily variation margin** — ``q x m x (S_t - S_{t-1})`` at each settle, and
  ``q x m x (S_t - P_fill)`` on the fill day (``m`` = contract multiplier);
* **fees** — a per-contract all-in fee per side, and slippage of a whole number of
  ticks per side (a tick model, not bps: it stays right through a negative price);
* **the cash leg** — the whole cash balance earns the engine's ``cash_rate``, so a
  fully collateralised futures book earns rf plus the futures excess return, which is
  what the screen measures as excess (``signals.evaluate``, ``asset_class: futures``).

NAV is cash plus the variation margin not yet settled (zero after each settle), and
**exposure** is ``q x m x S``: weights are exposure / equity. Initial margin is not
modelled as a cash debit (IBKR holds it against the account's cash, which still earns
the balance rate); :func:`margin_to_equity` reports it at a fixed rate per root.

**Rolls** (F2): the engine trades one symbol per root, priced at the *held contract's*
settle (``ContinuousSeries.series.unadjusted``, the new contract's on a roll date).
:class:`FuturesBook` turns a root's roll table into roll events. On a roll session the
engine settles the position at the old contract's settle, closes it and opens the same
signed quantity in the new contract at the new contract's settle — two fills, each with
the fee and the tick slippage — before any order of the session fills. The roll table
is point in time (decided on settles known that day), so a backtest never rolls on
information it did not have.

**Fill convention (DX40):** decide on settle *t*, fill at settle *t+1*:
``execution_delay=1`` with ``exec_prices`` = the settle frame (the engine default).

Fees and margin rates here are estimates for sizing the friction, not gates: change
them by argument; nothing in ``factory_config.yaml`` depends on them.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Mapping, Optional

import numpy as np
import pandas as pd

#: All-in cost per contract per side (USD): IBKR commission + exchange + clearing +
#: NFA, 2026-11-17 estimate for IBKR Pro tiered at low volume. Revisit when IBKR or
#: CME change their schedules. Micros are E-mini micros (MES, MNQ, M2K, MCL, MGC).
FEE_PER_CONTRACT: Dict[str, float] = {"full": 2.25, "micro": 0.62}
MICROS = frozenset({"MES", "MNQ", "M2K", "MCL", "MGC", "MYM"})
#: The micro traded for a full-size root in the design-capital replay (DX40 decision 5).
MICRO_OF: Dict[str, str] = {
    "ES": "MES",
    "NQ": "MNQ",
    "RTY": "M2K",
    "CL": "MCL",
    "GC": "MGC",
    "SI": "SIL",
    "HG": "MHG",
}
#: First trade date of each micro (CME notices and press releases). Before it, a micro
#: replay is hypothetical. SIL is unconfirmed (None), so its replay is hypothetical
#: throughout, fail closed, until a date is checked against a CME source.
MICRO_LAUNCH: Dict[str, Optional[str]] = {
    "MES": "2019-05-06",
    "MNQ": "2019-05-06",
    "M2K": "2019-05-06",
    "MCL": "2021-07-12",
    "MGC": "2010-10-04",  # E-micro gold, CME Globex
    "MHG": "2022-05-02",
    "SIL": None,
}
#: Initial margin as a fraction of notional, for the margin-to-equity report only.
DEFAULT_MARGIN_RATE = 0.10


@dataclass(frozen=True)
class FuturesTerms:
    """Contract terms the engine needs for one traded root."""

    root: str
    multiplier: float
    tick_size: float
    fee_per_contract: float
    slippage_ticks: float = 1.0
    margin_rate: float = DEFAULT_MARGIN_RATE
    #: the chain whose settles price this root (a micro is priced off its full size)
    priced_as: Optional[str] = None

    def __post_init__(self) -> None:
        if self.multiplier <= 0 or self.tick_size <= 0:
            raise ValueError(f"{self.root}: multiplier and tick_size must be > 0")
        if self.fee_per_contract < 0 or self.slippage_ticks < 0:
            raise ValueError(f"{self.root}: fees and slippage must be >= 0")

    @property
    def tick_value(self) -> float:
        return self.multiplier * self.tick_size

    def fill_price(self, ref_price: float, quantity: float) -> float:
        """Reference price moved ``slippage_ticks`` against the trade."""
        slip = self.slippage_ticks * self.tick_size
        return ref_price + slip if quantity > 0 else ref_price - slip

    def fee(self, quantity: float) -> float:
        return abs(quantity) * self.fee_per_contract

    @classmethod
    def from_spec(
        cls,
        root: str,
        *,
        fee_per_contract: Optional[float] = None,
        slippage_ticks: float = 1.0,
        margin_rate: float = DEFAULT_MARGIN_RATE,
        priced_as: Optional[str] = None,
    ) -> "FuturesTerms":
        """Terms from ``contracts.yaml`` (multiplier, tick) plus the fee estimate."""
        from alpha_research.quant_data.futures.spec import get_spec

        spec = get_spec(root)
        if priced_as is None:  # a micro is priced off its full-size chain (DX40)
            priced_as = spec.micro_of
        fee = fee_per_contract
        if fee is None:
            fee = FEE_PER_CONTRACT["micro" if root.upper() in MICROS else "full"]
        return cls(
            root=spec.root,
            multiplier=float(spec.multiplier),
            tick_size=float(spec.tick_size),
            fee_per_contract=float(fee),
            slippage_ticks=float(slippage_ticks),
            margin_rate=float(margin_rate),
            priced_as=priced_as,
        )


@dataclass(frozen=True)
class RollEvent:
    """One roll of a root at a session's settle (from the PIT roll table)."""

    date: pd.Timestamp
    from_contract: str
    to_contract: str
    from_settle: float
    to_settle: float
    reason: str = ""


@dataclass
class FuturesBook:
    """Engine inputs for a set of roots: the settle frame, terms and roll events.

    ``prices`` is ``date x root`` of the held contract's settle; ``rolls`` maps a
    root to its roll events by date (the ``start`` row is not a roll).
    """

    prices: pd.DataFrame
    terms: Dict[str, FuturesTerms]
    rolls: Dict[str, Dict[pd.Timestamp, RollEvent]] = field(default_factory=dict)

    @classmethod
    def from_continuous(
        cls,
        series: Mapping[str, "object"],
        terms: Optional[Mapping[str, FuturesTerms]] = None,
    ) -> "FuturesBook":
        """From ``{symbol: ContinuousSeries}``; a micro's symbol may map to its
        full-size series (``priced_as``), priced in the micro's own multiplier."""
        terms = dict(terms or {})
        cols, rolls = {}, {}
        for sym, cs in series.items():
            terms.setdefault(sym, FuturesTerms.from_spec(sym))
            s = cs.series
            cols[sym] = s["unadjusted"]
            table = cs.rolls[cs.rolls["reason"] != "start"]
            rolls[sym] = {
                pd.Timestamp(r.date): RollEvent(
                    date=pd.Timestamp(r.date),
                    from_contract=str(r.from_contract),
                    to_contract=str(r.to_contract),
                    from_settle=float(r.from_settle),
                    to_settle=float(r.to_settle),
                    reason=str(r.reason),
                )
                for r in table.itertuples(index=False)
            }
        prices = pd.DataFrame(cols).sort_index()
        prices.index = pd.DatetimeIndex(prices.index)
        return cls(prices=prices, terms=terms, rolls=rolls)

    def rolls_on(self, day: pd.Timestamp) -> List[tuple]:
        """``(symbol, RollEvent)`` for every root that rolls at ``day``'s settle."""
        return [(s, ev[day]) for s, ev in self.rolls.items() if day in ev]

    def instrument_master(self):
        """An ``InstrumentMaster`` of these roots for ``portfolio.sizing.ShareSizer``:
        one contract per lot at the root's multiplier, so a target weight sizes to
        whole contracts, ``w x nav / (S x m)``."""
        from core.instruments import InstrumentMaster, InstrumentSpec

        return InstrumentMaster(
            {
                s: InstrumentSpec(
                    symbol=s,
                    sec_type="FUT",
                    multiplier=t.multiplier,
                    lot_size=1,
                    min_tick=t.tick_size,
                )
                for s, t in self.terms.items()
            }
        )

    def engine_kwargs(self) -> Dict[str, object]:
        """``BacktestEngine`` arguments for this book (DX40: fill at settle t+1)."""
        return {
            "prices": self.prices,
            "execution_delay": 1,
            "futures": self.terms,
            "rolls": self,
        }


def margin_to_equity(
    positions: pd.DataFrame,
    prices: pd.DataFrame,
    equity: pd.Series,
    terms: Mapping[str, FuturesTerms],
) -> Dict[str, Optional[float]]:
    """Initial margin over equity at a fixed rate per root: mean, max and date of max."""
    cols = [c for c in positions.columns if c in terms]
    if not cols or equity.empty:
        return {"mean": None, "max": None, "max_date": None}
    px = prices.reindex(index=positions.index, columns=cols).ffill()
    mult = pd.Series({c: terms[c].multiplier * terms[c].margin_rate for c in cols})
    margin = (positions[cols].abs() * px.abs()).mul(mult, axis=1).sum(axis=1)
    ratio = (margin / equity.reindex(margin.index)).replace([np.inf, -np.inf], np.nan)
    ratio = ratio.dropna()
    if ratio.empty:
        return {"mean": None, "max": None, "max_date": None}
    return {
        "mean": float(ratio.mean()),
        "max": float(ratio.max()),
        "max_date": str(ratio.idxmax().date()),
    }


def micros_replay(
    weights: pd.DataFrame,
    series: Mapping[str, "object"],
    capital: float = 100_000.0,
    *,
    cash_rate: Optional[pd.Series] = None,
    slippage_ticks: float = 1.0,
) -> Dict[str, object]:
    """Integer-contract replay of a futures book at design capital (DX40 decision 5).

    ``weights`` is ``date x root`` of target exposure / equity (the weights contract:
    unshifted; the engine fills at settle t+1). Each root with a micro (``MICRO_OF``)
    trades the micro, priced off the full-size chain in ``series`` (``{root:
    ContinuousSeries}``) at the micro's multiplier; the others trade full size.

    Returns the engine and result, the root -> traded symbol map, a granularity report
    (target vs achieved exposure; days a target rounds to zero contracts), initial
    margin over equity (``margin_to_equity``) and the hypothetical label: days before a
    traded micro's launch (``MICRO_LAUNCH``).
    """
    from alpha_research.portfolio.sizing import ShareSizer

    from .engine import BacktestEngine
    from .strategy import WeightsStrategy

    roots = [r for r in weights.columns if r in series]
    if not roots:
        raise ValueError("no weight column has a continuous series")
    traded = {r: MICRO_OF.get(r, r) for r in roots}
    terms = {
        traded[r]: FuturesTerms.from_spec(
            traded[r], slippage_ticks=slippage_ticks, priced_as=r
        )
        for r in roots
    }
    book = FuturesBook.from_continuous({traded[r]: series[r] for r in roots}, terms)
    w = weights[roots].rename(columns=traded).reindex(book.prices.index)
    sizer = ShareSizer(list(terms), master=book.instrument_master())
    eng = BacktestEngine(
        initial_cash=float(capital),
        allow_short=True,
        cash_rate=cash_rate,
        **book.engine_kwargs(),
    )
    res = eng.set_strategy(WeightsStrategy(w, sizer=sizer)).run()

    # the target decided on settle t is held from the fill at settle t+1 (DX40)
    target = w.ffill().shift(1).reindex(res.weights.index).fillna(0.0)
    achieved = res.weights.reindex(columns=target.columns).fillna(0.0)
    held = res.positions.reindex(columns=target.columns).fillna(0.0)
    live = target.ne(0).any(axis=1)
    gap = (achieved - target).abs().sum(axis=1)[live]
    per_symbol = {}
    for sym in target.columns:
        on = target[sym].ne(0)
        per_symbol[sym] = {
            "target_days": int(on.sum()),
            "rounded_to_zero_days": int((on & held[sym].eq(0)).sum()),
            "mean_abs_contracts": float(held[sym].abs()[on].mean())
            if on.any()
            else 0.0,
            "max_abs_contracts": float(held[sym].abs().max()),
        }
    granularity = {
        "capital": float(capital),
        "tracking_gap": {
            "mean": float(gap.mean()) if len(gap) else None,
            "p95": float(gap.quantile(0.95)) if len(gap) else None,
            "max": float(gap.max()) if len(gap) else None,
        },
        "symbols": per_symbol,
    }

    idx = res.daily_returns.index
    hypo = pd.Series(False, index=idx)
    launches = {}
    for sym in set(traded.values()) & set(MICRO_LAUNCH):
        launch = MICRO_LAUNCH[sym]
        launches[sym] = launch
        before = idx < pd.Timestamp(launch) if launch else np.ones(len(idx), bool)
        hypo |= pd.Series(before, index=idx) & held[sym].reindex(idx).fillna(0).ne(0)
    real = idx[~hypo.to_numpy()]
    equity = res.equity_curve.set_index("date")["portfolio_value"]
    return {
        "engine": eng,
        "result": res,
        "traded": traded,
        "granularity": granularity,
        "margin_to_equity": margin_to_equity(res.positions, book.prices, equity, terms),
        "hypothetical": {
            "launch_dates": launches,
            "days": int(hypo.sum()),
            "share": float(hypo.mean()) if len(hypo) else 0.0,
            "first_real_day": str(real[0].date()) if len(real) else None,
            "mask": hypo,
            "label": (
                "hypothetical: micro contracts held before they were listed"
                if hypo.any()
                else "every micro held was listed"
            ),
        },
    }


def roll_cost(terms: FuturesTerms, quantity: float) -> float:
    """Fees + slippage of one roll of ``quantity`` contracts (two fills)."""
    return 2.0 * (
        terms.fee(quantity) + abs(quantity) * terms.slippage_ticks * terms.tick_value
    )


__all__ = [
    "DEFAULT_MARGIN_RATE",
    "FEE_PER_CONTRACT",
    "FuturesBook",
    "FuturesTerms",
    "MICRO_LAUNCH",
    "MICRO_OF",
    "RollEvent",
    "margin_to_equity",
    "micros_replay",
    "roll_cost",
]
