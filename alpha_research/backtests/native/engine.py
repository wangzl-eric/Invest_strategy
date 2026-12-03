"""The native event-driven backtest engine (the "cerebro" of this package).

Design lineage:

* **backtrader (Cerebro)** — one orchestrator wires data + strategy + broker +
  analyzers and drives a single bar loop. Users assemble parts and call
  ``run()``.
* **vnpy** — a strict per-bar event loop: every bar the strategy is *pushed*
  state and *emits* orders that the broker turns into trades; nothing is
  computed across the whole panel at once.
* **qlib** — look-ahead is prevented *structurally*. The strategy only ever sees
  ``history`` sliced to ``[:current_bar]`` and trades execute on a configurable
  delay (decision at close *t*, fill at *t* or *t+1*), so the execution
  convention is explicit rather than implied by a ``.shift()`` buried in vector
  code.

Rigor guarantees:

1. **No look-ahead** — ``Context.history`` never contains rows after the
   decision bar; the engine asserts this.
2. **Reconcilable** — run cost-free with daily rebalancing and the net returns
   match ``review.engine.run_weights_backtest`` (shift_bars=1) to ~1e-9.
3. **Accounting closure** — equity is always ``cash + Σ position value``; costs
   leave the book via cash, never by an ad-hoc subtraction from returns.
"""

from __future__ import annotations

from typing import Any, Dict, List, Mapping, Optional

import numpy as np
import pandas as pd

from alpha_research.backtests.costs.slippage import SlippageModel
from alpha_research.backtests.costs.transaction_costs import CostModel

from .analyzers import AnalysisInput, Analyzer, default_analyzers
from .broker import SimBroker
from .results import BacktestResult
from .strategy import Context, Strategy

TRADING_DAYS = 252


