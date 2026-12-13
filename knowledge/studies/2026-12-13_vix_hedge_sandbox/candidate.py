# 2026-12-13: created by researcher drawdown-leaders. How the pick was chosen: plan.md, section 7 (after the results).
"""The candidate for the base-book bench (goal G134): hold a little VIXY while the VIX curve is inverted.

Pure functions for a daily loop, no data access. The alarm at a session's close uses the closes public by then; every
trade is at the next session's open:

    on = alarm(closes, sessions)              # True on each session whose close has the alarm on
    share_kept(on, ratio, ACTIONS[name])      # multiply the targets of FUNDS by it; the pick leaves them alone
    hedge_trades(on, ACTIONS[name])           # the opens to buy and to sell at, what, and how much

``candidate_alarms.csv`` holds the training years' dates and VIXY's return from open to open, to test a loop against.
"""

from __future__ import annotations

from typing import Dict

import numpy as np
import pandas as pd

from alpha_research.quant_data.pit import as_of

FUNDS = ["LQD", "HYG", "EMB", "TIP"]
ENTRY, EXIT = 2, 5  # closes in a row with VIX above / below VIX3M

# keep     share of the targets of FUNDS held while the alarm is on (default 1)
# rest_at  VIX / VIX3M at which the kept part is sold too, until the all clear
# hedge    what is bought, for ``size`` of NAV at the purchase; then held in shares, outside the book's drawdown tiers
# hold     sessions until it is sold; default: to the all clear
PICK = "vixy_1pct"
ACTIONS: Dict[str, Dict] = {
    PICK: {"hedge": "VIXY", "size": 0.01},
    # Beside the pick, for comparison only. All are rows of plan.md section 4; the one later run is not for them.
    "half": {"keep": 0.5},
    "half_and_vixy_1pct": {"keep": 0.5, "hedge": "VIXY", "size": 0.01},
    "two_steps": {"keep": 0.5, "rest_at": 1.10},
}
# One way, half the spread: assumed, nobody has measured it. Commissions and the ETFs' costs are the book's own.
HEDGE_COST_BP = {"VIXY": 10}


def gate_state(curve: pd.DataFrame, entry: int = ENTRY, exit_: int = EXIT) -> pd.Series:
    """True while the alarm is on. ``curve`` holds the last VIXCLS and VXVCLS closes known on each day."""
    up = (curve["VIXCLS"] > curve["VXVCLS"]).to_numpy()
    down = (curve["VIXCLS"] < curve["VXVCLS"]).to_numpy()
    out, state, n_up, n_down = np.zeros(len(curve), bool), False, 0, 0
    for i in range(len(curve)):
        n_up = n_up + 1 if up[i] else 0
        n_down = n_down + 1 if down[i] else 0
        if not state and n_up >= entry:
            state = True
        elif state and n_down >= exit_:
            state = False
        out[i] = state
    return pd.Series(out, index=curve.index)


def alarm(closes: pd.DataFrame, sessions: pd.DatetimeIndex) -> pd.Series:
    """The alarm on each of ``sessions``. ``closes``: VIXCLS and VXVCLS, dated by the day they became public.

    It only looks back, so a shorter history gives the same values. Equal to the stress gate of
    2026-12-12_base_book_components on every training session.
    """
    return gate_state(as_of(closes[["VIXCLS", "VXVCLS"]], sessions))


def share_kept(on: pd.Series, ratio: pd.Series, action: Dict) -> pd.Series:
    """Share of the targets of FUNDS to hold, decided at each session's close. ``ratio``: the last VIX / VIX3M known."""
    deep = on & (ratio >= action.get("rest_at", np.inf))
    deep = deep.groupby((~on).cumsum()).cummax()  # once reached, until the all clear
    kept = np.where(deep, 0.0, action.get("keep", 1.0))
    return pd.Series(np.where(on, kept, 1.0), on.index)


def hedge_trades(on: pd.Series, action: Dict) -> pd.DataFrame:
    """One row per alarm: the close that decides, the open that buys, and the same two for the sale.

    NaT = after the last session. Skip an alarm that comes before the hedge's first price.
    """
    days, flag = on.index, on.to_numpy().astype(int)
    start = np.flatnonzero(np.diff(np.r_[0, flag]) == 1)
    end = np.flatnonzero(np.diff(np.r_[flag, 0]) == -1) + 1
    if action.get("hold"):
        end = np.minimum(end, start + action["hold"])

    def day(at: np.ndarray) -> pd.DatetimeIndex:
        return pd.DatetimeIndex([days[k] if k < len(days) else pd.NaT for k in at])

    return pd.DataFrame(
        {
            "alarm_close": day(start),
            "buy_open": day(start + 1),
            "clear_close": day(end),
            "sell_open": day(end + 1),
            "ticker": action.get("hedge"),
            "size": action.get("size", 0.0),
        }
    )
