"""Generic composite runner for StrategyManifest v2 (EXECUTION_PLAN v2, WP-2.3, 2026-10-24).

``build_weights(prices, macro, params)`` honours the weights contract like every runner:
target weights at date t use only data <= t and are returned unshifted. ``params`` is
``StrategyManifest.runner_params()``: the manifest's ``signals`` / ``combine`` /
``construct`` blocks and ``rebalance`` frequency, plus the manifest ``params``. A top-level
param named like a construct or combine field overrides it (so the review's ±20/40%
parameter sensitivity reaches ``vol_target`` etc.), and ``<signal>.<param>`` overrides one
signal's parameter.

Flow: registered signals scored on a :class:`SignalBundle` built from the review's own
price frame (dividend-adjusted closes, cut at the last date) → combined forecast
(``alpha_research.portfolio.combine``) → construction (``alpha_research.portfolio.construct``)
→ targets on rebalance dates only (all-NaN rows elsewhere: the engine holds the last target).

Construct methods:

* ``ts_vol_target`` — per-asset vol-scaled forecasts, asset-class risk parity, portfolio vol
  target, caps, idle cash, no-trade band (Track A);
* ``risk_parity`` — the same with a constant long forecast (no signals needed);
* ``xs_rank_topk`` — equal weight on the top-k combined scores, then the portfolio vol target;
* ``fixed_weights`` — constant targets from ``construct.weights`` (e.g. a 60/40 book), issued on
  rebalance dates where every weighted instrument has a price; no signals, no vol target.
"""

from __future__ import annotations

from typing import Any, Dict, Optional

import pandas as pd

from alpha_research.portfolio import combine as comb
from alpha_research.portfolio import construct as cons
from alpha_research.review.engine import rebalance_dates
from alpha_research.signals.bundle import SignalBundle
from alpha_research.signals.registry import (
    load_builtin,
    resolve_signal_fn,
    validate_scores,
)

CONSTRUCT_DEFAULTS: Dict[str, Any] = {
    "method": "ts_vol_target",
    "vol_target": 0.10,
    "vol_window": 63,
    "cov_window": 252,
    "forecast_cap": 2.0,
    "asset_classes": {},
    "max_weight": 0.25,
    "long_only": True,
    "gross_max": 1.0,
    "no_trade_band": 0.0,
    "cash_instruments": [],
    "top_k": None,
    "weights": {},
}
COMBINE_DEFAULTS: Dict[str, Any] = {
    "method": "ew_z",
    "lookback": 252,
    "shrink": 0.5,
    "horizon": 21,
    "cap": 2.0,
}


def _resolved(block: Optional[dict], defaults: dict, params: dict) -> dict:
    out = {**defaults, **(block or {})}
    for key in defaults:
        if key in params and key != "method":
            out[key] = params[key]
    return out


def signal_scores(
    prices: pd.DataFrame, macro: Optional[dict], signals: list, params: dict
) -> Dict[str, pd.DataFrame]:
    """Score every declared signal on a bundle cut at the last price date."""
    load_builtin()
    data: Dict[str, Dict[str, pd.DataFrame]] = {
        "etf_bars": {"close": prices, "tr_index": prices}
    }
    if macro:
        # every date it has: a Friday value dated Saturday must reach Monday (G123)
        data["fred"] = {"value": pd.DataFrame(macro)}
    bundle = SignalBundle(research_clock=prices.index.max(), data=data)
    out = {}
    for ref in signals:
        name = ref["signal"]
        sp = dict(ref.get("params") or {})
        prefix = f"{name}."
        sp.update(
            {k[len(prefix) :]: v for k, v in params.items() if k.startswith(prefix)}
        )
        raw = resolve_signal_fn(name)(bundle, sp)
        out[ref.get("label", name)] = validate_scores(
            raw, list(prices.columns), bundle.research_clock
        )
    return out


def fixed_weights(
    prices: pd.DataFrame, weights: Dict[str, float], cash: list, rebalance: str
) -> pd.DataFrame:
    """Constant targets on rebalance dates where every weighted instrument has a price."""
    if not weights:
        raise ValueError("construct method 'fixed_weights' needs construct.weights")
    missing = sorted(set(weights) - set(prices.columns))
    if missing:
        raise ValueError(f"fixed_weights: no prices for {missing}")
    tradables = prices.drop(columns=cash)
    rebal = rebalance_dates(tradables.index, rebalance)
    live = tradables.loc[rebal, list(weights)].notna().all(axis=1)
    rows = rebal[live.values]
    targets = pd.DataFrame(0.0, index=rows, columns=tradables.columns)
    for t, w in weights.items():
        targets[t] = float(w)
    targets = cons.add_cash(targets, prices, cash)
    return targets.reindex(prices.index)


def build_weights(
    prices: pd.DataFrame, macro: Optional[dict], params: Dict[str, Any]
) -> pd.DataFrame:
    """Composite target weights (unshifted), issued on rebalance dates only."""
    params = dict(params or {})
    c = _resolved(params.get("construct"), CONSTRUCT_DEFAULTS, params)
    k = _resolved(params.get("combine"), COMBINE_DEFAULTS, params)
    signals = list(params.get("signals") or [])
    cash = [t for t in c["cash_instruments"] if t in prices.columns]
    tradables = prices.drop(columns=cash)
    if c["method"] == "fixed_weights":
        return fixed_weights(
            prices, c["weights"], cash, params.get("rebalance", "monthly")
        )
    if c["method"] != "risk_parity" and not signals:
        raise ValueError(f"construct method '{c['method']}' needs at least one signal")

    if signals:
        scores = signal_scores(tradables, macro, signals, params)
        if len(scores) == 1:
            forecast = comb.normalise(next(iter(scores.values()))).clip(
                -k["cap"], k["cap"]
            )
        elif k["method"] == "ic_weighted":
            forecast = comb.ic_weighted(
                scores, tradables, k["lookback"], k["shrink"], k["horizon"], k["cap"]
            )
        else:
            forecast = comb.ew_z(scores, k["cap"])
    else:  # risk parity: constant long forecast where the asset has a price
        forecast = (
            tradables.notna().astype(float).where(tradables.notna()) * c["forecast_cap"]
        )

    if c["method"] == "xs_rank_topk":
        if not c["top_k"]:
            raise ValueError("xs_rank_topk needs construct.top_k")
        raw = cons.xs_rank_topk(forecast, int(c["top_k"]))
    else:
        if c["long_only"]:
            forecast = forecast.clip(lower=0.0)
        pos = cons.vol_scaled_positions(
            forecast, tradables, c["vol_target"], c["vol_window"], c["forecast_cap"]
        )
        raw = cons.class_risk_parity(pos, c["asset_classes"])

    rebal = rebalance_dates(tradables.index, params.get("rebalance", "monthly"))
    rebal = rebal[raw.loc[rebal].notna().any(axis=1).values]
    scaled = cons.scale_to_portfolio_vol(
        raw, tradables, c["vol_target"], c["cov_window"], c["gross_max"], rows=rebal
    )
    targets = cons.cap_weights(scaled.loc[rebal], c["max_weight"], c["long_only"])
    targets = targets.dropna(how="all").fillna(0.0)
    targets = cons.add_cash(targets, prices, cash)
    targets = cons.apply_no_trade_band(targets, c["no_trade_band"])
    return targets.reindex(prices.index)


__all__ = [
    "build_weights",
    "fixed_weights",
    "signal_scores",
    "CONSTRUCT_DEFAULTS",
    "COMBINE_DEFAULTS",
]
