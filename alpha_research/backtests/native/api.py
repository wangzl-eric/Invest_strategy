"""User-friendly one-call entry points for the native engine.

These wrap the ``BacktestEngine`` for the two most common workflows so a
researcher never has to touch the broker/analyzer plumbing for a basic run:

* ``backtest_weights`` — backtest a precomputed target-weights frame (the repo
  "weights contract"). The signature deliberately mirrors
  ``review.engine.run_weights_backtest`` (``cost_bps`` / ``shift_bars`` /
  ``initial_cash``) so it is a drop-in alternative with realistic share-based
  accounting.
* ``backtest_strategy`` — backtest a ``Strategy`` subclass or a
  ``fn(ctx) -> {symbol: weight}`` closure.

``shift_bars`` maps to the engine's ``execution_delay`` as ``shift_bars - 1`` so
the execution convention lines up exactly with the vectorized engine and the
manifest ``ExecutionConvention``. ``exec_prices`` (opens) is the one exception:
like ``open_prices`` in the vectorized engine it needs ``shift_bars=1`` and fills
at the next bar's open (``execution_delay=1``, MOO, D11).

``sizer``, ``cost_model``, ``cash_rate`` and ``financing_spread`` turn the run into
the executable replay of WP-3.2 (see ``alpha_research.review.replay``).
"""

from __future__ import annotations

from typing import Callable, Dict, Mapping, Optional, Union

import pandas as pd

from alpha_research.backtests.costs.slippage import FixedSlippageModel, SlippageModel
from alpha_research.backtests.costs.transaction_costs import (
    CostModel,
    ProportionalCostModel,
)

from ..hold import apply_min_hold
from .analyzers import default_analyzers
from .engine import BacktestEngine
from .results import BacktestResult
from .strategy import CallableStrategy, Context, Strategy, WeightsStrategy


def backtest_weights(
    weights: pd.DataFrame,
    prices: pd.DataFrame,
    *,
    cost_bps: float = 5.0,
    shift_bars: int = 1,
    initial_cash: float = 100_000.0,
    slippage_bps: float = 0.0,
    allow_short: bool = True,
    rebalance_every_bar: bool = True,
    cost_basis: str = "traded",
    analyzers: Optional[list] = None,
    exec_prices: Optional[pd.DataFrame] = None,
    cost_model: Optional[CostModel] = None,
    sizer: Optional[Callable] = None,
    cash_rate: Optional[pd.Series] = None,
    financing_spread: float = 0.0,
    hold_days: Optional[Mapping[str, int]] = None,
) -> BacktestResult:
    """Backtest a target-weights frame with the native event-driven engine.

    Args mirror ``run_weights_backtest`` plus event-driven extras
    (``slippage_bps``, ``rebalance_every_bar``). Returns a native
    ``BacktestResult`` (richer than the vectorized one: trades, positions,
    per-bar turnover).

    ``cost_basis`` selects how transaction costs are charged:

    * ``"traded"`` (default) — realistic: commission/slippage on the *actual*
      shares filled (includes drift-correction trading and decision-to-fill
      price gap). This is the event-driven engine's honest answer.
    * ``"target"`` — *parity* mode: costs charged on the change in **target
      weights** (the vectorized convention), so the NET PnL reproduces
      ``review.engine.run_weights_backtest`` bit-for-bit. Use this to verify the
      two engines agree (see ``backtests.equivalence``). ``slippage_bps`` is
      ignored in parity mode (the vectorized engine has no slippage concept).

    Replay arguments (``"traded"`` only):

    * ``exec_prices`` — fill prices, e.g. opens: decide at the close of *t*, fill
      at the open of *t+1* (needs ``shift_bars=1``);
    * ``cost_model`` — commission model; replaces the flat ``cost_bps``;
    * ``sizer`` — ``WeightsStrategy`` integer sizing (``portfolio.sizing.ShareSizer``);
    * ``cash_rate`` / ``financing_spread`` — daily rate on cash, plus an annual
      spread on borrowing.

    ``hold_days`` (``{symbol: calendar days}``, DX38) enforces a minimum hold per
    lot, FIFO: on share lots in the broker (``"traded"``), on weight lots of the
    effective targets in parity mode, as the vectorized engine does.
    """
    if shift_bars < 1:
        raise ValueError("shift_bars must be >= 1 (0 would be look-ahead)")
    if cost_basis not in ("traded", "target"):
        raise ValueError("cost_basis must be 'traded' or 'target'")
    if exec_prices is not None and shift_bars != 1:
        raise ValueError(
            "exec_prices fills require shift_bars=1 (decide at t, fill at t+1)"
        )

    if cost_basis == "target":
        if any(x is not None for x in (exec_prices, cost_model, sizer, cash_rate)):
            raise ValueError(
                "parity mode (cost_basis='target') takes no replay arguments"
            )
        return _backtest_weights_parity(
            weights,
            prices,
            cost_bps=cost_bps,
            shift_bars=shift_bars,
            initial_cash=initial_cash,
            allow_short=allow_short,
            rebalance_every_bar=rebalance_every_bar,
            analyzers=analyzers,
            hold_days=hold_days,
        )

    commission: CostModel = cost_model or ProportionalCostModel(cost_bps=cost_bps)
    slippage_model: SlippageModel = FixedSlippageModel(slippage_bps=slippage_bps)
    engine = BacktestEngine(
        prices,
        initial_cash=initial_cash,
        cost_model=commission,
        slippage_model=slippage_model,
        allow_short=allow_short,
        execution_delay=1 if exec_prices is not None else shift_bars - 1,
        exec_prices=exec_prices,
        cash_rate=cash_rate,
        financing_spread=financing_spread,
        analyzers=analyzers if analyzers is not None else default_analyzers(),
        hold_days=hold_days,
    )
    engine.set_strategy(
        WeightsStrategy(weights, rebalance_every_bar=rebalance_every_bar, sizer=sizer)
    )
    return engine.run()


