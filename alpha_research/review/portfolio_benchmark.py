"""Vol-matched benchmark-portfolio replay + correlation matrix (WP-5.1, 2026-11-04).

When a manifest declares ``benchmark_portfolio`` (e.g. ``{SPY: 0.6, IEF: 0.4}``), the
review compares the book with that mix **at equal risk**, the way both pre-registered
trend tests did (``cond_trend_gate_equity_rp``, the Track A overlay study):

* **ex-post match** (the comparator): the mix, rebalanced on the manifest's cadence, is
  de-levered into cash by ``k = σ(book) / σ(mix)`` over the book's live window;
* **ex-ante match** (tradable): on each rebalance date ``k_t = min(1, σ(book) / σ_252(mix))``
  with the mix's trailing 252-day vol — the target level is still the book's realised vol.

Both run through the same native integer-share replay as the book, at design and
first-live capital. Crisis months are the worst ``CRISIS_QUANTILE`` of the mix's own
monthly returns (price-based, daily-rebalanced, as pre-registered). Portfolio criteria
P1–P3 are **reported, never gating** (gates are owner-only, factory_config).

``correlation_payload`` writes the sleeve × sleeve (+ book, + mix) correlation matrix —
daily, monthly and in the crisis months — from the allocator's sleeve returns.
"""

from __future__ import annotations

from typing import Any, Dict, Optional, Sequence

import numpy as np
import pandas as pd
from scipy import stats as sps

from alpha_research.portfolio.construct import add_cash
from alpha_research.review.engine import (
    BacktestResult,
    rebalance_dates,
    run_weights_backtest,
)
from alpha_research.review.replay import replay_at, to_review_result

TRADING_DAYS = 252
CRISIS_QUANTILE = 0.10
# Pre-registered for rp_trend_book_v1 (strategies/rp_trend_book_2026-11-04/preregistration.md)
SHARPE_TOLERANCE = 0.10


def _monthly(r: pd.Series) -> pd.Series:
    return (1.0 + r).resample(pd.offsets.MonthEnd()).prod() - 1.0


def stream_stats(r: pd.Series, rf: Optional[pd.Series], crisis: pd.Index) -> Dict:
    r = r.dropna()
    ex = r - (rf.reindex(r.index).fillna(0.0) if rf is not None else 0.0)
    eq = (1.0 + r).cumprod()
    years = len(r) / TRADING_DAYS
    m = _monthly(r)
    return {
        "sharpe": float(ex.mean() / ex.std() * np.sqrt(TRADING_DAYS))
        if ex.std() > 0
        else 0.0,
        "cagr": float(eq.iloc[-1] ** (1 / years) - 1) if years > 0 else 0.0,
        "vol": float(r.std() * np.sqrt(TRADING_DAYS)),
        "max_drawdown": float((eq / eq.cummax() - 1.0).min()),
        "crisis_month_mean": float(m.reindex(crisis).mean()),
        "n_days": int(len(r)),
    }


def _mix_targets(
    prices: pd.DataFrame, mix: Dict[str, float], rebalance: str, start: pd.Timestamp
) -> pd.DataFrame:
    rebal = rebalance_dates(prices.index, rebalance)
    rebal = rebal[
        (rebal >= start) & prices.loc[rebal, list(mix)].notna().all(axis=1).values
    ]
    t = pd.DataFrame(0.0, index=rebal, columns=list(mix))
    for k, v in mix.items():
        t[k] = float(v)
    return t


