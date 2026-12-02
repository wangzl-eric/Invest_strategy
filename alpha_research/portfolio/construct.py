"""Portfolio construction for composite strategies (EXECUTION_PLAN v2, WP-2.3, 2026-10-24).

Every function maps frames indexed by date to frames indexed by date, and row *t* uses
input rows <= *t* only (rolling windows, positive shifts) — the weights contract: the
composite runner returns *unshifted* targets and the review engine applies execution.

Pipeline used by ``alpha_research.backtests.runners.composite``:

1. ``vol_scaled_positions`` — forecast in [-cap, cap] → risk-normalised position per asset:
   ``f / cap × vol_target / σ_i`` (σ = trailing realised vol), so every asset at full
   forecast would run at ``vol_target`` on its own;
2. ``class_risk_parity`` — equal risk budget per asset class, split equally across the
   class's live assets (assets with no price yet do not dilute their class);
3. ``scale_to_portfolio_vol`` — one scalar per date so the ex-ante portfolio vol on the
   trailing covariance hits ``vol_target`` (this is the diversification multiplier),
   capped so gross exposure ≤ ``gross_max``;
4. ``cap_weights`` — long-only clip and a per-asset cap;
5. ``add_cash`` — the unused budget goes to the first cash ETF already trading
   (SGOV before BIL), otherwise it stays in the engine's risk-free cash leg;
6. ``apply_no_trade_band`` — on the rebalance rows, an asset whose target moved less than
   the band keeps its previous weight.
"""

from __future__ import annotations

from typing import Dict, Iterable, Optional, Sequence

import numpy as np
import pandas as pd

from alpha_research.signals.features.price import realized_vol

TRADING_DAYS = 252
GROSS_MAX_LIMIT = 1.5  # EXECUTION_PLAN §4 WP-2.3: gross ≤ 1.5×


def vol_scaled_positions(
    forecast: pd.DataFrame,
    prices: pd.DataFrame,
    vol_target: float = 0.10,
    vol_window: int = 63,
    forecast_cap: float = 2.0,
) -> pd.DataFrame:
    """Forecast → position at ``vol_target`` per asset when the forecast is at its cap."""
    sigma = realized_vol(prices, vol_window).reindex_like(forecast)
    f = forecast.clip(-forecast_cap, forecast_cap) / forecast_cap
    return f * vol_target / sigma.where(sigma > 0)


def class_risk_parity(
    positions: pd.DataFrame, asset_classes: Optional[Dict[str, str]] = None
) -> pd.DataFrame:
    """Equal risk budget per asset class, split equally within the class.

    ``asset_classes`` maps ticker → class; unmapped tickers form their own class. A cell is
    live when its position is not NaN (the asset has enough history).
    """
    classes = pd.Series(
        {c: (asset_classes or {}).get(c, c) for c in positions.columns}, dtype=object
    )
    live = positions.notna()
    budget = pd.DataFrame(0.0, index=positions.index, columns=positions.columns)
    n_classes = pd.Series(0, index=positions.index)
    for cls in classes.unique():
        cols = classes.index[classes == cls]
        n_live = live[cols].sum(axis=1)
        budget[cols] = live[cols].astype(float).div(n_live.where(n_live > 0), axis=0)
        n_classes += (n_live > 0).astype(int)
    return positions * budget.div(n_classes.where(n_classes > 0), axis=0)


def scale_to_portfolio_vol(
    weights: pd.DataFrame,
    prices: pd.DataFrame,
    vol_target: float = 0.10,
    cov_window: int = 252,
    gross_max: float = 1.0,
    rows: Optional[Iterable[pd.Timestamp]] = None,
) -> pd.DataFrame:
    """Scale each row so the ex-ante vol (trailing covariance, rows <= t) is ``vol_target``.

    Only ``rows`` (default: all) are computed — the runner passes its rebalance dates,
    which keeps the per-date covariance cheap. The scalar is capped so gross ≤ ``gross_max``.
    """
    if gross_max > GROSS_MAX_LIMIT:
        raise ValueError(f"gross_max {gross_max} exceeds the {GROSS_MAX_LIMIT}× limit")
    rets = prices.ffill().pct_change(fill_method=None)
    out = pd.DataFrame(np.nan, index=weights.index, columns=weights.columns)
    for t in rows if rows is not None else weights.index:
        w = weights.loc[t].fillna(0.0)
        if not w.abs().sum():
            out.loc[t] = 0.0
            continue
        hist = rets.loc[:t, w.index].tail(cov_window)
        if len(hist) < min(cov_window, 60):
            continue  # not enough history for a covariance yet
        cov = hist.cov().fillna(0.0).values * TRADING_DAYS
        vol = float(np.sqrt(max(w.values @ cov @ w.values, 0.0)))
        if vol <= 0:
            continue
        k = min(vol_target / vol, gross_max / w.abs().sum())
        out.loc[t] = w * k
    return out


def cap_weights(
    weights: pd.DataFrame, max_weight: float = 0.25, long_only: bool = True
) -> pd.DataFrame:
    w = weights.clip(lower=0.0) if long_only else weights
    return w.clip(-max_weight, max_weight)


def add_cash(
    weights: pd.DataFrame, prices: pd.DataFrame, cash_instruments: Sequence[str]
) -> pd.DataFrame:
    """Put ``1 − Σw`` (when positive) in the first cash ETF with a price on that date."""
    cash = [c for c in cash_instruments if c in prices.columns]
    if not cash:
        return weights
    out = weights.copy()
    for c in cash:
        if c not in out.columns:
            out[c] = 0.0
    idle = (1.0 - weights.drop(columns=cash, errors="ignore").sum(axis=1)).clip(
        lower=0.0
    )
    taken = pd.Series(False, index=out.index)
    for c in cash:
        has_px = prices[c].reindex(out.index).notna()
        put = has_px & ~taken & out.notna().any(axis=1)
        out.loc[put, c] = idle[put]
        taken |= has_px
    return out


def apply_no_trade_band(targets: pd.DataFrame, band: float = 0.0) -> pd.DataFrame:
    """Path-dependent: keep the previous weight where the target moved less than ``band``."""
    if band <= 0 or targets.empty:
        return targets
    out = targets.copy()
    prev = None
    for t in targets.index:
        row = targets.loc[t]
        if prev is not None:
            keep = (row - prev).abs() < band
            row = row.where(~keep, prev)
            out.loc[t] = row
        prev = row
    return out


def xs_rank_topk(scores: pd.DataFrame, k: int) -> pd.DataFrame:
    """Equal weight on the ``k`` highest positive scores per date (long-only selection)."""
    rank = scores.where(scores > 0).rank(axis=1, ascending=False, method="first")
    pick = rank <= k
    n = pick.sum(axis=1)
    return pick.astype(float).div(n.where(n > 0), axis=0).where(scores.notna())


__all__ = [
    "GROSS_MAX_LIMIT",
    "add_cash",
    "apply_no_trade_band",
    "cap_weights",
    "class_risk_parity",
    "scale_to_portfolio_vol",
    "vol_scaled_positions",
    "xs_rank_topk",
]
