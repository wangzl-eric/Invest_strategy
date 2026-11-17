"""Executable replay inside the review (EXECUTION_PLAN v2, WP-3.2, 2026-11-01; D7, D11).

The vectorized engine answers "does the signal work"; this module answers "what would
the account have made". It replays the same target weights through the native
event-driven engine with whole shares, IBKR per-order commissions, slippage on the
fill price, next-open fills and a cash / financing leg. **The replay at design capital
is the review's primary stream**: PSR/DSR, the kill checks, spanning, correlations and
the headline metrics are computed on it. ``first_live`` capital is reported next to it.
Cost and parameter sensitivity stay vectorized (they rerun many times), and so does
the equal-weight baseline.

Limits to keep in mind when reading a replay:

* prices are the review's (back-adjusted) series, so past share counts and per-share
  fees are approximate and dividends arrive through the price, not as cash;
* orders are sized on the decision bar's close and filled at the next open, so a gap
  up can leave a small negative cash balance, which pays the financing rate;
* fills assume MOO liquidity at the open: no volume limit, no market impact.

An ETF off the exempt list keeps its DX38 minimum hold here too (per lot, FIFO, calendar
days; ``alpha_research.backtests.hold``): the broker sells only shares held long enough
and re-sends the rest until they are. ``replay.json`` records how many instruments carry
the hold, never which.
"""

from __future__ import annotations

from typing import Any, Dict, List, Mapping, Optional, Tuple

import numpy as np
import pandas as pd

from alpha_research.backtests.costs.ibkr import IBKRCommission, ibkr_cost
from alpha_research.backtests.costs.transaction_costs import ProportionalCostModel
from alpha_research.backtests.native import backtest_weights
from alpha_research.backtests.native.results import BacktestResult as NativeResult
from alpha_research.factory.config import FactoryConfig
from alpha_research.portfolio.sizing import ShareSizer, granularity_report
from alpha_research.review.engine import BacktestResult, summary_metrics

TRADING_DAYS = 252
# Provisional width while factory_config has no execution.no_trade_band_weight
# (owner-only file): D11 and execution.no_trade_band say a band applies, but no
# width was set. Recorded in replay.json as band_source="provisional_default".
PROVISIONAL_BAND = 0.01


def replay_band(config: FactoryConfig) -> Tuple[float, str]:
    """No-trade band for the replay and where it came from."""
    band = config.no_trade_band_weight()
    if band is None:
        return PROVISIONAL_BAND, "provisional_default"
    return band, "factory_config"


def replay_at(
    weights: pd.DataFrame,
    prices: pd.DataFrame,
    capital: float,
    *,
    cost_id: str,
    bps: float,
    band: float,
    shift_bars: int,
    exec_prices: Optional[pd.DataFrame] = None,
    cash_rate: Optional[pd.Series] = None,
    financing_spread: float = 0.0,
    allow_short: bool = True,
    hold_days: Optional[Mapping[str, int]] = None,
) -> NativeResult:
    """One integer-share replay at ``capital``.

    IBKR models use ``bps`` as half-spread slippage on the fill price, as in the
    vectorized engine; ``proportional`` charges ``bps`` as commission instead.
    """
    schedule = ibkr_cost(cost_id, capital)
    if schedule is not None:
        commission = IBKRCommission(schedule)
        slippage_bps = bps
    else:
        commission = ProportionalCostModel(cost_bps=bps)
        slippage_bps = 0.0
    px = prices.sort_index().ffill()  # a missing bar must not zero a holding's value
    symbols = [c for c in weights.columns if c in px.columns]
    return backtest_weights(
        weights[symbols],
        px[symbols],
        shift_bars=shift_bars,
        initial_cash=capital,
        slippage_bps=slippage_bps,
        cost_model=commission,
        sizer=ShareSizer(symbols, band=band),
        exec_prices=exec_prices,
        cash_rate=cash_rate,
        financing_spread=financing_spread,
        allow_short=allow_short,
        analyzers=[],
        hold_days=hold_days,
    )


