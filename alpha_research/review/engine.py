"""Vectorized backtest engine for the weights contract.

Evaluates a target-weights DataFrame (the manifest entrypoint's output)
against close prices under an explicit execution convention. This is the
review pipeline's primary engine; the native event-driven engine
(``alpha_research.backtests.native``) is the executable-replay layer
(EXECUTION_PLAN.md, decision D7).

Execution model: weights computed from data up to bar *t* are shifted by
``shift_bars`` before earning returns, so the strategy function never needs
to (and must not) pre-shift its own output.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Dict, Mapping, Optional, Sequence

import numpy as np
import pandas as pd

from alpha_research.backtests.hold import apply_min_hold

TRADING_DAYS = 252


@dataclass
class BacktestResult:
    """Output of a weights-contract backtest."""

    daily_returns: pd.Series
    equity_curve: pd.DataFrame  # columns: date, portfolio_value
    weights: pd.DataFrame  # effective (post-shift) weights
    metrics: Dict[str, float] = field(default_factory=dict)
    # Daily returns in excess of the risk-free rate (== daily_returns when no
    # cash rate is given). Sharpe, PSR and DSR are computed on these.
    excess_returns: Optional[pd.Series] = None
    # Minimum hold applied (DX38), {symbol: days}; names off-list ETFs, so never
    # serialized — the replay reads it to apply the same rule.
    hold_days: Optional[Dict[str, int]] = None


def summary_metrics(
    net: pd.Series,
    excess: pd.Series,
    turnover: pd.Series,
    cost_bps: float,
    initial_cash: float = 100_000.0,
) -> Dict[str, float]:
    """Headline metrics of a net return stream (Sharpe on excess returns)."""
    equity = (1.0 + net).cumprod() * initial_cash
    peak = equity.cummax()
    drawdown = (equity - peak) / peak

    n_days = len(net)
    vol = float(net.std() * np.sqrt(TRADING_DAYS))
    sharpe = (
        float(excess.mean() / excess.std() * np.sqrt(TRADING_DAYS))
        if excess.std() > 0
        else 0.0
    )
    total_return = float(equity.iloc[-1] / initial_cash - 1.0)
    return {
        "total_return": total_return,
        "annualized_return": float((1 + total_return) ** (TRADING_DAYS / n_days) - 1),
        "volatility": vol,
        "sharpe_ratio": sharpe,
        "max_drawdown": float(drawdown.min()),
        "annual_turnover": float(turnover.mean() * TRADING_DAYS),
        "cost_bps": float(cost_bps),
        "n_days": float(n_days),
    }


def run_weights_backtest(
    weights: pd.DataFrame,
    prices: pd.DataFrame,
    *,
    cost_bps: float = 5.0,
    shift_bars: int = 1,
    initial_cash: float = 100_000.0,
    cash_rate: Optional[pd.Series] = None,
    financing_spread: float = 0.0,
    cost_fn: Optional[Callable[[pd.DataFrame, pd.DataFrame], pd.Series]] = None,
    open_prices: Optional[pd.DataFrame] = None,
    hold_days: Optional[Mapping[str, int]] = None,
    margined: Optional[Sequence[str]] = None,
) -> BacktestResult:
    """Backtest target weights against close prices.

    Args:
        weights: DatetimeIndex x ticker target weights (NaN = no position).
        prices: DatetimeIndex x ticker close prices.
        cost_bps: Proportional cost charged on turnover (one-way, in bps).
        shift_bars: Execution-convention shift (1 = trade at close of the
            signal bar, 2 = conservative next-bar approximation). See
            ``ExecutionConvention.shift_bars``.
        initial_cash: Starting equity for the equity curve.
        cash_rate: Optional DAILY risk-free rate (decimal, date-indexed, PIT).
            The cash weight ``1 - sum(w)`` earns it when positive; when the book
            is levered (``sum(w) > 1``) the borrowed amount pays it plus
            ``financing_spread``. Metrics then use excess returns.
        financing_spread: Annual spread over the risk-free rate on borrowing.
        cost_fn: Optional cost model ``f(abs weight changes, prices) -> daily cost
            as a fraction of NAV`` (e.g. ``costs.ibkr.IBKRFixedCost``); replaces
            the flat ``cost_bps`` charge when given.
        open_prices: When given, positions decided at the close of *t* are
            filled at the OPEN of *t+1* (MOO): day *t+1* earns the overnight gap
            on the previous holdings and open->close on the new ones. Requires
            ``shift_bars=1``.
        hold_days: Optional ``{symbol: calendar days}`` minimum hold (DX38): a
            reduction waits until the weight it sells has been held that long,
            per lot, FIFO; the weight that waits stays in the name
            (``alpha_research.backtests.hold``).
        margined: Columns that are margined futures (UP-6, DX40): no notional changes
            hands, so their weights do not draw on cash. The cash leg is
            ``1 - sum(w)`` over the other columns; a book of futures only earns
            ``cash_rate`` on all of its equity and never borrows.

    Returns:
        BacktestResult with net daily returns, equity curve, effective
        weights, and summary metrics.
    """
    if shift_bars < 1:
        raise ValueError("shift_bars must be >= 1 (0 would be look-ahead)")
    if weights is None or weights.empty:
        raise ValueError("weights frame is empty")
    if not isinstance(weights.index, pd.DatetimeIndex):
        raise ValueError("weights must have a DatetimeIndex")

    common = [c for c in weights.columns if c in prices.columns]
    if not common:
        raise ValueError(
            "no overlap between weight columns and price columns "
            f"(weights: {list(weights.columns)[:5]}...)"
        )

    px = prices[common].sort_index()
    rets = px.ffill().pct_change(fill_method=None)
    if open_prices is not None:
        if shift_bars != 1:
            raise ValueError(
                "open-price fills require shift_bars=1 (decide at t, fill at t+1 open)"
            )
        op = open_prices.reindex(index=px.index, columns=common)
        gap = op / px.shift(1) - 1.0  # previous holdings: close(t) -> open(t+1)
        intraday = px / op - 1.0  # new holdings: open(t+1) -> close(t+1)

    # NaN semantics (formal, shared with the native engine):
    #   * an all-NaN row issues no target -> the previous target is held;
    #   * within an issued row, a NaN cell means NO position (weight 0).
    # Issued targets then hold (ffill) until the next one; the execution shift
    # is applied afterwards.
    w = weights[common].sort_index()
    issued = w.notna().any(axis=1)
    w = w[issued].fillna(0.0).reindex(px.index).ffill()
    w_eff = w.shift(shift_bars)

    # Drop warmup rows where no position exists yet
    valid = w_eff.notna().any(axis=1)
    w_eff = w_eff[valid].fillna(0.0)
    hold = {c: int(hold_days[c]) for c in common if (hold_days or {}).get(c, 0) > 0}
    if hold:
        # fill date of each row's trade: the decision close (t-1), or the open of t
        at = px.index.get_indexer(w_eff.index)
        fill = at if open_prices is not None else np.maximum(at - 1, 0)
        w_eff = apply_min_hold(w_eff, hold, px.index[fill])
    rets = rets.loc[w_eff.index]

    if len(w_eff) < 20:
        raise ValueError(
            f"only {len(w_eff)} usable bars after alignment — too short to review"
        )

    if open_prices is not None:
        w_prev = w_eff.shift(1).fillna(0.0)
        gross = (w_prev * gap.loc[w_eff.index]).fillna(0.0).sum(axis=1) + (
            w_eff * intraday.loc[w_eff.index]
        ).fillna(0.0).sum(axis=1)
    else:
        gross = (w_eff * rets).sum(axis=1)

    # Turnover: one-way sum of |weight changes|; day 1 = full entry.
    dw = w_eff.diff().abs()
    dw.iloc[0] = w_eff.iloc[0].abs()
    turnover = dw.sum(axis=1)
    if cost_fn is not None:
        fill_px = (op if open_prices is not None else px).loc[w_eff.index]
        costs = cost_fn(dw, fill_px).reindex(w_eff.index).fillna(0.0)
    else:
        costs = turnover * (cost_bps / 10_000.0)

    net = (gross - costs).astype(float)

    excess = net
    if cash_rate is not None:
        rf = cash_rate.reindex(net.index).ffill().fillna(0.0)
        funded = [c for c in w_eff.columns if c not in set(margined or ())]
        cash_w = 1.0 - w_eff[funded].sum(axis=1)
        borrow = rf + financing_spread / TRADING_DAYS
        net = net + np.where(cash_w >= 0, cash_w * rf, cash_w * borrow)
        net = pd.Series(net, index=w_eff.index, dtype=float)
        excess = net - rf

    equity = (1.0 + net).cumprod() * initial_cash
    metrics = summary_metrics(net, excess, turnover, cost_bps, initial_cash)

    equity_curve = pd.DataFrame(
        {"date": equity.index, "portfolio_value": equity.values}
    )
    return BacktestResult(
        daily_returns=net,
        equity_curve=equity_curve,
        weights=w_eff,
        metrics=metrics,
        excess_returns=excess,
        hold_days=hold or None,
    )


def rebalance_dates(index: pd.DatetimeIndex, frequency: str) -> pd.DatetimeIndex:
    """Last trading day of each period in ``index`` for a rebalance frequency.

    Always uses actual index dates (never calendar period ends), so the
    result is directly usable as row labels.
    """
    if frequency == "daily":
        return index
    period = {"weekly": "W", "monthly": "M"}.get(frequency, frequency)
    s = index.to_series()
    last_per_period = s.groupby(index.to_period(period)).max()
    return pd.DatetimeIndex(last_per_period.values)


def equal_weight_baseline(
    prices: pd.DataFrame,
    *,
    rebalance: str = "monthly",
    cost_bps: float = 5.0,
    shift_bars: int = 1,
    cash_rate: Optional[pd.Series] = None,
    financing_spread: float = 0.0,
    cost_fn: Optional[Callable[[pd.DataFrame, pd.DataFrame], pd.Series]] = None,
    open_prices: Optional[pd.DataFrame] = None,
    hold_days: Optional[Mapping[str, int]] = None,
    margined: Optional[Sequence[str]] = None,
    listed_only: bool = False,
    start: Optional[pd.Timestamp] = None,
) -> BacktestResult:
    """Equal-weight buy-and-rebalance baseline over the same universe.

    Every reviewed strategy is compared against this naive alternative
    (lesson L6: always compare vs the simplest alternative).

    By default every column has a slot of 1/n from the first price row, also before it
    is listed (that slot earns nothing). ``listed_only`` (review rule set 5, DX195):
    each rebalance splits 1/n_t over the columns with a price that day, so a fund joins
    at the first rebalance after its listing. The rule reads the price of the day and
    nothing else: a listed fund whose price is missing on a rebalance day sits out until
    the next one. ``start`` is the book's first day (the first weights the strategy's
    runner issues, zeros included: the first day of the strategy's own returns).
    """
    px = prices.sort_index()
    rebal_dates = rebalance_dates(px.index, rebalance)

    n = px.shape[1]
    w = pd.DataFrame(np.nan, index=px.index, columns=px.columns)
    if not listed_only:
        mask = px.index.isin(rebal_dates) | (px.index == px.index[0])
        w.loc[mask, :] = 1.0 / n
    else:
        first = px.index[0] if start is None else px.index[px.index >= start][0]
        mask = (px.index.isin(rebal_dates) & (px.index >= first)) | (px.index == first)
        priced = px.loc[mask].notna()
        count = priced.sum(axis=1)
        # a day with no price at all issues no target (the previous one is held)
        share = 1.0 / count.where(count > 0)
        w.loc[mask, :] = priced.astype(float).mul(share, axis=0)
    return run_weights_backtest(
        w,
        px,
        cost_bps=cost_bps,
        shift_bars=shift_bars,
        cash_rate=cash_rate,
        financing_spread=financing_spread,
        cost_fn=cost_fn,
        open_prices=open_prices,
        hold_days=hold_days,
        margined=margined,
    )


__all__ = [
    "BacktestResult",
    "equal_weight_baseline",
    "run_weights_backtest",
    "summary_metrics",
]
