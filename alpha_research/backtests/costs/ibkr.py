"""IBKR commission model in weight space (EXECUTION_PLAN v2, WP-0.4b).

IBKR Pro *Fixed* for US stocks/ETFs: USD 0.005 per share, minimum USD 1.00 per
order, maximum 1% of trade value (exchange/regulatory fees included). At
USD 25k–100k the per-order minimum dominates small rebalances, so a flat bps
charge understates costs. Each non-zero weight change of one instrument on one
day is one order. ``slippage_bps`` adds a proportional half-spread on top.

IBKR Pro *Tiered* (2026-10-24, owner's plan — RF-OWN-1): the broker commission
(USD 0.0035 per share, minimum USD 0.35, maximum 1% of trade value) excludes the
third-party fees, which are billed on top and are not subject to the minimum or
the cap: ``pass_through_per_share`` (exchange + clearing + FINRA TAF) and
``regulatory_bps`` (SEC Section 31 fee). ``COST_MODELS`` below holds the values
and their derivation.

Futures (UP-6, DX40): :class:`FuturesContractCost` prices weight changes of a
margined futures book per contract — the fee and the tick slippage of
``backtests.native.futures.FuturesTerms``, the same terms the native replay charges.

``order_fee`` prices one order in shares (integer sizing and the native replay,
WP-3.1/3.2); ``__call__`` prices weight changes for the vectorized engine. Both
apply the same schedule.

The fee depends on the book's dollar size, so the model needs ``nav`` (the
design capital from factory_config). Costs are returned as a fraction of NAV.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Mapping, Optional

import numpy as np
import pandas as pd

from alpha_research.backtests.costs.transaction_costs import CostModel

# cost model id -> IBKR fee schedule (None = flat proportional bps)
# ibkr_tiered third-party fees (2026-10-24 estimates; revisit when IBKR or the
# SEC change their schedules):
#   pass_through_per_share = 0.0015 exchange (opening-auction rate: fills are MOO)
#                          + 0.0002 clearing (NSCC/DTC)
#                          + 0.0001 FINRA TAF (0.000166/share sold, ~half of turnover)
#   regulatory_bps = 0.14 (SEC Section 31, USD 27.80 per million sold, ~half of turnover)
COST_MODELS: Dict[str, Optional[Dict[str, float]]] = {
    "proportional": None,
    "ibkr_fixed": {"per_share": 0.005, "min_per_order": 1.0, "max_pct": 0.01},
    "ibkr_tiered": {
        "per_share": 0.0035,
        "min_per_order": 0.35,
        "max_pct": 0.01,
        "pass_through_per_share": 0.0018,
        "regulatory_bps": 0.14,
    },
}


@dataclass(frozen=True)
class IBKRFixedCost:
    nav: float
    per_share: float = 0.005
    min_per_order: float = 1.0
    max_pct: float = 0.01
    pass_through_per_share: float = 0.0  # Tiered: outside the min / cap
    regulatory_bps: float = 0.0  # Tiered: on traded notional, outside the min / cap
    slippage_bps: float = 0.0
    scale: float = 1.0  # cost-sensitivity multiplier (1x/2x/3x)

    def __call__(self, dw: pd.DataFrame, prices: pd.DataFrame) -> pd.Series:
        """Cost per day as a fraction of NAV for absolute weight changes ``dw``."""
        notional = dw.abs() * self.nav
        px = prices.reindex(index=dw.index, columns=dw.columns).ffill()
        shares = notional / px
        fee = (shares * self.per_share).clip(lower=self.min_per_order)
        fee = fee.where(fee <= notional * self.max_pct, notional * self.max_pct)
        fee = fee + shares * self.pass_through_per_share
        fee = fee + notional * self.regulatory_bps / 10_000.0
        fee = fee.where(notional > 0, 0.0).fillna(0.0)
        slip = notional * self.slippage_bps / 10_000.0
        return ((fee + slip).sum(axis=1) / self.nav) * self.scale

    def order_fees(self, shares, prices):
        """Per-order fees for arrays of signed share orders and prices (USD).

        Returns ``(fee, min_drag)``: the commission (broker fee floored at the
        minimum and capped at ``max_pct`` of trade value, plus the Tiered
        pass-through and regulatory fees) and how much of it the per-order minimum
        adds over the per-share rate. Zero for zero orders or missing prices.
        Slippage is not included (the replay applies it to the fill price).
        """
        qty = np.abs(np.asarray(shares, dtype=float))
        px = np.asarray(prices, dtype=float)
        live = (qty > 0) & np.isfinite(px) & (px > 0)
        qty = np.where(live, qty, 0.0)
        notional = qty * np.where(live, px, 0.0)
        per_share = qty * self.per_share
        broker = np.minimum(
            np.maximum(per_share, self.min_per_order), notional * self.max_pct
        )
        fee = broker + qty * self.pass_through_per_share
        fee = fee + notional * self.regulatory_bps / 10_000.0
        drag = np.maximum(broker - per_share, 0.0)
        fee = np.where(live, fee, 0.0) * self.scale
        drag = np.where(live, drag, 0.0) * self.scale
        return fee, drag

    def commission(self, shares: float, price: float) -> float:
        """Commission in USD for one order of ``shares`` (either sign) at ``price``."""
        return float(self.order_fees([shares], [price])[0][0])


@dataclass(frozen=True)
class IBKRCommission(CostModel):
    """``CostModel`` adapter: the native broker's per-fill commission (USD)."""

    schedule: IBKRFixedCost

    def calculate_cost(self, quantity: float, price: float, **context) -> float:
        return self.schedule.commission(quantity, price)


