# 2026-12-13, night: written by researcher etf-pairs-rv (goal G131/G134) after the sandbox run (sandbox_plan.md §6).
"""The candidate for the bench of G134: an alarm, what to do while it is on, and the costs.

It MISSED the line written before the run (luck 10.2% against at most 10%), so it is handed over to be compared, not to
open the holdout.

    from candidate import alarm, action, COST_TIMES
    on = alarm("2021-12-31")         # bool at each close; True = hold the action from the next open
    w = action(weights_row, past)    # target weights at the close of the alarm, from the book's own weights

**Alarm.** VIX at or above VIX3M while the dollar's ten-session rise is above 80% of its earlier values arms it. It goes
on at the first close, that day or within ten sessions, at which the stand-in mix stands at its lowest close of 21
sessions. It stays on for 20 sessions. FRED values count one session late. Nothing after ``end`` is read.

**Action.** Sell LQD, HYG and EMB; buy IEF with the volatility of what was sold (63 sessions to that close); leave the
rest alone. After 20 sessions go back to the book.

    python candidate.py              # data/candidate.json, and the check on shortened data
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import liq_inputs as li  # noqa: E402
import liq_rules as sq  # noqa: E402
import liq_sandbox as sb  # noqa: E402

START = "2008-06-06"  # first close at which every reading of the study exists
SELL, BUY, SESSIONS, COST_TIMES = ["LQD", "HYG", "EMB"], "IEF", "20 sessions", 3.0


def alarm(end: str = "2021-12-31") -> pd.Series:
    """True at every close from which the action is held. Reads nothing after ``end``."""
    from knowledge.shared.eda.data import load_fred

    end = pd.Timestamp(end)
    assert end <= li.SEEN_END, "training years only"
    b = li.bars(end)
    f = load_fred(
        ["VIXCLS", "VXVCLS", "DTWEXBGS"],
        on=b.days,
        start=li.FIRST,
        clock=str(end.date()),
    )
    curve = f["VIXCLS"] / f["VXVCLS"]
    rise = sq.percentile_so_far(np.log(f["DTWEXBGS"]).diff(sq.H))
    both = (sq.percentile_so_far(curve) + rise) / 2
    w = sq.mix_weights(b.ex[sq.UNIVERSE], sq.SLEEVES)
    mix = (w.shift(1) * b.ex[sq.UNIVERSE]).sum(axis=1, min_count=1).fillna(0.0)
    win = b.days[b.days >= START]
    s = SimpleNamespace(
        go=((curve >= 1) & (rise >= sq.OUT_AT)).loc[win].to_numpy(bool),
        both=both.loc[win].to_numpy(float),
        curve=curve.loc[win].to_numpy(float),
        credit=np.zeros(len(win)),
        value=(1 + mix).cumprod().loc[win].to_numpy(float),
    )
    return pd.Series(sb.gate(s, SESSIONS, "new low"), index=win, name="on")


def action(weights: pd.Series, past: pd.DataFrame) -> pd.Series:
    """Target weights while the alarm is on. ``weights``: the book's at the close of the alarm. ``past``: daily returns
    over cash up to that close."""
    old = weights.reindex(past.columns).fillna(0.0)
    last = past.tail(sq.VOL)
    sold = last[SELL].fillna(0.0) @ old[SELL]
    new = old.copy()
    new[SELL] = 0.0
    new[BUY] += float(sold.std(ddof=0) / last[BUY].std(ddof=0))
    return new


def build() -> None:
    on = alarm()
    picked = json.loads((HERE / "data" / "sandbox.json").read_text())["pick"]["exits"]
    spells = sq.spells(on)
    mine = [
        (str(on.index[a].date()), str(on.index[b].date()))
        for a, b in zip(spells["on"], spells["off"])
    ]
    assert mine == [(x["on"], x["back"]) for x in picked]
    for end in ("2010-06-30", "2012-12-31", "2016-01-29", "2019-03-29"):
        short = alarm(end)
        assert short.equals(on.loc[:end]), end
    b = li.bars(li.SEEN_END)
    w = sq.mix_weights(b.ex[sq.UNIVERSE], sq.SLEEVES)
    rows = []
    for (a, z), x in zip(mine, picked):
        new = action(w.loc[a], b.ex[sq.UNIVERSE].loc[:a])
        rows.append(
            {
                "on": a,
                "back": z,
                "bought_IEF": round(float(new[BUY] - w.loc[a, BUY]), 3),
                "sold": round(float(w.loc[a, SELL].sum()), 3),
                "paid_pct_of_mix": x["paid"],
            }
        )
    out = {
        "name": "pair_new_low_credit_to_treasuries_20",
        "status": "missed the line written before the run; not for the holdout",
        "alarm": "VIX >= VIX3M and dollar reading >= 0.80; on at the first 21-session low of the mix within 10 sessions; 20 sessions",
        "action": "sell LQD, HYG, EMB; buy IEF of the same 63-session volatility",
        "costs": "measured ETF cost with a 2 bp floor, shown at 1x and 3x; next open",
        "alarms": rows,
    }
    (HERE / "data" / "candidate.json").write_text(json.dumps(out, indent=1) + "\n")
    print(len(rows), "alarms; the same on data cut at four earlier dates")


if __name__ == "__main__":
    build()
