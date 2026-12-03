"""Target weights -> integer share orders (EXECUTION_PLAN v2, WP-3.1, 2026-10-28).

The weights contract says *what fraction of NAV* to hold; a broker needs *how many
shares*. At USD 25k–100k that step is not free: lots round, small targets round to
zero shares, and every order pays at least the IBKR minimum commission. This module
does the conversion once, for both the daily ops (WP-5.3) and the native replay
(WP-3.2), and measures what it costs.

Sizing rule for one rebalance at decision prices ``p`` and equity ``nav``:

1. target shares = ``w x nav / (p x multiplier)``, rounded to whole lots
   (``rounding="down"``, the default, rounds toward zero so a long-only book never
   spends more than its NAV on rounding; ``"nearest"`` tracks the target closer).
   An open position that is already one of the two whole-lot neighbours of the raw
   target is kept (one-lot hysteresis): otherwise a fee or a cent of drift would
   sell one share one day and buy it back the next;
2. **no-trade band**: a held or targeted name whose current weight is within ``band``
   of its target keeps its shares (no order). A target of exactly zero always
   closes the position, so no dust is left behind;
3. orders = new shares - current shares; fees come from the IBKR schedule
   (``costs.ibkr.IBKRFixedCost.order_fees``), and the **minimum-commission drag** is
   what the per-order minimum adds over the per-share rate.

``granularity_report`` walks a weights history day by day at fixed starting capital
levels (default ``factory_config.capital.report_levels``: 25k / 50k / 100k) and reports
tracking error to target, names lost to rounding, idle cash, order counts, commissions
and the minimum-commission drag. It sizes at the decision-bar close; it is a sizing
study, not a backtest (the replay is ``native.api.backtest_weights``).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, Iterable, List, Optional, Sequence

import numpy as np
import pandas as pd

from alpha_research.backtests.costs.ibkr import IBKRFixedCost, ibkr_cost
from core.instruments import InstrumentMaster, load_instrument_master

TRADING_DAYS = 252
ROUNDING = ("down", "nearest")


def _lot_terms(symbols: Sequence[str], master: Optional[InstrumentMaster]):
    """(lot_size, money per 1.0 price per share) arrays for ``symbols``."""
    master = master if master is not None else load_instrument_master()
    specs = [master.get(s) for s in symbols]
    lots = np.array([s.lot_size for s in specs], dtype=float)
    mult = np.array([s.multiplier for s in specs], dtype=float)
    return lots, mult


def _round_lots(raw: np.ndarray, lots: np.ndarray, rounding: str) -> np.ndarray:
    if rounding not in ROUNDING:
        raise ValueError(f"rounding must be one of {ROUNDING}")
    n = raw / lots
    n = np.trunc(n) if rounding == "down" else np.round(n)
    return n * lots


def size_book(
    target_w: np.ndarray,
    px: np.ndarray,
    mult: np.ndarray,
    lots: np.ndarray,
    current: np.ndarray,
    nav: float,
    *,
    band: float = 0.0,
    rounding: str = "down",
) -> np.ndarray:
    """New integer holdings for one rebalance (array kernel; see the module rule).

    ``target_w`` NaN = no target for that name (weight 0); ``px`` NaN or <= 0 = no
    price, so the name is left untouched. Returns the post-trade share array.
    """
    tw = np.nan_to_num(np.asarray(target_w, dtype=float), nan=0.0)
    priced = np.isfinite(px) & (px > 0)
    safe_px = np.where(priced, px, 1.0)
    unit = safe_px * mult
    raw = np.where(priced, tw * nav / unit, 0.0) if nav > 0 else np.zeros_like(tw)
    new = _round_lots(raw, lots, rounding)
    # one-lot hysteresis: keep an open position within one lot of the raw target
    near = (
        (current != 0)
        & (np.abs(raw - current) < lots)
        & (np.sign(raw) == np.sign(current))
    )
    new = np.where(near, current, new)
    if band > 0 and nav > 0:
        cur_w = current * unit / nav
        keep = (np.abs(tw - cur_w) < band) & (tw != 0)
        new = np.where(keep, current, new)
    return np.where(priced, new, current)


class ShareSizer:
    """Per-bar integer sizing for the native replay (``WeightsStrategy(sizer=...)``).

    Holds the instrument terms for a fixed symbol list so each bar costs one
    ``size_book`` call. ``__call__`` maps a target-weight dict, decision prices,
    current (in-flight-inclusive) positions and equity to whole-lot holdings.
    """

    def __init__(
        self,
        symbols: Sequence[str],
        *,
        band: float = 0.0,
        rounding: str = "down",
        master: Optional[InstrumentMaster] = None,
    ) -> None:
        if rounding not in ROUNDING:
            raise ValueError(f"rounding must be one of {ROUNDING}")
        self.symbols = list(symbols)
        self.band = float(band)
        self.rounding = rounding
        master = master if master is not None else load_instrument_master()
        self.lots, self.mult = _lot_terms(self.symbols, master)
        self.unknown_instruments = master.unknown(self.symbols)

    def __call__(
        self,
        target: Dict[str, float],
        prices: Dict[str, float],
        positions: Dict[str, float],
        equity: float,
    ) -> Dict[str, float]:
        tw = np.array([target.get(s, 0.0) for s in self.symbols], dtype=float)
        px = np.array([prices.get(s, np.nan) for s in self.symbols], dtype=float)
        cur = np.array([positions.get(s, 0.0) for s in self.symbols], dtype=float)
        new = size_book(
            tw,
            px,
            self.mult,
            self.lots,
            cur,
            equity,
            band=self.band,
            rounding=self.rounding,
        )
        return dict(zip(self.symbols, new))


@dataclass
class RebalanceResult:
    """One rebalance: holdings, orders and their cost (USD unless noted)."""

    shares: pd.Series  # post-trade holdings (whole lots)
    orders: pd.Series  # signed share orders, non-zero only
    commission: pd.Series  # per order
    min_drag: pd.Series  # per order: what the minimum adds over the per-share rate
    target: pd.Series  # target weights
    weights: pd.Series  # post-trade weights at the decision prices
    cash: float  # post-trade cash
    nav: float  # equity before trading
    zero_share: List[str] = field(default_factory=list)  # target != 0, 0 shares
    unknown_instruments: List[str] = field(default_factory=list)

    @property
    def tracking_error(self) -> float:
        """Σ |post-trade weight - target| (one-way, fraction of NAV)."""
        tw = self.target.reindex(self.weights.index).fillna(0.0)
        return float((self.weights - tw).abs().sum())


def rebalance(
    target: pd.Series,
    prices: pd.Series,
    nav: float,
    current: Optional[pd.Series] = None,
    *,
    band: float = 0.0,
    fee: Optional[IBKRFixedCost] = None,
    master: Optional[InstrumentMaster] = None,
    rounding: str = "down",
    cash: Optional[float] = None,
) -> RebalanceResult:
    """Integer-share rebalance of ``current`` holdings to ``target`` weights.

    Args:
        target: symbol -> target weight (fraction of ``nav``).
        prices: symbol -> decision price.
        nav: equity to size against (cash + holdings).
        current: symbol -> shares held now (default: flat).
        band: no-trade band in weight units (0 = always trade to target).
        fee: IBKR fee schedule (``costs.ibkr.ibkr_cost``); None = no fees.
        master: instrument master (default ``config/instruments.yaml``).
        rounding: ``"down"`` (toward zero) or ``"nearest"``.
        cash: cash before trading; default ``nav`` minus the held value.
    """
    current = current if current is not None else pd.Series(dtype=float)
    symbols = sorted(
        set(target.dropna().index) | set(current[current != 0].index), key=str
    )
    master = master if master is not None else load_instrument_master()
    lots, mult = _lot_terms(symbols, master)
    px = prices.reindex(symbols).to_numpy(dtype=float)
    cur = current.reindex(symbols).fillna(0.0).to_numpy(dtype=float)
    tw = target.reindex(symbols).to_numpy(dtype=float)
    new = size_book(tw, px, mult, lots, cur, nav, band=band, rounding=rounding)
    orders = new - cur
    fees = drag = np.zeros(len(symbols))
    if fee is not None:
        fees, drag = fee.order_fees(orders, px)
    held_before = np.nansum(cur * np.nan_to_num(px) * mult)
    cash0 = float(nav - held_before) if cash is None else float(cash)
    traded = np.nansum(orders * np.nan_to_num(px) * mult)
    cash1 = cash0 - traded - float(fees.sum())
    value = new * np.nan_to_num(px) * mult
    idx = pd.Index(symbols)
    live = orders != 0
    tw0 = np.nan_to_num(tw, nan=0.0)
    return RebalanceResult(
        shares=pd.Series(new, index=idx).astype("int64"),
        orders=pd.Series(orders[live], index=idx[live]).astype("int64"),
        commission=pd.Series(fees[live], index=idx[live]),
        min_drag=pd.Series(drag[live], index=idx[live]),
        target=pd.Series(tw0, index=idx),
        weights=pd.Series(value / nav if nav > 0 else 0.0 * value, index=idx),
        cash=cash1,
        nav=float(nav),
        zero_share=[s for s, t, n in zip(symbols, tw0, new) if t != 0 and n == 0],
        unknown_instruments=master.unknown(symbols),
    )


def _issued_targets(weights: pd.DataFrame, index: pd.DatetimeIndex) -> pd.DataFrame:
    """Weights-contract semantics on ``index``: all-NaN rows hold, NaN cells = 0."""
    w = weights.sort_index()
    issued = w.notna().any(axis=1)
    return w[issued].fillna(0.0).reindex(index, method="ffill")


def granularity_report(
    weights: pd.DataFrame,
    prices: pd.DataFrame,
    levels: Optional[Iterable[float]] = None,
    *,
    band: float = 0.0,
    cost_model: str = "ibkr_tiered",
    master: Optional[InstrumentMaster] = None,
    rounding: str = "down",
) -> Dict[str, object]:
    """What integer shares and the IBKR minimum cost at each capital level.

    Walks every bar from the first issued target, re-sizing the book at that bar's
    close (daily check + band, D11) and marking it to market in between.

    Returns ``{"levels": {"25000": {...}, ...}, "band", "cost_model", "rounding",
    "n_days", "unknown_instruments"}``; each level holds tracking error to target
    (mean / p95 / max of Σ|w - target| after trading), names lost to rounding,
    idle cash, orders, commissions and the minimum-commission drag, the last two
    also annualised in bps of average NAV.
    """
    if levels is None:
        from alpha_research.factory.config import load_factory_config

        levels = load_factory_config().report_levels()
    cols = [c for c in weights.columns if c in prices.columns]
    if not cols:
        raise ValueError("no overlap between weight and price columns")
    px_frame = prices[cols].sort_index().ffill()
    targets = _issued_targets(weights[cols], px_frame.index)
    active = targets.notna().any(axis=1)
    if not active.any():
        raise ValueError("weights never issue a target on the price calendar")
    targets = targets[active].fillna(0.0)
    px_frame = px_frame.loc[targets.index]
    master = master if master is not None else load_instrument_master()
    lots, mult = _lot_terms(cols, master)
    tw_all = targets.to_numpy(dtype=float)
    px_all = px_frame.to_numpy(dtype=float)
    n_days = len(targets)
    years = n_days / TRADING_DAYS

    out: Dict[str, object] = {}
    for level in levels:
        level = float(level)
        fee = ibkr_cost(cost_model, level)
        shares = np.zeros(len(cols))
        cash = level
        te, cash_w, navs = np.empty(n_days), np.empty(n_days), np.empty(n_days)
        n_orders = n_min = 0
        fees_total = drag_total = 0.0
        zero_days = zero_names = 0
        target_names = 0
        for i in range(n_days):
            px = px_all[i]
            tw = tw_all[i]
            priced = np.isfinite(px) & (px > 0)
            val_px = np.where(priced, px, 0.0)
            nav = cash + float(np.sum(shares * val_px * mult))
            new = size_book(
                tw, px, mult, lots, shares, nav, band=band, rounding=rounding
            )
            orders = new - shares
            if fee is not None:
                f, d = fee.order_fees(orders, px)
                fees_total += float(f.sum())
                drag_total += float(d.sum())
                n_min += int(np.count_nonzero(d > 0))
                cash -= float(f.sum())
            n_orders += int(np.count_nonzero(orders))
            cash -= float(np.sum(orders * val_px * mult))
            shares = new
            nav_post = cash + float(np.sum(shares * val_px * mult))
            w_real = shares * val_px * mult / nav_post if nav_post > 0 else 0.0 * shares
            te[i] = float(np.abs(w_real - tw).sum())
            cash_w[i] = cash / nav_post if nav_post > 0 else 0.0
            navs[i] = nav_post
            lost = (tw > 0) & (shares == 0) & priced
            target_names += int(np.count_nonzero((tw > 0) & priced))
            zero_names += int(np.count_nonzero(lost))
            zero_days += int(lost.any())
        avg_nav = float(navs.mean())
        out[f"{level:.0f}"] = {
            "capital": level,
            "tracking_error_mean": float(te.mean()),
            "tracking_error_p95": float(np.percentile(te, 95)),
            "tracking_error_max": float(te.max()),
            "idle_cash_mean": float(cash_w.mean()),
            "zero_share_name_days": zero_names,
            "zero_share_share": zero_names / target_names if target_names else 0.0,
            "days_with_zero_share_names": zero_days,
            "n_orders": n_orders,
            "orders_per_year": n_orders / years if years > 0 else 0.0,
            "commission_usd": fees_total,
            "commission_bps_per_year": (
                fees_total / avg_nav / years * 1e4 if years > 0 and avg_nav > 0 else 0.0
            ),
            "min_binding_share": n_min / n_orders if n_orders else 0.0,
            "min_commission_drag_usd": drag_total,
            "min_commission_drag_bps_per_year": (
                drag_total / avg_nav / years * 1e4 if years > 0 and avg_nav > 0 else 0.0
            ),
        }
    return {
        "levels": out,
        "band": float(band),
        "cost_model": cost_model,
        "rounding": rounding,
        "n_days": n_days,
        "start": str(targets.index[0].date()),
        "end": str(targets.index[-1].date()),
        "unknown_instruments": master.unknown(cols),
    }


def granularity_markdown(report: Dict[str, object]) -> str:
    """One markdown table for a ``granularity_report``."""
    rows = [
        ("Tracking error, mean (Σ|w−target|)", "tracking_error_mean", "{:.2%}"),
        ("Tracking error, p95", "tracking_error_p95", "{:.2%}"),
        ("Idle cash, mean", "idle_cash_mean", "{:.2%}"),
        ("Target names at 0 shares", "zero_share_share", "{:.1%}"),
        ("Orders per year", "orders_per_year", "{:.0f}"),
        ("Commission (bps/yr of NAV)", "commission_bps_per_year", "{:.1f}"),
        ("Orders where the minimum binds", "min_binding_share", "{:.0%}"),
        (
            "Minimum-commission drag (bps/yr)",
            "min_commission_drag_bps_per_year",
            "{:.1f}",
        ),
    ]
    levels = report["levels"]
    head = "| Metric | " + " | ".join(f"${float(k) / 1000:.0f}k" for k in levels) + " |"
    sep = "|---|" + "---:|" * len(levels)
    lines = [head, sep]
    for label, key, fmt in rows:
        cells = " | ".join(fmt.format(v[key]) for v in levels.values())
        lines.append(f"| {label} | {cells} |")
    lines.append("")
    lines.append(
        f"{report['start']} → {report['end']}, {report['n_days']} days; "
        f"cost model {report['cost_model']}, band {report['band']:.2%}, "
        f"rounding {report['rounding']}."
    )
    if report.get("unknown_instruments"):
        lines.append(
            "Not in the instrument master (sized with the defaults): "
            + ", ".join(report["unknown_instruments"])
        )
    return "\n".join(lines)


__all__ = [
    "RebalanceResult",
    "ShareSizer",
    "granularity_markdown",
    "granularity_report",
    "rebalance",
    "size_book",
]