@dataclass(frozen=True)
class FuturesContractCost:
    """Per-contract cost of a futures book in weight space (UP-6, DX40).

    A weight change ``dw`` of a root trades ``dw x NAV / (S x m)`` contracts, each
    costing the fee plus ``slippage_ticks x tick x m``, so the cost as a fraction of
    NAV is ``dw x (fee / (S x m) + slippage_ticks x tick / S)`` — the same at any NAV
    (no per-order minimum on futures). ``S`` is the held contract's settle from
    ``settles`` (``date x root``, unadjusted); a non-positive settle takes the last
    positive one. ``terms`` maps a root to the terms of the contract traded for it
    (``FuturesTerms``: a micro's multiplier, tick and fee for a root with a micro).
    Columns without terms pay ``slippage_bps`` on notional. Rolls are not charged
    here: the screen reads returns only; the native replay charges every roll.
    """

    settles: pd.DataFrame
    terms: Mapping[str, Any]
    slippage_bps: float = 0.0
    scale: float = 1.0

    def __call__(self, dw: pd.DataFrame, prices: pd.DataFrame) -> pd.Series:
        """Cost per day as a fraction of NAV for absolute weight changes ``dw``."""
        dw = dw.abs()
        cost = pd.DataFrame(0.0, index=dw.index, columns=dw.columns)
        roots = [c for c in dw.columns if c in self.terms]
        if roots:
            s = self.settles.reindex(columns=roots)
            s = s.where(s > 0).ffill().reindex(dw.index).ffill()
            for r in roots:
                t = self.terms[r]
                per_unit = t.fee_per_contract / (s[r] * t.multiplier) + (
                    t.slippage_ticks * t.tick_size / s[r]
                )
                cost[r] = (dw[r] * per_unit).where(dw[r] > 0, 0.0)
        other = [c for c in dw.columns if c not in self.terms]
        if other:
            cost[other] = dw[other] * self.slippage_bps / 10_000.0
        return cost.fillna(0.0).sum(axis=1) * self.scale


def ibkr_cost(cost_id: str, nav: float, **kw) -> Optional[IBKRFixedCost]:
    """``IBKRFixedCost`` for a ``COST_MODELS`` id (None for ``proportional``)."""
    if cost_id not in COST_MODELS:
        raise ValueError(
            f"unknown cost model '{cost_id}' (known: {sorted(COST_MODELS)})"
        )
    fee = COST_MODELS[cost_id]
    return None if fee is None else IBKRFixedCost(nav=nav, **fee, **kw)


__all__ = [
    "COST_MODELS",
    "FuturesContractCost",
    "IBKRCommission",
    "IBKRFixedCost",
    "ibkr_cost",
]
