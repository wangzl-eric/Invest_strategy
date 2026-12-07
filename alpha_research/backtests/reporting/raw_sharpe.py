"""Raw Sharpe against cash: the first lines of every strategy report (owner decision DX93).

On 2026-12-07 the owner asked whether the research line is set too high and asked for the
raw Sharpe ratio, with cash as the benchmark. Every strategy report now opens with three
numbers for the strategy:

* **Sharpe against cash**: mean ÷ standard deviation of the daily return in excess of
  cash, times √252;
* **return per year**: the compounded total return, annualised over the sessions;
* **max drawdown**: the deepest fall of the equity curve from its running peak;

beside the same three numbers for a **simple hold with the same beta**:
``cash + β × (SPY − cash)``, i.e. β in SPY and the rest in cash, with β the slope of the
strategy's daily excess return on SPY's over the same sessions. The pair separates what a
strategy earns from what plain market exposure of the same size earns. Display only: no
gate, kill threshold or rule set reads these numbers; the gates are unchanged.

Cash is FRED DTB3 (annual %, point in time by availability date), taken as a simple rate
per trading session, ``DTB3 / 100 / 252``: the review engine's convention. (The quick
screen's own labels and books still use ``/ 360`` per session, which deducts about 70% of
the bill rate; that is G6, PR #199. This module never inherits it.)

Example: a book with an excess-return mean of 0.03% a day and a standard deviation of
1% a day has a Sharpe of 0.0003 ÷ 0.01 × √252 ≈ 0.48.
"""

from __future__ import annotations

import math
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

TRADING_DAYS = 252
MIN_SESSIONS = 63  # about a quarter: shorter samples get no numbers
DECISION = "DX93"
CASH_NOTE = "DTB3 as a simple rate per trading session (/252)"
RUN_FILE = "raw_sharpe.json"  # a formal review's saved line, beside main_table.json


def cash_per_session(dtb3_pct: pd.Series, index: pd.DatetimeIndex) -> pd.Series:
    """DTB3 (annual %, keyed by availability date) as a simple rate per session on
    ``index``: the last published value carried forward, 0 before the first."""
    s = pd.Series(dtb3_pct, dtype=float).dropna().sort_index()
    idx = pd.DatetimeIndex(index)
    if s.empty:
        return pd.Series(0.0, index=idx, name="cash")
    out = s.reindex(idx.union(s.index)).ffill().reindex(idx)
    return (out / 100.0 / TRADING_DAYS).fillna(0.0).rename("cash")


def raw_stats(total: pd.Series, cash: pd.Series) -> Dict[str, Any]:
    """Sharpe against cash, compounded return per year and max drawdown of daily
    total returns (decimal). None for every number when fewer than 63 sessions."""
    r = pd.Series(total, dtype=float).dropna()
    out: Dict[str, Any] = {
        "n_sessions": int(len(r)),
        "start": pd.Timestamp(r.index[0]).date().isoformat() if len(r) else None,
        "end": pd.Timestamp(r.index[-1]).date().isoformat() if len(r) else None,
        "sharpe": None,
        "ann_return": None,
        "max_drawdown": None,
    }
    if len(r) < MIN_SESSIONS:
        return out
    c = pd.Series(cash, dtype=float).reindex(r.index).fillna(0.0)
    ex = r - c
    sd = float(ex.std())
    out["sharpe"] = (
        float(ex.mean() / sd * math.sqrt(TRADING_DAYS))
        if sd > 0 and math.isfinite(sd)
        else None
    )
    if (r <= -1.0).any():  # a total loss: nothing compounds past it
        out["ann_return"], out["max_drawdown"] = -1.0, -1.0
        return out
    log_growth = float(np.log1p(r).sum())
    out["ann_return"] = float(math.expm1(log_growth * TRADING_DAYS / len(r)))
    equity = np.exp(np.log1p(r).cumsum())  # growth of 1; the start counts as a peak
    out["max_drawdown"] = float((equity / equity.cummax().clip(lower=1.0) - 1.0).min())
    return out


def same_beta_hold(
    total: pd.Series, bench: pd.Series, cash: pd.Series
) -> Tuple[Optional[float], Optional[pd.Series]]:
    """``(β, cash + β × (bench − cash))`` over the sessions both series have; β is the
    OLS slope of the strategy's daily excess return on the benchmark's."""
    t = pd.Series(total, dtype=float).dropna()
    b = pd.Series(bench, dtype=float).dropna()
    idx = t.index.intersection(b.index)
    if len(idx) < MIN_SESSIONS:
        return None, None
    c = pd.Series(cash, dtype=float).reindex(idx).fillna(0.0)
    ex, bex = t.reindex(idx) - c, b.reindex(idx) - c
    var = float(bex.var())
    if not (var > 0 and math.isfinite(var)):
        return None, None
    beta = float(ex.cov(bex) / var)
    return beta, (c + beta * bex).rename("same_beta_hold")


