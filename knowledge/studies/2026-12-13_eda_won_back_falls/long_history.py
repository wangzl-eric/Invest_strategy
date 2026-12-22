"""IDEA-091 on longer histories: does a won-back fall forecast calmer days there? (lead's check, goal G264)

Post hoc (2026-12-22, after the recorded checks), volatility only: no return is averaged or sorted here.
The card's question, asked of single funds and fixed mixes instead of the book's core. A fall month is one in which the
series fell, inside the month, by at least a normal month's move (its own volatility of the last 252 sessions, divided by
the square root of 12). It is won back when at least half of that is recovered by the month-end. The month leaves the
252-session window and older sessions fill it. Error = |ln(forecast / realised)|. Sessions 1 to 63 and 64 to 252 after the
month-end are read, to 2025-09-30. The card's three discovery months are kept here; on SPY setting them aside moves no
share by more than one point.

Run from the repo root: ``python knowledge/studies/2026-12-13_eda_won_back_falls/long_history.py`` → long_history.json
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from knowledge.shared.eda import explore_nb as nb

END = "2025-09-30"
WINDOW, QUARTER = 252, 63


def vol(x: pd.Series) -> float:
    return float(x.std() * WINDOW**0.5)


def fall_and_rebound(returns: pd.Series) -> tuple[float, float]:
    """Deepest fall inside the month (the opening value counts as a high) and the share of it won back."""
    path = np.r_[1.0, np.cumprod(1.0 + returns.to_numpy())]
    drawdown = 1.0 - path / np.maximum.accumulate(path)
    low = int(drawdown.argmax())
    high = int(path[: low + 1].argmax())
    span = path[high] - path[low]
    return float(drawdown[low]), float(
        (path[-1] - path[low]) / span
    ) if span > 0 else float("nan")


def months(returns: pd.Series) -> pd.DataFrame:
    r = returns.dropna()
    ends = pd.DatetimeIndex(
        pd.Series(r.index, index=r.index).groupby(r.index.to_period("M")).last()
    )
    rows = []
    for before, end in zip(ends[:-1], ends[1:]):
        old, after = r.loc[:before], r.loc[r.index > end]
        if len(old) < WINDOW or len(after) < QUARTER:
            continue
        fall, back = fall_and_rebound(r.loc[(r.index > before) & (r.index <= end)])
        rows.append(
            {
                "month": end,
                "fall": fall >= vol(old.tail(WINDOW)) / 12**0.5,
                "won": back >= 0.5,
                "usual": vol(r.loc[:end].tail(WINDOW)),
                "without": vol(old.tail(WINDOW)),
                "quarter": vol(after[:QUARTER]),
                "later": vol(after[QUARTER:WINDOW]) if len(after) >= WINDOW else np.nan,
            }
        )
    return pd.DataFrame(rows).set_index("month")


def share_better(g: pd.DataFrame, horizon: str) -> float:
    g = g.dropna(subset=[horizon])
    error = {k: np.log(g[k] / g[horizon]).abs() for k in ("usual", "without")}
    return round(float((error["without"] < error["usual"]).mean()), 3)


def summary(returns: pd.Series) -> dict:
    z = months(returns)
    out = {"first_month": f"{z.index[0]:%Y-%m}", "calm_quarter_over_window": None}
    for name, g in (
        ("won_back", z[z.fall & z.won]),
        ("not_won_back", z[z.fall & ~z.won]),
        ("calm", z[~z.fall]),
    ):
        ratio = round(float((g.quarter / g.usual).median()), 2)
        if name == "calm":
            out["calm_quarter_over_window"] = ratio
            continue
        out[name] = {
            "months": len(g),
            "better_without_quarter": share_better(g, "quarter"),
            "better_without_later": share_better(g, "later"),
            "quarter_over_window": ratio,
        }
    return out


def main() -> None:
    r = nb.etf_returns(["SPY", "IEF", "LQD", "GLD"], end=END)
    both = r[["SPY", "IEF"]].dropna()
    inverse = 1.0 / both.rolling(QUARTER).std().shift(1)
    series = {
        "SPY": r["SPY"],
        "60% SPY, 40% IEF": 0.6 * both["SPY"] + 0.4 * both["IEF"],
        "SPY and IEF at equal volatility": (
            both * inverse.div(inverse.sum(axis=1), axis=0)
        ).sum(axis=1, min_count=2),
        "LQD": r["LQD"],
        "GLD": r["GLD"],
    }
    result = {name: summary(x) for name, x in series.items()}
    Path(__file__).with_name("long_history.json").write_text(
        json.dumps(result, indent=1) + "\n", encoding="utf-8"
    )
    print(json.dumps(result, indent=1))


if __name__ == "__main__":
    main()
