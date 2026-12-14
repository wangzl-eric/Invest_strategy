# 2026-12-14: created by researcher base-book-components. Definitions: plan.md, last section.
"""The five deepest falls of each book at 10% volatility, who lost them, and the deepest fall without the big events.

    PYTHONPATH=. python <this folder>/drawdowns.py          # results/drawdowns.json
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
OUT = HERE / "results"
BOOKS = ("trend", "core", "60/40", "SPY")
TD, TARGET = 252, 0.10
CALENDAR = [("2008-09-01", "2008-11-30"), ("2020-01-01", "2020-12-31")]  # G134


def at_target(r: pd.Series, rf: pd.Series) -> tuple[pd.Series, float]:
    """The curve with its return over cash scaled to 10% volatility, and the multiple."""
    ex = r - rf
    k = TARGET / (ex.std() * np.sqrt(TD))
    return rf + k * ex, float(k)


def falls(r: pd.Series) -> list[dict]:
    """Every fall: rows of the high, the low and the recovery (None: not by the end). The start counts as a high, row -1."""
    level = np.r_[1.0, np.cumprod(1 + r.to_numpy())]
    top = np.maximum.accumulate(level)
    under = level < top
    out, i = [], 1
    while i < len(level):
        if not under[i]:
            i += 1
            continue
        a = i - 1
        while i < len(level) and under[i]:
            i += 1
        low = a + int(np.argmin(level[a:i]))
        out.append(
            {
                "high": a - 1,
                "low": low - 1,
                "back": i - 1 if i < len(level) else None,
                "depth": float(level[low] / level[a] - 1),
            }
        )
    return sorted(out, key=lambda x: x["depth"])


def who(
    part: pd.DataFrame, r: pd.Series, rf: pd.Series, k: float, f: dict
) -> dict[str, float]:
    """Loss by class from the high to the low, in points; adds up to the depth. ``cash`` is the interest."""
    a, z = f["high"] + 1, f["low"] + 1
    growth = np.cumprod(1 + r.iloc[a:z].to_numpy())
    before = np.r_[1.0, growth[:-1]]
    out = {
        c: float((before * k * part[c].iloc[a:z].to_numpy()).sum() * 100) for c in part
    }
    out["cash"] = float((before * rf.iloc[a:z].to_numpy()).sum() * 100)
    return out


def classes(f: pd.DataFrame, sleeves: dict, b: str) -> pd.DataFrame:
    """Daily return over cash by class; ``other``: costs, borrowing, the cash ETF's shortfall."""
    ex = f[b] - f["cash"]
    if b == "SPY":
        return pd.DataFrame({"equity": ex})
    out = pd.DataFrame(index=f.index)
    for c, ts in sleeves.items():
        cols = [f"part|{b}|{t}" for t in ts if f"part|{b}|{t}" in f]
        if cols:
            out[c] = f[cols].sum(axis=1)
    out["other"] = ex - out.sum(axis=1)
    return out


def describe(f: pd.DataFrame, x: dict, r: pd.Series) -> dict:
    """Dates and lengths of a fall."""
    days = r.index
    high = days[max(x["high"], 0)]
    back = None if x["back"] is None else days[x["back"]]
    return {
        "high": str(high.date()),
        "low": str(days[x["low"]].date()),
        "back": None if back is None else str(back.date()),
        "depth": x["depth"] * 100,
        "down_days": x["low"] - x["high"],
        "total_days": (len(days) - 1 if back is None else x["back"]) - x["high"],
        "down_months": (days[x["low"]] - high).days / 30.44,
        "total_months": ((days[-1] if back is None else back) - high).days / 30.44,
    }


def without(f: pd.DataFrame, cuts: list, books=BOOKS) -> dict:
    """Deepest fall of each book on the days left; the joins a fall crosses are named."""
    keep = pd.Series(True, index=f.index)
    for a, b in cuts:
        keep.loc[a:b] = False
    g = f[keep]
    out = {"sessions": len(g)}
    for b in books:
        r, k = at_target(g[b], g["cash"])
        x = falls(r)[0]
        d = describe(g, x, r)
        d["k"] = k
        end = d["back"] or str(g.index[-1].date())
        d["crosses_down"] = [c for c in cuts if d["high"] < c[0] and d["low"] > c[1]]
        d["crosses"] = [c for c in cuts if d["high"] < c[0] and end > c[1]]
        out[b] = d
    return out


def main() -> None:
    f = pd.read_csv(OUT / "daily.csv.gz", index_col="date", parse_dates=True)
    run = json.loads((OUT / "run.json").read_text())
    if f.index.max() > pd.Timestamp(run["clock"]):
        raise SystemExit("a row after the training period")
    res: dict = {"five": {}, "k": {}, "last_day": str(f.index[-1].date())}
    own, spy = {}, {}
    for b in BOOKS:
        r, k = at_target(f[b], f["cash"])
        part, found = classes(f, run["sleeves"], b), falls(r)
        rows = []
        for x in found[:5]:
            d = describe(f, x, r)
            d["who"] = who(part, r, f["cash"], k, x)
            if abs(sum(d["who"].values()) - d["depth"]) > 1e-6:
                raise SystemExit(f"{b} {d['high']}: the losses do not add up")
            rows.append(d)
        res["five"][b], res["k"][b] = rows, k
        # the fall that holds each crisis, for the cut by dates
        own[b] = {}
        for name, day0, day1 in (
            ("2008", "2008-09-15", "2009-03-09"),
            ("2020", "2020-03-09", "2020-03-23"),
        ):
            hit = [
                d
                for d in (describe(f, x, r) for x in found)
                if d["high"] <= day1 and (d["back"] or "9999") >= day0
            ]
            own[b][name] = min(hit, key=lambda d: d["depth"]) if hit else None
    # each crisis by SPY's own high and low, the same days for every book
    r = at_target(f["SPY"], f["cash"])[0]
    days = f.index
    for name in ("2008", "2020"):
        d = own["SPY"][name]
        first = days[days.get_loc(pd.Timestamp(d["high"])) + 1]  # the high itself stays
        spy[name] = (str(first.date()), d["low"])
    res["own"], res["spy_dates"] = own, spy
    res["without"] = {
        "nothing": without(f, []),
        "calendar": without(f, CALENDAR),
        "dates": without(f, list(spy.values())),
        "own_dates": {
            b: without(
                f,
                [
                    (
                        str(days[days.get_loc(pd.Timestamp(d["high"])) + 1].date()),
                        d["back"] or res["last_day"],
                    )
                    for d in own[b].values()
                    if d
                ],
                (b,),
            )
            for b in BOOKS
        },
    }
    (OUT / "drawdowns.json").write_text(json.dumps(res, indent=1) + "\n")


if __name__ == "__main__":
    main()