def raw_sharpe_line(
    total: pd.Series,
    cash: pd.Series,
    bench: Optional[pd.Series] = None,
    *,
    book: str,
    bench_name: str = "SPY",
) -> Dict[str, Any]:
    """The DX93 numbers for one strategy book (JSON-ready).

    ``total``: the book's daily total return, net of costs, idle cash earning ``cash``.
    With a benchmark both rows are measured on the sessions they share, so they compare
    the same window; without one the strategy row uses all its sessions.
    """
    t = pd.Series(total, dtype=float).dropna()
    beta, hold = (None, None)
    if bench is not None:
        beta, hold = same_beta_hold(t, bench, cash)
    if hold is not None:
        t = t.reindex(hold.index)
    return {
        "decision": DECISION,
        "book": book,
        "cash": CASH_NOTE,
        "strategy": raw_stats(t, cash),
        "bench_name": bench_name,
        "beta": beta,
        "hold": raw_stats(hold, cash) if hold is not None else None,
    }


def unavailable(book: str, reason: str) -> Dict[str, Any]:
    """A line that says why there are no numbers (the report still opens with it)."""
    return {"decision": DECISION, "book": book, "unavailable": reason}


# ---------------------------------------------------------------------------
# Rendering
# ---------------------------------------------------------------------------


def _num(x: Optional[float]) -> str:
    return "—" if x is None else f"{x:.2f}"


def _pct(x: Optional[float]) -> str:
    return "—" if x is None else f"{x:.1%}"


WORDS = {  # the ML deliverable pages are in Chinese (DX69); markdown reports in English
    "en": {
        "head": [
            f"Raw, against cash ({DECISION})",
            "Sharpe",
            "Return / yr",
            "Max drawdown",
        ],
        "strategy": "Strategy: {book}",
        "hold": "Same-beta hold: {b:.2f} × {bench} + {c:.2f} × cash",
        "no_hold": "Same-beta hold ({bench} not available)",
        "window": "{start} → {end}, {n:,} sessions",
        "short": " Fewer than {m} sessions, so no numbers.",
        "note": "Cash = {cash}. {window}.{short} Display only: no gate reads these numbers ({d}).",
        "gone": "Raw Sharpe against cash ({d}): {why}.",
    },
    "zh": {
        "head": [f"对现金的原始夏普（{DECISION}）", "夏普", "年化收益", "最大回撤"],
        "strategy": "策略：{book}",
        "hold": "同贝塔持有：{b:.2f} × {bench} + {c:.2f} × 现金",
        "no_hold": "同贝塔持有（没有 {bench}）",
        "window": "{start} → {end}，{n:,} 个交易日",
        "short": " 不足 {m} 个交易日，不给数。",
        "note": "现金 = {cash}。{window}。{short}只做展示，任何门槛都不读这些数（{d}）。",
        "gone": "对现金的原始夏普（{d}）：{why}。",
    },
}


def hold_label(line: Dict[str, Any], lang: str = "en") -> str:
    w, b = WORDS[lang], line.get("beta")
    bench = line.get("bench_name", "SPY")
    if b is None:
        return w["no_hold"].format(bench=bench)
    return w["hold"].format(b=b, bench=bench, c=1.0 - b)


def rows(line: Dict[str, Any], lang: str = "en") -> List[List[str]]:
    """``[label, Sharpe, return / yr, max drawdown]`` rows: the strategy, then its hold."""
    s, h = line["strategy"], line.get("hold")
    out = [
        [
            WORDS[lang]["strategy"].format(book=line["book"]),
            _num(s["sharpe"]),
            _pct(s["ann_return"]),
            _pct(s["max_drawdown"]),
        ]
    ]
    out.append(
        [
            hold_label(line, lang),
            _num(h["sharpe"]),
            _pct(h["ann_return"]),
            _pct(h["max_drawdown"]),
        ]
        if h
        else [hold_label(line, lang), "—", "—", "—"]
    )
    return out


def note(line: Dict[str, Any], lang: str = "en") -> str:
    """One sentence under the numbers: window, cash convention, display only."""
    w = WORDS[lang]
    if "unavailable" in line:
        return w["gone"].format(d=DECISION, why=line["unavailable"])
    s = line["strategy"]
    window = (
        w["window"].format(start=s["start"], end=s["end"], n=s["n_sessions"])
        if s["n_sessions"]
        else "—"
    )
    short = (
        w["short"].format(m=MIN_SESSIONS)
        if s["sharpe"] is None and s["n_sessions"] < MIN_SESSIONS
        else ""
    )
    return w["note"].format(
        cash=line.get("cash", CASH_NOTE), window=window, short=short, d=DECISION
    )


def markdown_from_run(run_dir) -> List[str]:
    """The opening block of a review report, from the run's ``raw_sharpe.json``."""
    import json
    from pathlib import Path

    path = Path(run_dir) / RUN_FILE
    if not path.exists():
        return render_markdown(
            unavailable(
                "the strategy",
                f"this run has no {RUN_FILE} (recorded before {DECISION})",
            )
        )
    return render_markdown(json.loads(path.read_text()))


def render_markdown(line: Optional[Dict[str, Any]]) -> List[str]:
    """The opening block of a markdown report: a two-row table and one italic note."""
    if not line:
        return []
    if "unavailable" in line:
        return [f"_{note(line)}_", ""]
    out = ["| " + " | ".join(WORDS["en"]["head"]) + " |", "|---|---|---|---|"]
    out += ["| " + " | ".join(r) + " |" for r in rows(line)]
    return out + ["", f"_{note(line)}_", ""]


__all__ = [
    "CASH_NOTE",
    "MIN_SESSIONS",
    "cash_per_session",
    "markdown_from_run",
    "raw_sharpe_line",
    "raw_stats",
    "render_markdown",
    "rows",
    "note",
    "same_beta_hold",
    "unavailable",
]
