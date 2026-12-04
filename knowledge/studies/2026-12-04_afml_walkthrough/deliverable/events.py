# 2026-12-04: created by researcher afml-etf-meta, assignment G50 (owner decision DX69). Rule fixed in plan.md s.20.4.
"""Key events: every SPY down leg of 15% or more, swing peak to trough. Reads SPY alone.

    PYTHONPATH=. python knowledge/studies/2026-12-04_afml_walkthrough/deliverable/events.py
"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from alpha_research.signals.bundle import load_bundle
from alpha_research.signals.spec import SignalInput

HERE = Path(__file__).resolve().parent
CLOCK = "2025-09-30"
FIRST, LAST = "2006-01-03", "2025-09-29"
THRESHOLD = 0.15
BEFORE, AFTER = 63, 126
# plain names, given to the dates after the rule found them; they decide nothing
NAMES = {
    "2007-10-09": "2008 金融危机·第一段（高点到雷曼之后）",
    "2008-11-04": "2008 金融危机·第二段（大选后再跌）",
    "2009-01-06": "2008 金融危机·第三段（2009 年初到大底）",
    "2010-04-23": "2010 欧债危机初起与闪电崩盘",
    "2011-04-29": "2011 美债降级与欧债危机",
    "2018-09-20": "2018 年四季度加息抛售",
    "2020-02-19": "2020 新冠崩盘",
    "2022-01-03": "2022 通胀与加息熊市",
    "2022-08-16": "2022 夏季反弹后再下探",
    "2025-02-19": "2025 关税冲击",
}


def spy_close() -> pd.Series:
    b = load_bundle([SignalInput(kind="etf_bars", ids=["SPY"])], research_clock=CLOCK)
    s = b.etf("tr_index")["SPY"].sort_index().dropna()
    assert s.index.max() <= pd.Timestamp(CLOCK)
    return s.loc[FIRST:LAST]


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


def events(close: pd.Series) -> list:
    out = []
    n = len(close)
    for k, (peak, trough, is_open) in enumerate(down_legs(close), 1):
        i, j = close.index.get_loc(peak), close.index.get_loc(trough)
        lo, hi = max(i - BEFORE, 0), min(j + AFTER, n - 1)
        key = str(peak.date())
        out.append(
            {
                "id": k,
                "name": NAMES.get(key, key),
                "peak": key,
                "trough": str(trough.date()),
                "open": bool(is_open),
                "spy_return": round(float(close[trough] / close[peak] - 1), 6),
                "sessions": int(j - i),
                "window_start": str(close.index[lo].date()),
                "window_end": str(close.index[hi].date()),
                "clipped_start": bool(i - BEFORE < 0),
                "clipped_end": bool(j + AFTER > n - 1),
            }
        )
    return out


def main() -> None:
    close = spy_close()
    found = events(close)
    payload = {
        "rule": "SPY total-return index, daily closes; zigzag, 15% both ways; every down leg, peak to trough",
        "span": [str(close.index[0].date()), str(close.index[-1].date()), len(close)],
        "window_sessions": {"before_peak": BEFORE, "after_trough": AFTER},
        "events": found,
    }
    (HERE / "events.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
    )
    for e in found:
        print(
            e["id"],
            e["peak"],
            "->",
            e["trough"],
            f"{e['spy_return']:+.1%}",
            e["sessions"],
            "open" if e["open"] else "",
            e["name"],
            "| window",
            e["window_start"],
            e["window_end"],
            "clipped" if e["clipped_start"] or e["clipped_end"] else "",
        )
    print(payload["span"])


if __name__ == "__main__":
    main()
