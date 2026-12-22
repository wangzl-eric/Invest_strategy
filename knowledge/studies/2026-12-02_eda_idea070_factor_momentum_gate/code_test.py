"""IDEA-070 EDA: the gate code on made-up prices with a known answer (a code check only, not a research result).

2026-12-23: researcher session rf-team-g160-bond-state (G270).
Usage (repo root): python knowledge/studies/2026-12-02_eda_idea070_factor_momentum_gate/code_test.py
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("idea070_spread", HERE / "spread.py")
spread = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(spread)


def made_up() -> tuple[pd.DataFrame, list[str]]:
    """Thirty funds with a fixed daily drift that rises with the fund's number: the ranking is known.

    Every month the top ten beat the bottom ten, except where the top ten are knocked down by 1% a day over the
    last ten sessions of one chosen month.
    """
    idx = pd.bdate_range("2000-01-03", "2004-12-31")
    names = [f"F{i:02d}" for i in range(29)] + ["SPY"]
    drift = np.linspace(0.0001, 0.0009, len(names))
    step = np.tile(drift, (len(idx), 1))
    hit = spread.month_ends(idx)
    hit = hit[(hit.year == 2003) & (hit.month == 6)][0]
    last10 = idx.get_loc(hit)
    step[last10 - 9 : last10 + 1, -10:] = -0.01
    tr = pd.DataFrame(np.exp(np.cumsum(step, axis=0)), index=idx, columns=names)
    return tr, names


if __name__ == "__main__":
    tr, names = made_up()
    tab, members = spread.month_table(tr)
    top, bottom = members[tab.index[0]]
    print("top third is the ten fastest:", top == names[-10:])
    print("bottom third is the ten slowest:", bottom == names[:10])

    calm = pd.Timestamp("2002-03-29")
    want = np.exp(21 * np.linspace(0.0001, 0.0009, 30)) - 1
    print(
        "F of a calm month is the known number:",
        bool(np.isclose(tab.F.loc[calm], want[-10:].mean() - want[:10].mean())),
    )
    off = list(tab.index[tab.G == 0].strftime("%Y-%m"))
    print("off months (the knocked-down month only):", off)

    months = tab.index
    mk = spread.market_table(tr, months)
    print(
        "market table: a calm month of SPY is 21 days of its drift:",
        bool(np.isclose(mk.spy_month.loc[calm], np.exp(21 * 0.0009) - 1)),
    )

    close = pd.DataFrame(10.0, index=tr.index, columns=names)
    volume = pd.DataFrame(1000.0, index=tr.index, columns=names)
    volume.loc["2003-03-01":, names[-10:]] = 500.0
    v = spread.volume_ratio(close, volume, members)
    print(
        "volume ratio: 1 before, 0.5 after, -50% against its own past a month later:",
        round(float(v.ratio.loc["2002-03-29"]), 3),
        round(float(v.ratio.loc["2003-04-30"]), 3),
        round(float(v.rel.loc["2003-04-30"]), 3),
    )

    print("runs:", spread.runs(pd.Series([1, 1, 0, 1, 0, 0, 1, 1, 1])))

    on = pd.Series(
        [0.3, 0.1, 0.2],
        index=pd.to_datetime(["2001-01-31", "2001-03-30", "2001-05-31"]),
    )
    low = pd.Series([0.0, -0.1], index=pd.to_datetime(["2001-02-28", "2001-04-30"]))
    d = spread.ic_difference(on, low)
    print(
        "IC difference: 0.2 on, -0.05 off, gap 0.25:",
        round(d["on_mean"], 3),
        round(d["off_mean"], 3),
        round(d["on_minus_off"], 3),
    )