def _target_turnover_cost(
    weights: pd.DataFrame,
    prices: pd.DataFrame,
    *,
    cost_bps: float,
    shift_bars: int,
    on_index: pd.DatetimeIndex,
    effective: Optional[pd.DataFrame] = None,
) -> pd.Series:
    """Canonical turnover cost charged on *target*-weight changes.

    Reproduces ``run_weights_backtest``'s cost term exactly: align targets to the
    price calendar (ffill), apply the execution shift, then charge
    ``cost_bps`` on the one-way bar-over-bar change in effective weights (day 1 =
    full entry). Restricted to ``on_index`` (the native engine's earning days).
    ``effective`` (price calendar x symbol, already shifted) replaces that
    alignment, e.g. targets after the minimum hold.
    """
    if effective is None:
        common = [c for c in weights.columns if c in prices.columns]
        px = prices[common].sort_index()
        effective = (
            weights[common].sort_index().reindex(px.index).ffill().shift(shift_bars)
        )
    w_eff = effective.reindex(on_index).fillna(0.0)
    dw = w_eff.diff().abs()
    if len(dw):
        dw.iloc[0] = w_eff.iloc[0].abs()
    return dw.sum(axis=1) * (cost_bps / 10_000.0)


def _backtest_weights_parity(
    weights: pd.DataFrame,
    prices: pd.DataFrame,
    *,
    cost_bps: float,
    shift_bars: int,
    initial_cash: float,
    allow_short: bool,
    rebalance_every_bar: bool,
    analyzers: Optional[list],
    hold_days: Optional[Mapping[str, int]] = None,
) -> BacktestResult:
    """Native engine in vectorized-parity mode (see ``backtest_weights``).

    Runs the event loop *frictionless* to obtain an independently-computed gross
    return stream, then deducts the canonical target-turnover cost. Because the
    gross matches ``run_weights_backtest`` to machine precision and the cost term
    is identical, the NET PnL matches the vectorized engine exactly for any
    ``shift_bars``.

    The vectorized shift is emulated on the *price calendar*: targets are aligned
    (ffill) to daily bars and shifted by ``shift_bars - 1`` rows, then run with
    zero execution delay and daily mark-to-target. A native ``execution_delay``
    would instead carry a stale share count to the next bar (realistic drift),
    which is correct for ``"traded"`` mode but breaks bit-for-bit parity.

    A minimum hold is applied to these daily targets as weight lots (fill date =
    the bar), exactly as ``run_weights_backtest`` applies it to its effective
    weights, so parity holds with the hold too.
    """
    del rebalance_every_bar  # parity always marks to target daily
    common = [c for c in weights.columns if c in prices.columns]
    px = prices[common].sort_index()
    daily_target = (
        weights[common].sort_index().reindex(px.index).ffill().shift(shift_bars - 1)
    )
    if hold_days:
        live = daily_target.notna().any(axis=1)
        daily_target = daily_target.copy()
        daily_target.loc[live] = apply_min_hold(
            daily_target.loc[live].fillna(0.0), hold_days, daily_target.index[live]
        )
    engine = BacktestEngine(
        prices,
        initial_cash=initial_cash,
        cost_model=ProportionalCostModel(cost_bps=0.0),
        slippage_model=FixedSlippageModel(slippage_bps=0.0),
        allow_short=allow_short,
        execution_delay=0,
        analyzers=analyzers if analyzers is not None else default_analyzers(),
    )
    engine.set_strategy(WeightsStrategy(daily_target, rebalance_every_bar=True))
    gross_result = engine.run()
    gross = gross_result.daily_returns
    cost = _target_turnover_cost(
        weights,
        prices,
        cost_bps=cost_bps,
        shift_bars=shift_bars,
        on_index=gross.index,
        effective=daily_target.shift(1),
    )
    net = (gross - cost).astype(float)
    return engine.rebuild_with_returns(gross_result, net)


def backtest_strategy(
    strategy: Union[Strategy, Callable[[Context], Optional[Dict[str, float]]]],
    prices: pd.DataFrame,
    *,
    cost_bps: float = 5.0,
    shift_bars: int = 1,
    initial_cash: float = 100_000.0,
    slippage_bps: float = 0.0,
    allow_short: bool = True,
    analyzers: Optional[list] = None,
) -> BacktestResult:
    """Backtest a ``Strategy`` subclass or a ``fn(ctx) -> weights`` closure."""
    if shift_bars < 1:
        raise ValueError("shift_bars must be >= 1 (0 would be look-ahead)")
    strat: Strategy = (
        strategy if isinstance(strategy, Strategy) else CallableStrategy(strategy)
    )
    engine = BacktestEngine(
        prices,
        initial_cash=initial_cash,
        cost_model=ProportionalCostModel(cost_bps=cost_bps),
        slippage_model=FixedSlippageModel(slippage_bps=slippage_bps),
        allow_short=allow_short,
        execution_delay=shift_bars - 1,
        analyzers=analyzers if analyzers is not None else default_analyzers(),
    )
    engine.set_strategy(strat)
    return engine.run()


__all__ = ["backtest_weights", "backtest_strategy"]
