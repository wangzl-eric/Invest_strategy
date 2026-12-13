"""Allocator book runner — risk-parity sleeves + trend gate (WP-5.1, 2026-11-04).

``build_weights(prices, macro, params)`` honours the weights contract: target weights at
date *t* use only data ≤ *t* and are returned unshifted. It is the first book built with
:mod:`alpha_research.portfolio.allocator` (design and owner answers:
``alpha_research/research/strategies/rp_trend_book_2026-11-04/design.md``):

* **sleeves** — one per asset class in ``params["sleeves"]`` (class → ETFs); inside a
  sleeve, equal risk per live ETF (weights ∝ 1/σ over ``vol_window`` days);
* **allocator** — ERC across sleeves on a Ledoit-Wolf sleeve covariance, each sleeve's
  ex-ante risk share ≤ ``risk_limits.max_risk_contribution``, netted, vol target and
  gross cap from factory_config (``vol_target`` / ``gross_max`` params may only tighten),
  per-ETF cap ``max_weight``;
* **trend gate** (IDEA-037, as tested) — ``clip(ew_z(signals), 0, cap) / cap`` per ETF,
  applied after leverage; the gated-out weight goes to the cash ETFs;
* **drawdown tiers** — factory_config tiers with the owner's re-entry rules
  (``params["drawdown_rules"]``), checked daily on the simulated book NAV.

Targets are issued on monthly rebalance dates from the first date on which every sleeve
is live and the gate is defined for every live ETF, plus any day a drawdown tier changes
the gross multiplier; other rows are NaN (the engine holds the last target). With
``params["short_history"]`` at its default a newly listed ETF stops the whole book's
rebalance while it has 63 to 125 returns (18 month-ends in each recorded run, G126); a new
spec sets ``leave_out``.

The allocator diagnostics ride on ``weights.attrs["allocator"]`` (``diagnostics`` dict +
``sleeve_returns`` frame); the review pops them right after the call and writes
``allocator.json`` / ``correlation_matrix.json``.
"""

from __future__ import annotations

import logging
from typing import Any, Dict, Optional

import numpy as np
import pandas as pd

from alpha_research.backtests.runners.composite import signal_scores
from alpha_research.portfolio import combine as comb
from alpha_research.portfolio.allocator import (
    AllocatorLimits,
    DrawdownRules,
    allocate,
    inverse_vol_sleeve,
)
from alpha_research.review.engine import rebalance_dates

logger = logging.getLogger(__name__)

DEFAULTS: Dict[str, Any] = {
    "vol_window": 63,
    "cov_window": 252,
    "max_weight": 0.25,
    "vol_target": None,  # None = factory objective.target_portfolio_vol
    "gross_max": None,  # None = factory risk_limits.max_gross_leverage
    "rebalance": "monthly",
    "cash_instruments": [],
    "gate": None,  # {"signals": [...], "cap": 2.0}; None = ungated
    "drawdown_rules": {},
    "apply_drawdown_tiers": True,
    # an ETF with too few returns for the covariance (allocator.allocate): a new spec sets
    # "leave_out"; the default replays the recorded runs of rp_trend_book_v1 (d8cba4eb, cc1feaca)
    "short_history": "skip_rebalance",
}


def _tightened(value: Optional[float], limit: float, name: str) -> Optional[float]:
    """A param may tighten a factory limit; above it (e.g. a +20% sensitivity bump) clamps."""
    if value is None:
        return None
    if value > limit:
        logger.warning("%s=%s above the factory limit %s — clamped", name, value, limit)
        return None
    return float(value)


def trend_gate(
    prices: pd.DataFrame, macro: Optional[dict], gate: Dict[str, Any]
) -> pd.DataFrame:
    """``clip(ew_z(signals), 0, cap) / cap`` per ETF (the Track A gate)."""
    cap = float(gate.get("cap", 2.0))
    scores = signal_scores(prices, macro, list(gate["signals"]), {})
    forecast = comb.ew_z(scores, cap=cap)
    return forecast.clip(0.0, cap) / cap


def build_weights(
    prices: pd.DataFrame, macro: Optional[dict], params: Dict[str, Any]
) -> pd.DataFrame:
    """Allocator-book target weights (unshifted), issued on rebalance / tier-change dates."""
    p = {**DEFAULTS, **(params or {})}
    sleeves_spec: Dict[str, list] = dict(p.get("sleeves") or {})
    if not sleeves_spec:
        raise ValueError("allocator_book needs params.sleeves (class -> ETFs)")
    cash = [c for c in p["cash_instruments"] if c in prices.columns]
    tradables = prices.drop(columns=cash)

    base = AllocatorLimits.from_factory_config()
    limits = AllocatorLimits.from_factory_config(
        vol_target=_tightened(p["vol_target"], base.vol_target, "vol_target"),
        gross_max=_tightened(p["gross_max"], base.gross_max, "gross_max"),
    )
    if not p["apply_drawdown_tiers"]:
        limits = AllocatorLimits(
            limits.vol_target,
            limits.max_risk_contribution,
            limits.gross_max,
            (),
            {**limits.sources, "drawdown_tiers": "disabled"},
        )

    vol_window = int(p["vol_window"])
    sleeves = {
        name: inverse_vol_sleeve(tradables, tickers, vol_window)
        for name, tickers in sleeves_spec.items()
    }
    rebal = rebalance_dates(tradables.index, p["rebalance"])

    gate = None
    if p["gate"]:
        members = sorted({t for ts in sleeves_spec.values() for t in ts})
        gate = trend_gate(tradables[members], macro, p["gate"])

    # start: every sleeve live and (if gated) the gate defined for every live ETF
    live_ok = pd.Series(True, index=rebal)
    for w in sleeves.values():
        live_ok &= w.reindex(rebal).notna().any(axis=1).values
    if gate is not None:
        live = pd.concat(sleeves.values(), axis=1).reindex(rebal).notna()
        g = gate.reindex(index=rebal, columns=live.columns)
        live_ok &= ~(live & g.isna()).any(axis=1).values
    if not live_ok.any():
        raise ValueError("no rebalance date with every sleeve live")
    start = live_ok[live_ok].index[0]

    result = allocate(
        sleeves,
        prices,
        rebal,
        limits,
        cov_window=int(p["cov_window"]),
        max_weight=float(p["max_weight"]) if p["max_weight"] else None,
        conditioner=gate,
        cash_instruments=cash,
        rules=DrawdownRules.from_dict(p["drawdown_rules"]),
        start=start,
        short_history=p["short_history"],
    )
    weights = result.weights
    for c in prices.columns:  # every universe column present (zeros never traded)
        if c not in weights.columns:
            weights[c] = np.where(weights.notna().any(axis=1), 0.0, np.nan)
    weights = weights[list(prices.columns)]
    diag = result.diagnostics()
    diag["start"] = str(start.date())  # every sleeve live (and gate defined)
    issued_rows = weights.dropna(how="all").index
    diag["first_target"] = str(issued_rows[0].date())  # + covariance history
    diag["gated"] = gate is not None
    if gate is not None:
        diag["mean_gate"] = float(gate.reindex(issued_rows).mean().mean())
    weights.attrs["allocator"] = {
        "diagnostics": diag,
        "sleeve_returns": result.sleeve_returns.loc[start:],
    }
    return weights


__all__ = ["DEFAULTS", "build_weights", "trend_gate"]
