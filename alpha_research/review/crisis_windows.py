"""Named crisis windows for the formal review (UP-23, DX43 §3.4; DX21 exemption).

One table, in ``performance.json["crisis_windows"]`` and in ``03_PROFESSIONAL_REPORT.md``:
for each named window, the strategy's cumulative return, its maximum drawdown inside
the window, the return of each benchmark stream (SPY buy-and-hold, a daily-rebalanced
60/40 SPY/IEF, the manifest's benchmark when it differs) and strategy minus benchmark.

The windows follow the DX42 event list (``docs/plans/2026-11-19_eda_step_design.md``
§4). A window's return runs from the close of its first date to the close of its last
(dates strictly after ``start`` up to and including ``end``). A stream that does not
cover the whole window shows ``n/a``; a window that ends after the run's data end
(the embargo of a non-final run) is marked ``embargoed`` and only fills in on the
final run. Display only: no gate or verdict reads this table.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Sequence, Tuple

import pandas as pd

# (name, start, end) — trading dates; end is the trough or the window's last day.
CRISIS_WINDOWS: Tuple[Tuple[str, str, str], ...] = (
    ("GFC", "2007-10-09", "2009-03-09"),
    ("2011 US downgrade", "2011-07-22", "2011-10-03"),
    ("2015 CNY devaluation", "2015-08-10", "2015-08-25"),
    ("2018 Volmageddon", "2018-01-26", "2018-02-08"),
    ("2018 Q4 selloff", "2018-10-03", "2018-12-24"),
    ("COVID crash", "2020-02-19", "2020-03-23"),
    ("2022 rate hikes", "2022-01-03", "2022-10-12"),
    ("2023 SVB", "2023-03-08", "2023-03-17"),
    ("2024 yen carry unwind", "2024-07-16", "2024-08-05"),
    ("2025 Liberation Day", "2025-04-02", "2025-04-08"),
    ("2025 Israel-Iran", "2025-06-12", "2025-06-24"),
)

STRATEGY = "strategy"


def sixty_forty(spy: pd.Series, ief: pd.Series) -> pd.Series:
    """Daily returns of a daily-rebalanced 60% SPY / 40% IEF book (prices in)."""
    r = pd.concat(
        [
            spy.ffill().pct_change(fill_method=None),
            ief.ffill().pct_change(fill_method=None),
        ],
        axis=1,
    ).dropna()
    return (0.6 * r.iloc[:, 0] + 0.4 * r.iloc[:, 1]).rename("60/40 SPY/IEF")


def _window_stats(
    r: pd.Series, start: pd.Timestamp, end: pd.Timestamp
) -> Optional[Dict[str, float]]:
    r = r.dropna()
    if r.empty or r.index.min() > start or r.index.max() < end:
        return None  # the stream does not cover the whole window
    seg = r.loc[(r.index > start) & (r.index <= end)]
    if seg.empty:
        return None
    path = (1.0 + seg).cumprod()
    level = pd.concat([pd.Series([1.0]), path.reset_index(drop=True)])
    mdd = float((level / level.cummax() - 1.0).min())
    return {
        "return": float(path.iloc[-1] - 1.0),
        "max_drawdown": mdd,
        "n_days": int(len(seg)),
    }


def crisis_table(
    streams: Dict[str, pd.Series],
    *,
    data_end: Optional[pd.Timestamp] = None,
    windows: Sequence[Tuple[str, str, str]] = CRISIS_WINDOWS,
) -> Dict[str, Any]:
    """Per-window returns of ``streams`` (daily returns; key ``strategy`` required)."""
    if STRATEGY not in streams:
        raise KeyError("crisis_table needs a 'strategy' stream")
    data_end = (
        pd.Timestamp(data_end)
        if data_end is not None
        else streams[STRATEGY].index.max()
    )
    benchmarks = [k for k in streams if k != STRATEGY]
    rows: List[Dict[str, Any]] = []
    for name, a, b in windows:
        start, end = pd.Timestamp(a), pd.Timestamp(b)
        row: Dict[str, Any] = {"window": name, "start": a, "end": b}
        if end > data_end:
            row["status"] = "embargoed"
            rows.append(row)
            continue
        strat = _window_stats(streams[STRATEGY], start, end)
        row["status"] = "ok" if strat else "not covered"
        row[STRATEGY] = strat
        row["benchmarks"] = {}
        for k in benchmarks:
            bench = _window_stats(streams[k], start, end)
            row["benchmarks"][k] = {
                **(bench or {"return": None, "max_drawdown": None}),
                "strategy_minus": (
                    strat["return"] - bench["return"] if strat and bench else None
                ),
            }
        rows.append(row)
    return {
        "available": True,
        "display_only": True,
        "note": "UP-23 / DX43 §3.4 (DX21 exemption). Display only: no gate reads it.",
        "data_end": str(data_end.date()),
        "benchmarks": benchmarks,
        "windows": rows,
    }


def _pct(x: Optional[float]) -> str:
    return "n/a" if x is None else f"{x * 100:.1f}%"


def render_crisis_table(table: Dict[str, Any]) -> List[str]:
    """Markdown lines (English, like the professional report)."""
    if not table or not table.get("available"):
        return []
    benches = table.get("benchmarks", [])
    head = (
        "| window | dates | strategy | strategy MDD | "
        + " | ".join(f"{b} | strategy − {b}" for b in benches)
        + " |"
    )
    sep = "|---|---|---:|---:|" + "---:|---:|" * len(benches)
    L = [
        "## Crisis Windows",
        "",
        "_Named stress windows (DX42 event list). Return = close of the first date to the "
        "close of the last; MDD inside the window. Display only — no gate reads it._",
        "",
        head,
        sep,
    ]
    embargoed = []
    for w in table["windows"]:
        if w["status"] == "embargoed":
            embargoed.append(w["window"])
            continue
        s = w.get(STRATEGY) or {}
        cells = [
            w["window"],
            f"{w['start']} → {w['end']}",
            _pct(s.get("return")),
            _pct(s.get("max_drawdown")),
        ]
        for b in benches:
            bb = w.get("benchmarks", {}).get(b, {})
            cells += [_pct(bb.get("return")), _pct(bb.get("strategy_minus"))]
        L.append("| " + " | ".join(cells) + " |")
    if embargoed:
        L += [
            "",
            f"_After the data end ({table['data_end']}), shown on the final run only: "
            + ", ".join(embargoed)
            + "._",
        ]
    L.append("")
    return L


__all__ = ["CRISIS_WINDOWS", "crisis_table", "render_crisis_table", "sixty_forty"]