def to_review_result(
    native: NativeResult,
    capital: float,
    bps: float,
    target_weights: pd.DataFrame,
    rf_daily: Optional[pd.Series] = None,
) -> BacktestResult:
    """A native replay as the review's ``BacktestResult``.

    ``weights`` stays the vectorized effective target book: the reports read its
    changes as buy/sell signals, and held weights drift every day.
    """
    net = native.daily_returns.astype(float)
    rf = (
        rf_daily.reindex(net.index).ffill().fillna(0.0)
        if rf_daily is not None
        else pd.Series(0.0, index=net.index)
    )
    excess = net - rf
    metrics = summary_metrics(net, excess, native.turnover, bps, capital)
    for key in ("total_commission", "total_slippage", "total_interest"):
        metrics[key] = float(native.metrics.get(key, 0.0))
    return BacktestResult(
        daily_returns=net,
        equity_curve=native.equity_curve,
        weights=target_weights,
        metrics=metrics,
        excess_returns=excess,
    )


def _replay_row(native: NativeResult, review: BacktestResult, capital: float) -> Dict:
    m = review.metrics
    years = max(m["n_days"] / TRADING_DAYS, 1e-9)
    n_orders = len(native.trades)
    avg_equity = float(native.equity_curve["portfolio_value"].mean())
    return {
        "capital": capital,
        **m,
        "n_orders": n_orders,
        "orders_per_year": n_orders / years,
        "commission_bps_per_year": m["total_commission"] / avg_equity / years * 1e4,
        "slippage_bps_per_year": m["total_slippage"] / avg_equity / years * 1e4,
    }


def _gap(replay: BacktestResult, screening: BacktestResult) -> Dict[str, float]:
    """Replay vs vectorized: what executability costs."""
    joined = pd.concat(
        [replay.daily_returns.rename("r"), screening.daily_returns.rename("v")], axis=1
    ).dropna()
    diff = joined["r"] - joined["v"]
    return {
        "sharpe_replay_minus_vectorized": replay.metrics["sharpe_ratio"]
        - screening.metrics["sharpe_ratio"],
        "cagr_replay_minus_vectorized": replay.metrics["annualized_return"]
        - screening.metrics["annualized_return"],
        "tracking_error_annual": float(diff.std() * np.sqrt(TRADING_DAYS)),
        "daily_return_correlation": float(joined["r"].corr(joined["v"])),
        "n_days_compared": int(len(joined)),
    }


def _fill_label(shift_bars: int, open_prices: Optional[pd.DataFrame]) -> str:
    if open_prices is not None:
        return "next open (MOO)"
    return "decision close" if shift_bars == 1 else f"close of t+{shift_bars - 1}"


def run_replays(
    weights: pd.DataFrame,
    prices: pd.DataFrame,
    screening: BacktestResult,
    *,
    config: FactoryConfig,
    cost_id: str,
    bps: float,
    shift_bars: int,
    open_prices: Optional[pd.DataFrame] = None,
    rf_daily: Optional[pd.Series] = None,
    sweep: bool = False,
    hold_days: Optional[Mapping[str, int]] = None,
) -> Tuple[BacktestResult, NativeResult, Dict[str, Any]]:
    """Replay at design and first-live capital.

    Returns ``(primary, native, payload)``: the design-capital replay as the review's
    primary result, the native result behind it (trades, positions), and the
    ``replay.json`` payload. ``sweep`` keeps only the design-capital replay (what the
    gates read) and skips the first-live replay and the granularity report.
    ``hold_days`` defaults to the minimum hold the vectorized ``screening`` run applied,
    so both engines trade under the same rule.
    """
    if hold_days is None:
        hold_days = screening.hold_days
    band, band_source = replay_band(config)
    design = config.design_capital()
    capitals: List[float] = list(dict.fromkeys([design, config.first_live_capital()]))
    if sweep:
        capitals = [design]
    rows: Dict[str, Dict[str, Any]] = {}
    primary: Optional[BacktestResult] = None
    primary_native: Optional[NativeResult] = None
    for capital in capitals:
        native = replay_at(
            weights,
            prices,
            capital,
            cost_id=cost_id,
            bps=bps,
            band=band,
            shift_bars=shift_bars,
            exec_prices=open_prices,
            cash_rate=rf_daily,
            financing_spread=config.financing_spread(),
            hold_days=hold_days,
        )
        review = to_review_result(native, capital, bps, screening.weights, rf_daily)
        rows[f"{capital:.0f}"] = _replay_row(native, review, capital)
        if capital == design:
            primary, primary_native = review, native
    symbols = [c for c in weights.columns if c in prices.columns]
    payload = {
        "engine": "native_replay",
        "fills": _fill_label(shift_bars, open_prices),
        "shift_bars": shift_bars,
        "cost_model": cost_id,
        "slippage_or_commission_bps": bps,
        "band": band,
        "band_source": band_source,
        "price_basis": "review prices (back-adjusted); share counts are approximate",
        "design_capital": design,
        "capitals": rows,
        "vectorized": dict(screening.metrics),
        "gap_vs_vectorized": _gap(primary, screening),
        "granularity": None
        if sweep
        else granularity_report(
            weights[symbols],
            prices[symbols],
            config.report_levels(),
            band=band,
            cost_model=cost_id,
        ),
        "unknown_instruments": ShareSizer(symbols).unknown_instruments,
        "min_hold": {
            "instruments": len([s for s in symbols if (hold_days or {}).get(s, 0)]),
            "rule": "per lot, FIFO, calendar days (DX38)",
        },
    }
    return primary, primary_native, payload


