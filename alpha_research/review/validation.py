# 2026-06-14: Independent reconciliation for the shared backtester.
# A second, explicit bar-by-bar implementation of the weights-contract backtest that
# cross-checks the vectorized engine (engine.run_weights_backtest). If the two agree,
# the vectorized result is corroborated; a divergence flags a shift/cost/look-ahead bug.
# Dependency-free (numpy/pandas) so it runs every review. It is a reference loop with the
# *same* frictionless economics as the vectorized engine — not an event-driven engine;
# fill/slippage realism is the native engine's job (alpha_research.backtests.native, D7).
# 2026-06-16: CONSOLIDATED — the independent bar loop now lives in
# alpha_research.backtests.equivalence.reference_returns (single home, shared by the
# cross-engine equivalence harness). This function is a thin comparison wrapper over it,
# so the review gate and the equivalence tests exercise the *same* reference engine.
# 2026-10-23: WP-0.5a — renamed reconcile_event_driven -> reconcile_reference_loop and the
# result keys "event_driven"/"n_bars_event_driven" -> "reference"/"n_bars_reference"
# (the artifact file name engine_reconciliation.json is unchanged).
"""Reference-loop cross-check of the vectorized weights-contract backtest."""

from __future__ import annotations

from typing import Any, Dict, Mapping, Optional

import numpy as np
import pandas as pd

TRADING_DAYS = 252


def reconcile_reference_loop(
    weights: pd.DataFrame,
    prices: pd.DataFrame,
    *,
    cost_bps: float = 5.0,
    shift_bars: int = 1,
    hold_days: Optional[Mapping[str, int]] = None,
) -> Dict[str, Any]:
    """Replay the weights as an explicit per-bar loop and compare to the vectorized engine.

    The reference loop (``backtests.equivalence.reference_returns``, plain numpy) holds the
    target set ``shift_bars`` bars earlier (the execution convention), earns that bar's
    return, and charges ``cost_bps`` on the bar-over-bar weight change — the same economics
    as ``run_weights_backtest`` but computed independently (no vectorized
    ``.shift``/``.diff``), so a mismatch localizes an engine bug. It is *not* an
    event-driven engine: no orders, fills, cash or share accounting.

    Returns a dict with the ``reference`` and ``vectorized`` Sharpe/total-return, the bar
    counts (``n_bars_reference`` / ``n_bars_vectorized``), the max per-day return
    divergence, and ``reconciled`` (True when the two agree to ~1e-9).
    ``hold_days`` (DX38 minimum hold) goes to both, each with its own implementation.
    """
    from alpha_research.backtests.equivalence import reference_returns
    from alpha_research.review.engine import run_weights_backtest

    common = [c for c in weights.columns if c in prices.columns]
    if not common:
        return {"available": False, "reason": "no overlap between weights and prices"}

    kw = {"cost_bps": cost_bps, "shift_bars": shift_bars, "hold_days": hold_days}
    ref = reference_returns(weights, prices, **kw)
    if len(ref) < 2:
        return {"available": False, "reason": "too few bars after alignment"}

    ref_sharpe = (
        float(ref.mean() / ref.std() * np.sqrt(TRADING_DAYS)) if ref.std() > 0 else 0.0
    )
    ref_total = float((1.0 + ref).prod() - 1.0)

    vec = run_weights_backtest(weights, prices, **kw)
    vec_r = vec.daily_returns

    aligned = pd.concat([ref.rename("ref"), vec_r.rename("vec")], axis=1).dropna()
    max_div = (
        float((aligned["ref"] - aligned["vec"]).abs().max())
        if len(aligned)
        else float("nan")
    )
    reconciled = bool(np.isfinite(max_div) and max_div < 1e-9)

    return {
        "available": True,
        "reconciled": reconciled,
        "max_daily_return_divergence": max_div,
        "n_bars_reference": int(len(ref)),
        "n_bars_vectorized": int(len(vec_r)),
        "reference": {"sharpe": ref_sharpe, "total_return": ref_total},
        "vectorized": {
            "sharpe": float(vec.metrics["sharpe_ratio"]),
            "total_return": float(vec.metrics["total_return"]),
        },
        "note": (
            "Independent bar-by-bar replay agrees with the vectorized engine."
            if reconciled
            else "DIVERGENCE — investigate engine shift/cost/look-ahead handling."
        ),
    }


__all__ = ["reconcile_reference_loop"]