class BacktestEngine:
    """Assemble data + strategy + broker + analyzers and run a bar loop.

    Args:
        prices: Wide close-price frame (DatetimeIndex x symbol). Used for both
            valuation and (by default) execution.
        initial_cash: Starting cash.
        cost_model: Commission model (default: zero — opt into frictions).
        slippage_model: Fill-impact model (default: zero).
        allow_short: Permit negative positions.
        execution_delay: Bars between a decision (at bar *t*'s close) and its
            fill. 0 = fill at the same close (≡ vectorized ``shift_bars=1``);
            1 = fill at the next bar (≡ ``shift_bars=2``).
        exec_prices: Optional separate execution-price frame (e.g. opens). When
            given, fills use these prices; valuation still uses ``prices``.
            Opens with ``execution_delay=1`` = decide at the close of *t*, fill
            at the open of *t+1* (MOO, D11).
        cash_rate: Optional DAILY risk-free rate (decimal, date-indexed, PIT).
            Cash held into bar *t* earns ``cash_rate[t]``; a negative balance
            (margin) pays it plus ``financing_spread / 252``.
        financing_spread: Annual spread over the risk-free rate on borrowing.
        analyzers: Analyzer instances to run (default: the standard four).
        hold_days: Optional ``{symbol: calendar days}`` minimum hold (DX38),
            enforced by the broker per lot, FIFO (``backtests.hold``).
    """

    def __init__(
        self,
        prices: pd.DataFrame,
        *,
        initial_cash: float = 100_000.0,
        cost_model: Optional[CostModel] = None,
        slippage_model: Optional[SlippageModel] = None,
        allow_short: bool = True,
        execution_delay: int = 0,
        exec_prices: Optional[pd.DataFrame] = None,
        cash_rate: Optional[pd.Series] = None,
        financing_spread: float = 0.0,
        analyzers: Optional[List[Analyzer]] = None,
        hold_days: Optional[Mapping[str, int]] = None,
        futures: Optional[Mapping[str, Any]] = None,
        rolls: Optional[Any] = None,
    ) -> None:
        if not isinstance(prices.index, pd.DatetimeIndex):
            raise ValueError("prices must have a DatetimeIndex")
        if execution_delay < 0:
            raise ValueError("execution_delay must be >= 0")
        if prices.index.has_duplicates:
            raise ValueError(
                "prices index has duplicate timestamps — de-duplicate before "
                "backtesting (duplicates corrupt the bar loop and turnover)"
            )
        if prices.shape[1] == 0:
            raise ValueError("prices has no columns (no tradable symbols)")
        # Drop columns that are entirely NaN — they can never be traded and only
        # pollute weight/exposure bookkeeping.
        all_nan = prices.columns[prices.isna().all()]
        self.prices = prices.drop(columns=list(all_nan)).sort_index()
        if self.prices.shape[1] == 0:
            raise ValueError("every price column is all-NaN — nothing to trade")
        self.exec_prices = (
            exec_prices.reindex(index=self.prices.index, columns=self.prices.columns)
            if exec_prices is not None
            else self.prices
        )
        self.initial_cash = float(initial_cash)
        self.execution_delay = int(execution_delay)
        self.cash_rate = (
            cash_rate.reindex(self.prices.index).ffill().fillna(0.0)
            if cash_rate is not None
            else None
        )
        self.financing_spread = float(financing_spread)
        self.total_interest = 0.0
        self.broker = SimBroker(
            initial_cash=initial_cash,
            cost_model=cost_model,
            slippage_model=slippage_model,
            allow_short=allow_short,
            hold_days=hold_days,
            futures=futures,
        )
        # UP-6 F2: an object with ``rolls_on(day) -> [(symbol, RollEvent)]``
        # (``native.futures.FuturesBook``); None for share books.
        self.rolls = rolls
        self._multipliers = {s: float(t.multiplier) for s, t in (futures or {}).items()}
        self.analyzers = analyzers if analyzers is not None else default_analyzers()
        self.strategy: Optional[Strategy] = None

    def set_strategy(self, strategy: Strategy) -> "BacktestEngine":
        self.strategy = strategy
        return self

    # -- main loop ---------------------------------------------------------
    def run(self) -> BacktestResult:
        if self.strategy is None:
            raise ValueError("no strategy set — call set_strategy() first")
        if self.prices.empty:
            raise ValueError("prices frame is empty")

        strat = self.strategy
        strat.on_start()

        index = self.prices.index
        symbols = list(self.prices.columns)
        delay = self.execution_delay

        equity_records: Dict[pd.Timestamp, float] = {}
        weight_rows: Dict[pd.Timestamp, Dict[str, float]] = {}
        position_rows: Dict[pd.Timestamp, Dict[str, float]] = {}
        turnover_records: Dict[pd.Timestamp, float] = {}
        pending: Dict[int, List] = {}
        # symbol -> shares sent but not yet filled (only non-empty for delay >= 2)
        in_flight: Dict[str, float] = {}
        fill_bars: List[int] = []
        close_arr = self.prices.to_numpy(dtype=float)
        exec_arr = self.exec_prices.to_numpy(dtype=float)
        rate_arr = (
            self.cash_rate.to_numpy(dtype=float) if self.cash_rate is not None else None
        )
        daily_spread = self.financing_spread / TRADING_DAYS

        for i, d in enumerate(index):
            close_prices = dict(zip(symbols, close_arr[i].tolist()))
            exec_prices = dict(zip(symbols, exec_arr[i].tolist()))

            # 0. Cash leg: once the book is live, the balance held overnight into
            #    bar i earns (or, when negative, pays) that day's rate. The warm-up
            #    is skipped so sizing starts from exactly initial_cash.
            if rate_arr is not None and self.broker.trades:
                cash = self.broker.account.cash
                rate = rate_arr[i] if cash >= 0 else rate_arr[i] + daily_spread
                interest = cash * rate
                self.broker.account.cash += interest
                self.total_interest += interest

            # 0b. Futures rolls at this session's settle (UP-6 F2), before fills:
            #     the roll table is point in time, so this uses nothing after d.
            traded_notional = 0.0
            if self.rolls is not None:
                for sym, event in self.rolls.rolls_on(d):
                    for trade in self.broker.roll(sym, event, d):
                        traded_notional += trade.notional

            # 1. Fill any orders scheduled to execute on this bar (delay > 0).
            for order in pending.pop(i, []):
                in_flight[order.symbol] = in_flight.get(order.symbol, 0.0) - float(
                    order.quantity
                )
                trade = self.broker.execute(order, exec_prices.get(order.symbol), d)
                if trade is not None:
                    traded_notional += trade.notional
            if traded_notional > 0:
                fill_bars.append(i)

            # 2. Decision: hand the strategy state through `now` (no future rows).
            #    NO-LOOK-AHEAD GUARANTEE: history is sliced to [:i+1] so its last
            #    row is exactly the decision bar `d`. This is an always-on check
            #    (not `assert`, which `python -O` would strip) — the single most
            #    important invariant of the engine. A target set here only earns
            #    *forward* returns (it is filled at `d`'s close or later and
            #    marked at the next bar), so it can never use information that
            #    was not knowable at `d`.
            history = self.prices.iloc[: i + 1]
            if history.index[-1] != d:  # pragma: no cover - invariant guard
                raise RuntimeError(
                    "look-ahead guard tripped: history extends beyond the "
                    f"decision bar ({history.index[-1]} > {d})"
                )
            pre_equity = self.broker.equity(close_prices)
            positions = {
                s: p.quantity for s, p in self.broker.account.positions.items()
            }
            # Orders already sent (delay >= 2) count as held, so the strategy
            # does not send them again.
            for sym, qty in in_flight.items():
                if abs(qty) > 1e-12:
                    positions[sym] = positions.get(sym, 0.0) + qty
            ctx = Context(
                now=d,
                history=history,
                prices=close_prices,
                equity=pre_equity,
                weights=self.broker.weights(close_prices),
                positions=positions,
                deferred=self.broker.deferred,
                multipliers=self._multipliers,
            )
            strat.on_bar(ctx)

            # 3. Route orders: fill now (delay 0) or schedule for bar i+delay.
            if delay == 0:
                for order in ctx.pending_orders:
                    trade = self.broker.execute(order, exec_prices.get(order.symbol), d)
                    if trade is not None:
                        traded_notional += trade.notional
            else:
                exec_idx = i + delay
                if exec_idx < len(index):
                    pending.setdefault(exec_idx, []).extend(ctx.pending_orders)
                    for order in ctx.pending_orders:
                        in_flight[order.symbol] = in_flight.get(
                            order.symbol, 0.0
                        ) + float(order.quantity)

            # 4. Record post-bar state (marked at this bar's close). Futures
            #    variation margin settles to cash at the close (no-op otherwise);
            #    equity is the same before and after it.
            self.broker.settle(close_prices)
            equity_records[d] = self.broker.equity(close_prices)
            weight_rows[d] = self.broker.weights(close_prices)
            position_rows[d] = {
                s: p.quantity for s, p in self.broker.account.positions.items()
            }
            turnover_records[d] = (
                traded_notional / pre_equity if pre_equity > 0 else 0.0
            )

        strat.on_finish()
        self.equity_history = equity_records  # post-bar equity, every bar (untrimmed)

        return self._build_result(
            index,
            symbols,
            equity_records,
            weight_rows,
            position_rows,
            turnover_records,
            first_fill=fill_bars[0] if fill_bars else None,
        )

    # -- assembly ----------------------------------------------------------
    def _build_result(
        self,
        index: pd.DatetimeIndex,
        symbols: List[str],
        equity_records: Dict,
        weight_rows: Dict,
        position_rows: Dict,
        turnover_records: Dict,
        first_fill: Optional[int] = None,
    ) -> BacktestResult:
        equity_full = pd.Series(equity_records).reindex(index)
        positions_full = (
            pd.DataFrame(position_rows).T.reindex(index).fillna(0.0)
            if position_rows
            else pd.DataFrame(index=index)
        )

        # Trim warm-up: returns begin the bar AFTER the first non-flat position,
        # matching run_weights_backtest's `valid` mask (first earning day).
        # With a delayed fill (execution_delay >= 1) the first position opens
        # DURING a bar (e.g. at its open), so that bar already earns open->close
        # and pays the entry commission: returns begin there instead.
        # Returns are computed on the FULL equity series first, then sliced, so
        # the first earning day's return is not lost to pct_change's leading NaN.
        has_pos = (
            positions_full.abs().sum(axis=1) > 1e-12
            if not positions_full.empty
            else pd.Series(False, index=index)
        )
        returns_full = equity_full.ffill().pct_change(fill_method=None)
        first_pos = index.get_loc(has_pos.idxmax()) if has_pos.any() else None
        if (
            first_pos is not None
            and self.execution_delay > 0
            and first_fill is not None
            and first_fill <= first_pos
            and first_fill > 0
        ):
            returns = returns_full.iloc[first_fill:]
        elif first_pos is not None and first_pos + 1 < len(index):
            returns = returns_full.iloc[first_pos + 1 :]
        else:
            returns = returns_full.dropna()

        # Rebase the equity curve to initial_cash over the active window.
        if len(returns) > 0:
            equity = (1.0 + returns).cumprod() * self.initial_cash
        else:
            equity = pd.Series(dtype=float)

        weights_df = (
            pd.DataFrame(weight_rows).T.reindex(returns.index).fillna(0.0)
            if weight_rows
            else pd.DataFrame(index=returns.index)
        )
        positions_df = positions_full.reindex(returns.index).fillna(0.0)
        turnover = pd.Series(turnover_records).reindex(returns.index).fillna(0.0)

        metrics = self._headline_metrics(returns, equity, turnover)

        analysis_in = AnalysisInput(
            returns=returns,
            equity=equity,
            turnover=turnover,
            trades=self.broker.trades,
        )
        analyzer_out = {a.name: a.analyze(analysis_in) for a in self.analyzers}

        equity_curve = pd.DataFrame(
            {"date": equity.index, "portfolio_value": equity.values}
        )
        return BacktestResult(
            daily_returns=returns,
            equity_curve=equity_curve,
            weights=weights_df,
            positions=positions_df,
            turnover=turnover,
            trades=list(self.broker.trades),
            metrics=metrics,
            analyzers=analyzer_out,
        )

    def rebuild_with_returns(
        self, base: BacktestResult, net_returns: pd.Series
    ) -> BacktestResult:
        """Return a new result with ``net_returns`` substituted for the daily
        returns, recomputing the equity curve, headline metrics, and analyzers.

        Used by the parity path (``api._backtest_weights_parity``): the event
        loop supplies the verified gross stream and per-bar weights/positions/
        trades, and this swaps in a net stream derived under a different cost
        convention without re-running the loop.
        """
        net = net_returns.reindex(base.daily_returns.index).astype(float)
        equity = (1.0 + net).cumprod() * self.initial_cash
        turnover = base.turnover
        metrics = self._headline_metrics(net, equity, turnover)
        analysis_in = AnalysisInput(
            returns=net, equity=equity, turnover=turnover, trades=base.trades
        )
        analyzer_out = {a.name: a.analyze(analysis_in) for a in self.analyzers}
        equity_curve = pd.DataFrame(
            {"date": equity.index, "portfolio_value": equity.values}
        )
        return BacktestResult(
            daily_returns=net,
            equity_curve=equity_curve,
            weights=base.weights,
            positions=base.positions,
            turnover=turnover,
            trades=base.trades,
            metrics=metrics,
            analyzers=analyzer_out,
        )

    def _headline_metrics(
        self, returns: pd.Series, equity: pd.Series, turnover: pd.Series
    ) -> Dict[str, float]:
        n = len(returns)
        if n == 0:
            return {"n_days": 0.0}
        total_return = float(equity.iloc[-1] / self.initial_cash - 1.0)
        vol = float(returns.std() * np.sqrt(TRADING_DAYS))
        sharpe = (
            float(returns.mean() / returns.std() * np.sqrt(TRADING_DAYS))
            if returns.std() > 0
            else 0.0
        )
        peak = equity.cummax()
        drawdown = (equity - peak) / peak
        return {
            "total_return": total_return,
            "annualized_return": float((1 + total_return) ** (TRADING_DAYS / n) - 1),
            "volatility": vol,
            "sharpe_ratio": sharpe,
            "max_drawdown": float(drawdown.min()),
            "annual_turnover": float(turnover.mean() * TRADING_DAYS),
            "total_commission": float(self.broker.total_commission),
            "total_slippage": float(self.broker.total_slippage),
            "total_interest": float(self.total_interest),
            "n_days": float(n),
        }


__all__ = ["BacktestEngine"]
