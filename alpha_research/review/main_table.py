"""The paper-style main table of a review and the DX43 IS/OOS kill input (UP-22).

The first table of ``03_PROFESSIONAL_REPORT.md``. One table per segment of the fixed
split (:mod:`alpha_research.backtests.stats.paper_split`; daily realised returns have no
label overlap, so no purge). Rows:

* **strategy**: the integer-share replay (the promotion stream); ``Sharpe 0×`` is the
  vectorized engine with no cost;
* **equal-weight baseline** and the **manifest benchmark** (buy and hold), as gated today;
* four **display-only** baselines (owner, DX43 round 2), on the vectorized engine at the
  manifest's flat bps, shift 1, idle cash at the risk-free rate:
  SPY buy and hold; plain 60/40 SPY/IEF rebalanced monthly; risk parity (inverse 63-day
  vol on the strategy universe, monthly); simple trend (each universe name held at 1/N
  while its month-end close is above its 10-month average, that share in BIL otherwise).

A display baseline with a higher 1× Sharpe than the strategy in a segment is a red flag
in the table and the PM review. No gate reads it.

The kill input (``kill_input``) is validation Sharpe ÷ train Sharpe on the primary
excess returns; the threshold stays ``is_oos_sharpe_ratio_min`` in factory_config.
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd

from alpha_research.backtests.reporting.report import min_length_at
from alpha_research.backtests.stats.paper_split import describe, fixed_split
from alpha_research.review.engine import (
    BacktestResult,
    rebalance_dates,
    run_weights_backtest,
)

log = logging.getLogger(__name__)

TRADING_DAYS = 252
SEGMENTS = ("train", "validation")
DISPLAY_BASELINES = (
    "SPY buy & hold",
    "60/40 SPY/IEF monthly",
    "risk parity (inv 63d vol)",
    "simple trend (10m SMA, else BIL)",
)
TREND_MONTHS = 10
MAIN_TABLE_TICKERS = ("SPY", "IEF", "BIL")
RP_VOL_DAYS = 63


def _sharpe(ex: pd.Series) -> Optional[float]:
    ex = ex.dropna()
    sd = ex.std()
    return (
        float(ex.mean() / sd * np.sqrt(TRADING_DAYS))
        if len(ex) > 1 and sd > 0
        else None
    )


def review_raw_sharpe(
    primary: BacktestResult,
    rf_daily: Optional[pd.Series],
    spy_close: Optional[pd.Series],
) -> Dict[str, Any]:
    """DX93: the primary stream against cash, beside a same-beta SPY hold.

    Display only, saved as ``raw_sharpe.json`` and placed first in every review report.
    ``primary.daily_returns`` is the net total return with idle cash at ``rf_daily``.
    """
    from alpha_research.backtests.reporting import raw_sharpe as rs

    total = primary.daily_returns
    cash = (
        rf_daily.reindex(total.index).fillna(0.0)
        if rf_daily is not None
        else pd.Series(0.0, index=total.index)
    )
    spy = (
        spy_close.ffill().pct_change(fill_method=None)
        if spy_close is not None and spy_close.notna().any()
        else None
    )
    line = rs.raw_sharpe_line(total, cash, spy, book="the primary stream, net of costs")
    if rf_daily is None:
        line["cash"] = "0: this run had no DTB3"
    return line


def segment_split(index: pd.DatetimeIndex) -> Dict[str, Any]:
    return fixed_split(index, purge=0)


def kill_input(excess: pd.Series) -> Dict[str, Any]:
    """Train and validation Sharpe of the primary excess returns, and their ratio."""
    ex = excess.dropna()
    split = segment_split(ex.index)
    tr = _sharpe(ex[split["train"]])
    va = _sharpe(ex[split["validation"]])
    return {
        "input": "validation Sharpe / train Sharpe (DX43)",
        "split": describe(split),
        "train_sharpe": tr,
        "validation_sharpe": va,
        "ratio": (va / tr) if (tr is not None and va is not None and tr > 0) else None,
    }


def segment_metrics(
    net: BacktestResult, gross: Optional[BacktestResult], mask: pd.Series
) -> Dict[str, Any]:
    idx = mask[mask].index
    r = net.daily_returns.reindex(idx).dropna()
    if len(r) < 2:
        return {"n_days": int(len(r))}
    ex = (
        net.excess_returns if net.excess_returns is not None else net.daily_returns
    ).reindex(r.index)
    eq = (1.0 + r).cumprod()
    ann = float(eq.iloc[-1] ** (TRADING_DAYS / len(r)) - 1.0)
    mdd = float((eq / eq.cummax() - 1.0).min())
    turnover = None
    w = net.weights
    if w is not None and not w.empty:
        w = w.select_dtypes("number")
        dw = w.fillna(0.0).diff().abs().sum(axis=1)
        turnover = float(dw.reindex(r.index).mean() * TRADING_DAYS)
    g = None
    if gross is not None:
        gex = (
            gross.excess_returns
            if gross.excess_returns is not None
            else gross.daily_returns
        )
        g = _sharpe(gex.reindex(r.index))
    return {
        "n_days": int(len(r)),
        "ann_return": ann,
        "vol": float(r.std() * np.sqrt(TRADING_DAYS)),
        "sharpe_gross": g,
        "max_drawdown": mdd,
        "calmar": ann / abs(mdd) if mdd < 0 else None,
        "turnover": turnover,
        "sharpe_1x": _sharpe(ex),
    }


def _monthly_rows(index: pd.DatetimeIndex) -> pd.DatetimeIndex:
    return rebalance_dates(index, "monthly").union(index[:1])


def display_baseline_books(
    universe_prices: pd.DataFrame, extra: pd.DataFrame
) -> Dict[str, tuple]:
    """``{name: (weights, prices)}`` for the four display-only baselines (data ≤ t)."""
    books: Dict[str, tuple] = {}
    up = universe_prices.sort_index()
    idx = up.index
    ex = extra.reindex(idx).ffill() if not extra.empty else extra
    if "SPY" in ex.columns:
        px = ex[["SPY"]]
        w = pd.DataFrame(np.nan, index=idx, columns=px.columns)
        first = px["SPY"].first_valid_index()
        if first is not None:
            w.loc[first, "SPY"] = 1.0
            books[DISPLAY_BASELINES[0]] = (w, px)
        if "IEF" in ex.columns:
            px = ex[["SPY", "IEF"]]
            start = px.dropna().index.min()
            rows = _monthly_rows(idx[idx >= start]) if start is not None else idx[:0]
            w = pd.DataFrame(np.nan, index=idx, columns=px.columns)
            w.loc[rows, ["SPY", "IEF"]] = [0.6, 0.4]
            books[DISPLAY_BASELINES[1]] = (w, px)
    rows = _monthly_rows(idx)
    inv = 1.0 / up.pct_change(fill_method=None).rolling(RP_VOL_DAYS).std()
    inv = inv.replace([np.inf, -np.inf], np.nan)
    rp = inv.div(inv.sum(axis=1), axis=0).loc[rows].dropna(how="all")
    books[DISPLAY_BASELINES[2]] = (rp.reindex(idx), up)
    me = up.loc[rows]
    above = (me > me.rolling(TREND_MONTHS, min_periods=TREND_MONTHS).mean()).where(
        me.rolling(TREND_MONTHS, min_periods=TREND_MONTHS).mean().notna()
    )
    ready = above.notna().any(axis=1)
    n = up.shape[1]
    tw = above.astype(float).div(n).where(above.notna(), 0.0)[ready]
    px = up
    if "BIL" in ex.columns and "BIL" not in up.columns:
        tw["BIL"] = 1.0 - tw.sum(axis=1)
        px = up.join(ex[["BIL"]])
    books[DISPLAY_BASELINES[3]] = (tw.reindex(idx), px)
    return books


def _bh(prices: pd.Series, rf: Optional[pd.Series]) -> BacktestResult:
    r = prices.pct_change(fill_method=None).dropna()
    ex = r - (rf.reindex(r.index).fillna(0.0) if rf is not None else 0.0)
    return BacktestResult(
        daily_returns=r,
        equity_curve=pd.DataFrame(),
        weights=pd.DataFrame(),
        excess_returns=ex,
    )


def review_main_table(
    *,
    primary: BacktestResult,
    gross: Optional[BacktestResult],
    baseline: BacktestResult,
    universe_prices: pd.DataFrame,
    prices: pd.DataFrame,
    benchmark: Optional[str],
    extra: pd.DataFrame,
    bps: float,
    rf_daily: Optional[pd.Series],
    financing_spread: float = 0.0,
) -> Dict[str, Any]:
    """Per-segment rows for the strategy and its baselines + the kill input. Never raises."""
    excess = (
        primary.excess_returns
        if primary.excess_returns is not None
        else primary.daily_returns
    )
    split = segment_split(primary.daily_returns.dropna().index)
    out: Dict[str, Any] = {
        "split": describe(split),
        "kill_input": kill_input(excess),
        "engine": {
            "strategy": "integer-share replay (Sharpe 0×: vectorized, no cost)",
            "display_baselines": f"vectorized, flat {bps:g} bps one-way, shift 1, cash at rf",
        },
        "rows": {},
        "red_flags": [],
    }
    streams: Dict[str, tuple] = {
        "strategy": ("strategy", primary, gross),
        "equal-weight baseline": ("gate baseline", baseline, None),
    }
    if benchmark and benchmark in prices.columns:
        streams[f"benchmark {benchmark} (buy & hold)"] = (
            "benchmark",
            _bh(prices[benchmark], rf_daily),
            None,
        )
    try:
        for name, (w, px) in display_baseline_books(universe_prices, extra).items():
            kw = dict(
                shift_bars=1, cash_rate=rf_daily, financing_spread=financing_spread
            )
            net = run_weights_backtest(w, px, cost_bps=bps, **kw)
            g = run_weights_backtest(w, px, cost_bps=0.0, **kw)
            streams[name] = ("display baseline", net, g)
    except Exception as exc:  # noqa: BLE001 — a display row never fails a review
        log.error("display baselines failed: %s", exc)
        out["display_error"] = f"{type(exc).__name__}: {exc}"
    for name, (kind, net, g) in streams.items():
        try:
            out["rows"][name] = {
                "kind": kind,
                **{seg: segment_metrics(net, g, split[seg]) for seg in SEGMENTS},
            }
        except Exception as exc:  # noqa: BLE001
            log.error("main-table row %s failed: %s", name, exc)
    strat = out["rows"].get("strategy", {})
    for name, row in out["rows"].items():
        if row.get("kind") != "display baseline":
            continue
        for seg in SEGMENTS:
            s, b = strat.get(seg, {}).get("sharpe_1x"), row[seg].get("sharpe_1x")
            if s is not None and b is not None and b > s:
                out["red_flags"].append(
                    f"loses to {name} on {seg}: Sharpe {s:.2f} vs {b:.2f}"
                )
    return out


def _f(x: Optional[float], fmt: str) -> str:
    return "—" if x is None else format(x, fmt)


def render_main_table(t: Dict[str, Any]) -> List[str]:
    sp = t["split"]
    lines = [
        "## Main Table (DX43)",
        "",
        f"Fixed split `{sp['method']}`: train {sp['train']['start']} → {sp['train']['end']} "
        f"({sp['train']['n_days']} days), validation {sp['validation']['start']} → "
        f"{sp['validation']['end']} ({sp['validation']['n_days']} days, report only); test = "
        f"the final run only. Strategy: {t['engine']['strategy']}. Display baselines: "
        f"{t['engine']['display_baselines']}; no gate reads them.",
        "",
    ]
    for seg in SEGMENTS:
        lines += [
            f"**{seg.capitalize()}**",
            "",
            "| | ann. return | vol | Sharpe 0× | MDD | Calmar | target turnover /yr | **Sharpe 1×** |",
            "|---|---|---|---|---|---|---|---|",
        ]
        for name, row in t["rows"].items():
            m = row.get(seg, {})
            label = f"**{name}**" if name == "strategy" else f"{name} ({row['kind']})"
            lines.append(
                f"| {label} | {_f(m.get('ann_return'), '.1%')} | {_f(m.get('vol'), '.1%')} | "
                f"{_f(m.get('sharpe_gross'), '.2f')} | {_f(m.get('max_drawdown'), '.1%')} | "
                f"{_f(m.get('calmar'), '.2f')} | {_f(m.get('turnover'), '.2f')} | "
                f"**{_f(m.get('sharpe_1x'), '.2f')}** |"
            )
        lines.append("")
    k = t["kill_input"]
    lines.append(
        f"IS/OOS kill input: validation Sharpe {_f(k['validation_sharpe'], '.2f')} ÷ train Sharpe "
        f"{_f(k['train_sharpe'], '.2f')} = **{_f(k['ratio'], '.2f')}**."
    )
    lines.append("")
    if t["red_flags"]:
        lines += [f'- <span style="color:red">**{f}**</span>' for f in t["red_flags"]]
    elif "strategy" not in t["rows"]:
        lines.append("Red flags: n/a (strategy row unavailable).")
    else:
        lines.append("Red flags: none (beats every display baseline in both segments).")
    lines.append("")
    return lines


def multiple_testing_line(
    battery: Dict[str, Any], dsr_threshold: Optional[float] = None
) -> str:
    """DX43 §2.3: the review's multiple-testing facts in one line (gate values unchanged)."""
    thr = f" (gate ≥ {dsr_threshold:.2f})" if dsr_threshold is not None else ""
    return (
        f"**Multiple testing**: n_trials = {battery.get('n_trials_effective')} effective "
        f"({battery.get('n_trials_declared')} declared); DSR = {_f(battery.get('dsr'), '.3f')}{thr}; "
        f"PSR = {_f(battery.get('psr'), '.3f')}; MinBTL {battery.get('min_backtest_length_days')} days{min_length_at(battery)} "
        f"vs {battery.get('n_days')} ({'met' if battery.get('minbtl_satisfied') else 'not met'}). "
        "n_eff, BH p and RAS are screen-family statistics (see the screen report)."
    )


__all__ = [
    "review_raw_sharpe",
    "DISPLAY_BASELINES",
    "MAIN_TABLE_TICKERS",
    "display_baseline_books",
    "kill_input",
    "multiple_testing_line",
    "render_main_table",
    "review_main_table",
    "segment_metrics",
]
