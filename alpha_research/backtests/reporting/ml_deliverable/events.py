"""DX69 key events and their case studies: SPY down legs of 15% or more, and every book before, during and after.

:func:`down_legs` is G50's zigzag (``knowledge/studies/2026-12-04_afml_walkthrough/deliverable/events.py``), kept
here so a study computes its events from SPY alone with the shared rule; the builder itself only reads
``events.json``. :func:`case_table` and :func:`case_facts` read a run's saved daily series.
"""

from __future__ import annotations

from typing import Dict, List, Optional

import numpy as np
import pandas as pd

THRESHOLD = 0.15
BEFORE, AFTER = 63, 126


def down_legs(close: pd.Series, threshold: float = THRESHOLD) -> list:
    """Zigzag with the same threshold both ways: (peak date, trough date, still open)."""
    legs = []
    falling = False
    peak = trough = close.index[0]
    for day, price in close.items():
        if not falling:
            if price > close[peak]:
                peak = day
            elif price <= close[peak] * (1 - threshold):
                falling, trough = True, day
        elif price < close[trough]:
            trough = day
        elif price >= close[trough] * (1 + threshold):
            legs.append((peak, trough, False))
            falling = False
            peak = day
    if falling:
        legs.append((peak, trough, True))
    return legs


def make_events(
    close: pd.Series,
    names: Optional[Dict[str, str]] = None,
    threshold: float = THRESHOLD,
    before: int = BEFORE,
    after: int = AFTER,
) -> Dict[str, object]:
    """The ``events.json`` payload from SPY closes alone (a total-return index, one value per session)."""
    names = names or {}
    out = []
    n = len(close)
    for k, (peak, trough, is_open) in enumerate(down_legs(close, threshold), 1):
        i, j = close.index.get_loc(peak), close.index.get_loc(trough)
        lo, hi = max(i - before, 0), min(j + after, n - 1)
        key = str(pd.Timestamp(peak).date())
        out.append(
            {
                "id": k,
                "name": names.get(key, key),
                "peak": key,
                "trough": str(pd.Timestamp(trough).date()),
                "open": bool(is_open),
                "spy_return": round(float(close[trough] / close[peak] - 1), 6),
                "sessions": int(j - i),
                "window_start": str(pd.Timestamp(close.index[lo]).date()),
                "window_end": str(pd.Timestamp(close.index[hi]).date()),
                "clipped_start": bool(i - before < 0),
                "clipped_end": bool(j + after > n - 1),
            }
        )
    return {
        "rule": f"SPY total-return index, daily closes; zigzag, {threshold:.0%} both ways; every down leg, peak to trough",
        "span": [
            str(pd.Timestamp(close.index[0]).date()),
            str(pd.Timestamp(close.index[-1]).date()),
            n,
        ],
        "window_sessions": {"before_peak": before, "after_trough": after},
        "events": out,
    }


def _segments(closes: List[str], e: dict) -> Dict[str, tuple]:
    where = {c: k for k, c in enumerate(closes)}
    i, j = where[e["peak"]], where[e["trough"]]
    lo, hi = where[e["window_start"]], where[e["window_end"]]
    # return row k is earned from close k to close k + 1
    return {"before": (lo, i), "during": (i, j), "after": (j, hi)}


def case_table(
    daily: pd.DataFrame, closes: List[str], events: List[dict], series: List[str]
) -> pd.DataFrame:
    """Return and max drawdown of every series before, during and after each event (G50's cases.csv)."""
    rows = []
    for e in events:
        segments = _segments(closes, e)
        for name in series:
            total = daily[f"{name}__total"].to_numpy(float)
            row = {"event": e["id"], "book": name}
            for label, (a, b) in segments.items():
                path = np.concatenate([[1.0], np.cumprod(1 + total[a:b])])
                row[f"{label}_return"] = float(path[-1] - 1)
                row[f"{label}_max_drawdown"] = float(
                    (path / np.maximum.accumulate(path) - 1).min()
                )
                row[f"{label}_sessions"] = int(b - a)
            rows.append(row)
    return pd.DataFrame(rows)


def case_facts(
    daily: pd.DataFrame, closes: List[str], e: dict, book: str
) -> Dict[str, object]:
    """Exposure of one book around one event: at the peak, during the fall, at the trough; first net-short day."""
    i, j = _segments(closes, e)["during"]
    lo = _segments(closes, e)["before"][0]
    net = daily[f"{book}__net"].to_numpy(float)
    gross = daily[f"{book}__gross"].to_numpy(float)
    last = len(net) - 1
    fact: Dict[str, object] = {
        "net_at_peak": float(net[min(i, last)]),
        "gross_at_peak": float(gross[min(i, last)]),
        "net_during": float(net[i:j].mean()) if j > i else float("nan"),
        "gross_during": float(gross[i:j].mean()) if j > i else float("nan"),
        "net_at_trough": float(net[min(j, last)]),
        "gross_at_trough": float(gross[min(j, last)]),
        "gross_before": float(gross[lo:i].mean()) if i > lo else float("nan"),
    }
    short = [k for k in range(i + 1, j + 1) if k <= last and net[k] < 0]
    if net[min(i, last)] < 0:
        fact["first_net_short"] = {"state": "at_peak"}
    elif short:
        spy = np.concatenate(
            [[1.0], np.cumprod(1 + daily["spy__total"].to_numpy(float))]
        )
        k = short[0]
        fact["first_net_short"] = {
            "state": "later",
            "date": closes[k],
            "sessions_after_peak": int(k - i),
            "spy_fall_done": float((spy[k] / spy[i] - 1) / (spy[j] / spy[i] - 1)),
        }
    else:
        fact["first_net_short"] = {"state": "never"}
    return fact


def case_sentences(
    fact: Dict[str, object], name: str, during: Dict[str, float], names: Dict[str, str]
) -> List[str]:
    """The same plain sentences for every event and book, from the facts above (G50's template, any book)."""
    one = (
        f"{name}在高点当天净敞口 {fact['net_at_peak']:+.0%}（总敞口 {fact['gross_at_peak']:.0%}），"
        f"下跌期间平均净 {fact['net_during']:+.0%}、总 {fact['gross_during']:.0%}，低点当天净 {fact['net_at_trough']:+.0%}。"
    )
    first = fact["first_net_short"]
    if first["state"] == "at_peak":
        two = "它在高点当天就已经是净空。"
    elif first["state"] == "never":
        two = "从高点到低点，它一天都没有转为净空。"
    else:
        two = (
            f"它在高点后第 {first['sessions_after_peak']} 个交易日（{first['date']}）第一次转为净空，"
            f"那时 SPY 已经走完整段跌幅的 {first['spy_fall_done']:.0%}。"
        )
    three = "期间收益：" + "，".join(f"{names[k]} {v:+.1%}" for k, v in during.items()) + "。"
    return [one, two, three]


__all__ = [
    "AFTER",
    "BEFORE",
    "THRESHOLD",
    "case_facts",
    "case_sentences",
    "case_table",
    "down_legs",
    "make_events",
]
