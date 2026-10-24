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
``regulatory_bps`` (SEC Section 31 fee). See ``COST_MODELS`` in
``alpha_research.review.pipeline`` for the values and their derivation.

The fee depends on the book's dollar size, so the model needs ``nav`` (the
design capital from factory_config). Costs are returned as a fraction of NAV.
"""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd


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


__all__ = ["IBKRFixedCost"]
