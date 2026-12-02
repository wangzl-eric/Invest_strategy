"""Native event-driven replay of a book, as a research-pack stage (WP-2.8 item 7, DX14).

The fast engines (the screen's vectorized book, the review's vectorized backtest) answer
"does it work"; this answers "what would the account have made": whole shares, IBKR
per-order commissions with the minimum, slippage on the fill, next-open fills, a cash
leg, and the no-trade band. It is the same replay the formal review uses
(``review.replay.replay_at``), run at the first-live capital ($50k by default).

For a quick-screen PASS and for conditional gates it is a **diagnostic**: it never
changes a verdict. It is saved as stage ``05b_native`` so the adversarial review (and the
owner) sees executability before a proposal is written.
"""

from __future__ import annotations

from typing import Any, Dict, Optional

import numpy as np
import pandas as pd

from alpha_research.factory.config import FactoryConfig, load_factory_config
from alpha_research.review.replay import replay_at, replay_band

TRADING_DAYS = 252


def _stats(r: pd.Series) -> Dict[str, Optional[float]]:
    r = r.dropna()
    if len(r) < 20 or r.std() == 0:
        return {
            "ann_return": None,
            "ann_vol": None,
            "sharpe": None,
            "max_drawdown": None,
        }
    eq = (1 + r).cumprod()
    vol = float(r.std() * np.sqrt(TRADING_DAYS))
    ann = float(r.mean() * TRADING_DAYS)
    return {
        "ann_return": ann,
        "ann_vol": vol,
        "sharpe": ann / vol,
        "max_drawdown": float((eq / eq.cummax() - 1).min()),
    }


def _monthly(r: pd.Series) -> pd.Series:
    return (1 + r).resample(pd.offsets.MonthEnd()).prod() - 1


def native_book(
    weights: pd.DataFrame,
    close: pd.DataFrame,
    *,
    open_: Optional[pd.DataFrame] = None,
    rf_daily: Optional[pd.Series] = None,
    capital: Optional[float] = None,
    cost_id: str = "ibkr_tiered",
    slippage_bps: float = 5.0,
    allow_short: bool = True,
    vectorized_excess: Optional[pd.Series] = None,
    config: Optional[FactoryConfig] = None,
) -> Dict[str, Any]:
    """Replay held target ``weights`` (decided at the close of t) at ``capital``.

    ``close`` marks the book (total-return / back-adjusted closes); ``open_`` are the
    fill prices of t+1 (MOO). Returns ``{"returns", "excess", "weights", "summary"}``:
    the daily net return, the same in excess of ``rf_daily``, the realised weights
    (cash = 1 − their sum) and a JSON-able summary. ``vectorized_excess`` (the fast
    engine's net excess return on the same book) adds the gap between the engines.
    """
    config = config or load_factory_config()
    capital = float(capital or config.first_live_capital())
    band, band_source = replay_band(config)
    cols = [c for c in weights.columns if c in close.columns]
    # the engines' NaN rule: an all-NaN row issues no target (the last one holds); a NaN
    # cell inside an issued row is no position
    w = weights[cols].sort_index()
    issued = w.notna().any(axis=1)
    w = w[issued].fillna(0.0).reindex(close.index).ffill().fillna(0.0)
    first = w.abs().sum(axis=1).gt(0)
    if not first.any():
        raise ValueError("the book never holds anything")
    start = first[first].index[0]
    w, px = w.loc[start:], close[cols].loc[start:]
    exec_px = open_[cols].loc[start:] if open_ is not None else None
    rf = (
        rf_daily.reindex(px.index).ffill().fillna(0.0)
        if rf_daily is not None
        else pd.Series(0.0, index=px.index)
    )
    native = replay_at(
        w,
        px,
        capital,
        cost_id=cost_id,
        bps=slippage_bps,
        band=band,
        shift_bars=1,
        exec_prices=exec_px,
        cash_rate=rf,
        financing_spread=config.financing_spread(),
        allow_short=allow_short,
    )
    r = native.daily_returns.astype(float)
    ex = r - rf.reindex(r.index).fillna(0.0)
    held = native.weights.reindex(columns=cols).fillna(0.0)
    years = max(len(r) / TRADING_DAYS, 1e-9)
    avg_eq = float(native.equity_curve["portfolio_value"].mean())
    m = native.metrics
    summary: Dict[str, Any] = {
        "engine": "native_replay",
        "capital": capital,
        "fills": "next open (MOO)" if exec_px is not None else "next close",
        "cost_model": f"{cost_id} + {slippage_bps:g} bps slippage",
        "band": band,
        "band_source": band_source,
        "allow_short": allow_short,
        "window": [str(r.index[0].date()), str(r.index[-1].date())],
        "net": _stats(r),
        "excess": _stats(ex),
        "n_orders": len(native.trades),
        "orders_per_year": len(native.trades) / years,
        "commission_bps_per_year": float(m.get("total_commission", 0.0))
        / avg_eq
        / years
        * 1e4,
        "slippage_bps_per_year": float(m.get("total_slippage", 0.0))
        / avg_eq
        / years
        * 1e4,
        "interest_total": float(m.get("total_interest", 0.0)),
        "mean_cash_weight": float((1 - held.sum(axis=1)).mean()),
        "short_weight_mean": float(held.clip(upper=0).sum(axis=1).abs().mean()),
        "ending_value": float(native.equity_curve["portfolio_value"].iloc[-1]),
    }
    if vectorized_excess is not None:
        j = pd.concat(
            [ex.rename("native"), vectorized_excess.rename("vectorized")], axis=1
        ).dropna()
        if len(j) > 20:
            v = _stats(j["vectorized"])
            n = _stats(j["native"])
            summary["vs_vectorized"] = {
                "n_days": int(len(j)),
                "sharpe_vectorized": v["sharpe"],
                "sharpe_native": n["sharpe"],
                "sharpe_gap": (
                    n["sharpe"] - v["sharpe"]
                    if None not in (n["sharpe"], v["sharpe"])
                    else None
                ),
                "ann_return_gap": n["ann_return"] - v["ann_return"]
                if None not in (n["ann_return"], v["ann_return"])
                else None,
                # monthly: the vectorized books book open-to-open returns two sessions
                # after the decision, the native engine marks close to close
                "tracking_error_annual_monthly": float(
                    (_monthly(j["native"]) - _monthly(j["vectorized"])).std()
                    * np.sqrt(12)
                ),
                "monthly_correlation": float(
                    _monthly(j["native"]).corr(_monthly(j["vectorized"]))
                ),
            }
    return {
        "returns": r.rename("net"),
        "excess": ex.rename("excess"),
        "weights": held,
        "summary": summary,
    }


__all__ = ["native_book"]
