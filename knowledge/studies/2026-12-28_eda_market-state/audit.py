"""IDEA-120, panel P1: are the inputs sound, and does one state come out by hand? (goal G317, 2026-12-28)

Prices and the state only, 1993-01 to 2021-12; no return of any book. Writes ``audit.json``.
"""

from __future__ import annotations

import json
import math
from pathlib import Path

import market_state as ms
import numpy as np

HERE = Path(__file__).resolve().parent
BY_HAND = "2015-06-30"  # any day on which all witnesses vote


def by_hand(y, day: str, half_life: float = 15) -> float:
    """Z of the shares' fast state on one day, from the written formulas and nothing of market_state's."""
    t = y.index.get_loc(day)
    k = 1 - 0.5 ** (1 / half_life)
    names = ["SPY", "HYG", "GSG"]
    m = []
    for n in names:
        past = y[n].iloc[: t + 1].dropna().to_numpy()
        m.append(sum(k * (1 - k) ** age * v for age, v in enumerate(past[::-1])))
    before = y[names].iloc[t - 250 : t].to_numpy()
    total = 0.0
    for i in range(3):
        for j in range(3):
            a, b = before[:, i], before[:, j]
            a, b = a - a.mean(), b - b.mean()
            total += float((a * b).sum() / math.sqrt((a * a).sum() * (b * b).sum()))
    return (sum(m) / 3) / math.sqrt(k / (2 - k) * total / 9)


def main() -> None:
    d = ms.load()
    y = ms.readings(d["ret"], d["cash"])
    out = {}
    for n in d["close"]:
        level = d["close"][n].dropna()
        since = d["close"].index[d["close"].index >= level.index[0]]
        wild = y[n][y[n].abs() > 8]
        out[n] = {
            "first session": str(level.index[0].date()),
            "last session": str(level.index[-1].date()),
            "missing sessions": int(len(since) - len(level)),
            "closes equal to the day before": int((level.diff() == 0).sum()),
            "longest run of equal closes": int(
                (level.diff() == 0)
                .astype(int)
                .groupby((level.diff() != 0).cumsum())
                .sum()
                .max()
            ),
            "days beyond 8 of its own sigma": [str(x.date()) for x in wild.index],
            "open equal to 0 or below": int((d["open"][n].dropna() <= 0).sum()),
        }
    bills = d["cash"][ms.START : ms.END] * 252 * 100
    out["bill rate, % a year, 2006-08 to 2021-12"] = {
        "lowest": round(float(bills.min()), 2),
        "highest": round(float(bills.max()), 2),
        "blank": int(bills.isna().sum()),
    }
    program = float(ms.state(y, ms.SHARES, 15)[BY_HAND])
    hand = by_hand(y, BY_HAND)
    out["one Z by hand"] = {
        "day": BY_HAND,
        "state": "shares, fast, three witnesses",
        "by hand": round(hand, 6),
        "program": round(program, 6),
    }
    if not np.isclose(hand, program, atol=1e-10):
        raise SystemExit("the state rebuilt by hand differs from the program")
    (HERE / "audit.json").write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
