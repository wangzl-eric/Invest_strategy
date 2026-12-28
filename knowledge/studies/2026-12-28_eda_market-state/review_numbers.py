"""IDEA-120, failure review: where the gain and the price of step 2 fell. Description of the two recorded looks.

    python review_numbers.py        # needs the released code; prints and writes review.json

Points as in eda_plan.md section 5: daily returns times 100, on the common size L, before k. No new book is made.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import looks  # noqa: E402
import market_state as ms  # noqa: E402

STEP, MIX = "step 2", "fixed mix of step 2"


def spells(cut: pd.Series):
    """First and last session of every unbroken run of sessions held with a cut."""
    run = (cut != cut.shift()).cumsum()
    return [(g.index[0], g.index[-1]) for _, g in cut.groupby(run) if g.iloc[0]]


def review(ret: pd.DataFrame, f: pd.DataFrame, falls: pd.DataFrame) -> dict:
    """``ret``: daily returns of the books; ``f``: shares held of each leg, known at the close before."""
    inside = pd.Series(False, ret.index)
    after = pd.Series(False, ret.index)
    rebound_of = pd.Series("", ret.index)  # the start of the last fall before it
    for row in falls.itertuples():
        inside |= (ret.index > row.start) & (ret.index <= row.low)
        i = ret.index.get_loc(row.low)
        after.iloc[i + 1 : i + 22] = True
        rebound_of.iloc[i + 1 : i + 22] = str(row.start.date())
    after &= ~inside
    gap = {
        "60/40": 100 * (ret[STEP] - ret["step 1"]),
        "fixed mix": 100 * (ret[STEP] - ret[MIX]),
    }
    held = {
        "both held": (f["shares"] == 1) & (f["treasuries"] == 1),
        "only shares cut": (f["shares"] < 1) & (f["treasuries"] == 1),
        "only Treasuries cut": (f["shares"] == 1) & (f["treasuries"] < 1),
        "both cut": (f["shares"] < 1) & (f["treasuries"] < 1),
    }
    ours = gap["60/40"]
    out: dict = {
        "by fall": [
            {
                "start": str(row.start.date()),
                "low": str(row.low.date()),
                "avoided": ours[
                    (ours.index > row.start) & (ours.index <= row.low)
                ].sum(),
                "21 sessions after": ours[
                    after & (rebound_of == str(row.start.date()))
                ].sum(),
            }
            for row in falls.itertuples()
        ]
    }
    for name, g in gap.items():
        out[f"against {name}"] = {
            "all": g.sum(),
            "in the falls": g[inside].sum(),
            "21 sessions after a low": g[after].sum(),
            "other days": g[~inside & ~after].sum(),
            "by year": {
                str(y): [v[inside[v.index]].sum(), v[~inside[v.index]].sum()]
                for y, v in g.groupby(g.index.year)
            },
            "by what was held": {
                k: [int(m.sum()), g[m & inside].sum(), g[m & ~inside].sum()]
                for k, m in held.items()
            },
        }
    out["spells"] = {
        leg: [
            {
                "from": str(a.date()),
                "to": str(b.date()),
                "sessions": int(((ret.index >= a) & (ret.index <= b)).sum()),
                "in the falls": gap["60/40"][a:b][inside[a:b]].sum(),
                "other days": gap["60/40"][a:b][~inside[a:b]].sum(),
            }
            for a, b in spells(f[leg] < 1)
        ]
        for leg in ("shares", "treasuries")
    }
    return out


def main() -> None:
    data = ms.load()
    lever = ms.size(data["ret"])
    _, f = ms.books(data)
    on = ms.period(data["close"].index)
    ret = pd.DataFrame(
        {k: ms.book(data, f[k], lever)["ret"] for k in ("step 1", STEP, MIX)}
    ).astype(float)
    told = json.loads((HERE / "looks.json").read_text())
    out = review(ret, f[STEP].shift(1)[on], looks.read_falls()["60/40"])
    book = told["books"][STEP]
    by_fall = out["by fall"]
    for ours, theirs in (
        (sum(r["avoided"] for r in by_fall), book["points avoided"]),
        (
            sum(r["21 sessions after"] for r in by_fall),
            out["against 60/40"]["21 sessions after a low"],
        ),
        (out["against 60/40"]["in the falls"], book["points avoided"]),
        (
            out["against 60/40"]["all"],
            book["points avoided"] + book["points on other days"],
        ),
    ):
        if abs(ours - theirs) > 1e-6:
            raise SystemExit("does not give back the recorded points")
    text = json.dumps(
        out, indent=1, default=lambda v: float(np.asarray(v, dtype=float))
    )
    (HERE / "review.json").write_text(text + "\n")
    print(text)


if __name__ == "__main__":
    main()