def run_futures_replays(
    weights: pd.DataFrame,
    series: Mapping[str, Any],
    screening: BacktestResult,
    *,
    config: FactoryConfig,
    bps: float,
    rf_daily: Optional[pd.Series] = None,
    sweep: bool = False,
) -> Tuple[BacktestResult, NativeResult, Dict[str, Any]]:
    """Replay a research-only futures book at design and first-live capital (UP-6, DX40).

    Same contract as :func:`run_replays`, on ``backtests.native.futures.micros_replay``:
    whole contracts (a root with a micro trades the micro), fills at settle *t+1*,
    variation margin, per-contract fees, tick slippage, rolls, and interest on all cash.
    ``series`` is ``{root: ContinuousSeries}`` (the futures loader's ``attrs["futures"]``).
    The payload adds the traded symbols, initial margin over equity and the hypothetical
    label (micros held before they were listed); there is no no-trade band.
    """
    from alpha_research.backtests.native.futures import micros_replay

    design = config.design_capital()
    capitals: List[float] = list(dict.fromkeys([design, config.first_live_capital()]))
    if sweep:
        capitals = [design]
    rows: Dict[str, Dict[str, Any]] = {}
    granularity: Dict[str, Any] = {}
    primary: Optional[BacktestResult] = None
    primary_out: Dict[str, Any] = {}
    for capital in capitals:
        out = micros_replay(weights, series, capital, cash_rate=rf_daily)
        native = out["result"]
        review = to_review_result(native, capital, bps, screening.weights, rf_daily)
        rows[f"{capital:.0f}"] = _replay_row(native, review, capital)
        granularity[f"{capital:.0f}"] = out["granularity"]
        if capital == design:
            primary, primary_out = review, out
    hypothetical = {k: v for k, v in primary_out["hypothetical"].items() if k != "mask"}
    payload = {
        "engine": "native_replay_futures",
        "unit": "contracts",
        "fills": "settle t+1 (DX40)",
        "shift_bars": 2,
        "cost_model": "futures_per_contract",
        "slippage_or_commission_bps": bps,
        "band": 0.0,
        "band_source": "none (futures replay trades every target change)",
        "price_basis": "unadjusted settles of the held contract; a micro is priced "
        "off its full-size chain",
        "design_capital": design,
        "capitals": rows,
        "vectorized": dict(screening.metrics),
        "gap_vs_vectorized": _gap(primary, screening),
        "traded": primary_out["traded"],
        "granularity": None if sweep else granularity,
        "margin_to_equity": primary_out["margin_to_equity"],
        "hypothetical": hypothetical,
        "unknown_instruments": [],
        "min_hold": {"instruments": 0, "rule": "none on futures"},
    }
    return primary, primary_out["result"], payload


__all__ = [
    "PROVISIONAL_BAND",
    "replay_at",
    "replay_band",
    "run_futures_replays",
    "run_replays",
    "to_review_result",
]