def benchmark_portfolio_payload(
    book: BacktestResult,
    mix: Dict[str, float],
    prices: pd.DataFrame,
    *,
    config: Any,
    cost_id: str,
    bps: float,
    shift_bars: int,
    band: float,
    rebalance: str,
    engine_kw: Dict[str, Any],
    open_prices: Optional[pd.DataFrame] = None,
    rf_daily: Optional[pd.Series] = None,
    cash_instruments: Sequence[str] = (),
    book_first_live: Optional[Dict[str, Any]] = None,
    start: Optional[pd.Timestamp] = None,
) -> Dict[str, Any]:
    """The ``benchmark_portfolio.json`` payload (see the module docstring)."""
    cash = [c for c in cash_instruments if c in prices.columns]
    cols = list(mix) + [c for c in cash if c not in mix]
    px = prices[cols]
    opx = open_prices.reindex(columns=cols) if open_prices is not None else None
    r_book = book.daily_returns.dropna()
    if start is not None:
        r_book = r_book.loc[start:]
    start = r_book.index[0]

    # crisis months: the mix's own monthly returns (price-based, as pre-registered)
    daily_mix = sum(
        w * prices[t].ffill().pct_change(fill_method=None) for t, w in mix.items()
    ).loc[start:]
    m_mix = _monthly(daily_mix.loc[: r_book.index[-1]])
    crisis = m_mix[m_mix <= m_mix.quantile(CRISIS_QUANTILE)].index

    raw_t = _mix_targets(px, mix, rebalance, start)
    kw = dict(engine_kw)
    kw.pop("hold_days", None)  # a pre-registered comparator, not a book we trade
    if kw.get("open_prices") is not None:
        kw["open_prices"] = kw["open_prices"].reindex(columns=list(mix))
    raw = run_weights_backtest(raw_t.reindex(px.index), px[list(mix)], **kw)
    r_raw = raw.daily_returns.loc[start : r_book.index[-1]]
    book_vol = float(r_book.std() * np.sqrt(TRADING_DAYS))
    raw_vol = float(r_raw.std() * np.sqrt(TRADING_DAYS))
    k = book_vol / raw_vol if raw_vol > 0 else 0.0

    trailing = r_raw.rolling(TRADING_DAYS, min_periods=63).std() * np.sqrt(TRADING_DAYS)
    k_t = (book_vol / trailing.reindex(raw_t.index)).clip(upper=1.0).fillna(k)
    books = {
        "ex_post": raw_t * k,
        "ex_ante": raw_t.mul(k_t, axis=0),
    }
    capitals = list(
        dict.fromkeys([config.design_capital(), config.first_live_capital()])
    )
    out: Dict[str, Any] = {
        "mix": dict(mix),
        "window": [str(start.date()), str(r_book.index[-1].date())],
        "match": {
            "book_vol": book_vol,
            "mix_vol_raw": raw_vol,
            "k_ex_post": k,
            "k_ex_ante_mean": float(k_t.mean()),
            "ex_ante_target_vol": book_vol,
            "note": "ex-post k = σ(book)/σ(mix) over the window (comparator, not "
            "tradable); ex-ante k_t uses the mix's trailing 252d vol, capped at 1",
        },
        "crisis_definition": f"worst {CRISIS_QUANTILE:.0%} of the mix's monthly returns",
        "n_crisis_months": int(len(crisis)),
        "streams": {},
        "first_live": {},
    }
    rf = rf_daily
    out["streams"]["book"] = stream_stats(r_book, rf, crisis)
    out["streams"]["mix_raw"] = stream_stats(r_raw, rf, crisis)
    replays: Dict[str, pd.Series] = {}
    for name, targets in books.items():
        tgt = add_cash(targets, px, cash) if cash else targets
        tgt = tgt.reindex(px.index)
        for cap in capitals:
            native = replay_at(
                tgt,
                px,
                cap,
                cost_id=cost_id,
                bps=bps,
                band=band,
                shift_bars=shift_bars,
                exec_prices=opx,
                cash_rate=rf,
                financing_spread=config.financing_spread(),
            )
            res = to_review_result(native, cap, bps, tgt, rf)
            r = res.daily_returns.loc[start : r_book.index[-1]]
            if cap == config.design_capital():
                replays[name] = r
                out["streams"][f"mix_vol_matched_{name}"] = stream_stats(r, rf, crisis)
            else:
                out["first_live"][f"mix_vol_matched_{name}"] = stream_stats(
                    r, rf, crisis
                )
    if book_first_live:
        out["first_live"]["book"] = {
            "sharpe": book_first_live.get("sharpe_ratio"),
            "cagr": book_first_live.get("annualized_return"),
            "vol": book_first_live.get("volatility"),
            "max_drawdown": book_first_live.get("max_drawdown"),
        }

    # paired test in the crisis months: book − ex-post vol-matched mix
    mb, mv = _monthly(r_book), _monthly(replays["ex_post"])
    diff = (mb - mv).reindex(crisis).dropna()
    t_stat = (
        float(diff.mean() / (diff.std(ddof=1) / np.sqrt(len(diff))))
        if len(diff) > 1
        else float("nan")
    )
    out["crisis_paired_test"] = {
        "mean_diff": float(diff.mean()),
        "t": t_stat,
        "p_one_sided": float(sps.t.sf(t_stat, len(diff) - 1))
        if len(diff) > 1
        else None,
        "n_months": int(len(diff)),
    }
    worst = m_mix.reindex(crisis).sort_values().head(8).index
    out["worst_months"] = {
        str(d.date())[:7]: {
            "mix": float(m_mix[d]),
            "mix_vol_matched": float(mv.get(d, np.nan)),
            "book": float(mb.get(d, np.nan)),
        }
        for d in worst
    }
    s = out["streams"]
    crit = {}
    for ref in ("ex_post", "ex_ante"):
        v = s[f"mix_vol_matched_{ref}"]
        crit[ref] = {
            "P1_crisis_months": bool(
                s["book"]["crisis_month_mean"] > v["crisis_month_mean"]
            ),
            "P2_sharpe": bool(s["book"]["sharpe"] >= v["sharpe"] - SHARPE_TOLERANCE),
            "P3_max_drawdown": bool(
                abs(s["book"]["max_drawdown"]) <= abs(v["max_drawdown"])
            ),
        }
    out["portfolio_criteria"] = {
        "gating": False,
        "reference": "ex_post",
        "sharpe_tolerance": SHARPE_TOLERANCE,
        "results": crit,
        "all_pass_ex_post": all(crit["ex_post"].values()),
    }
    return out


def correlation_payload(
    sleeve_returns: pd.DataFrame,
    book: pd.Series,
    mix_daily: pd.Series,
    crisis_quantile: float = CRISIS_QUANTILE,
) -> Dict[str, Any]:
    """Sleeve × sleeve (+ book, + mix) correlations: daily, monthly, crisis months."""
    frame = sleeve_returns.copy()
    frame["book"] = book
    frame["benchmark_mix"] = mix_daily
    frame = frame.loc[book.dropna().index[0] :].dropna()
    monthly = frame.apply(_monthly)
    crisis = monthly["benchmark_mix"] <= monthly["benchmark_mix"].quantile(
        crisis_quantile
    )

    def tbl(df: pd.DataFrame) -> Dict[str, Dict[str, float]]:
        c = df.corr()
        return {i: {j: float(c.at[i, j]) for j in c.columns} for i in c.index}

    return {
        "window": [str(frame.index[0].date()), str(frame.index[-1].date())],
        "daily": tbl(frame),
        "monthly": tbl(monthly),
        "crisis_months": tbl(monthly[crisis]),
        "n_crisis_months": int(crisis.sum()),
        "note": "sleeves are unit (gross 1) inverse-vol books, ungated; book is the "
        "design-capital replay",
    }


__all__ = [
    "CRISIS_QUANTILE",
    "benchmark_portfolio_payload",
    "correlation_payload",
    "stream_stats",
]
