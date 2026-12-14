# 2026-12-13, night: written by researcher etf-pairs-rv (goal G131) on sandbox_plan.md, sections 4 and 5.
"""What the dollar and everything else looked like on the day each alarm rang, and where IDEA-089's payoff went.

    python liq_alarm_days.py       # data/alarm_days.json, two lines in sandbox_log.jsonl

Description of recorded alarms, data to 2021-12-31. Tested on made-up data before its numbers were read."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import liq_inputs as li  # noqa: E402
import liq_rules as sq  # noqa: E402
import liq_scopes as sc  # noqa: E402
import sandbox_log  # noqa: E402

EXTREME = 6  # the three timely alarms must all be among the six most extreme of the 27
EVENTS = "official/events/us_macro/native"


def fed_decisions() -> pd.DatetimeIndex:
    """Days of the scheduled Fed decisions, from the signed-off event dates, to the end of the seen years."""
    from alpha_research.quant_data import research

    research.check_verified([EVENTS])
    d = pd.read_parquet(li.lake_root() / "clean" / EVENTS / "event=FOMC")
    d = d[d["scheduled"].astype(bool)]
    days = pd.DatetimeIndex(pd.to_datetime(d["date"])).sort_values()
    return days[days <= li.SEEN_END]


def to_nearest(days: pd.DatetimeIndex, dates: pd.DatetimeIndex) -> np.ndarray:
    """Sessions from each session to the nearest of ``dates``, before or after it."""
    at = np.unique(days.searchsorted(dates[(dates >= days[0]) & (dates <= days[-1])]))
    i = np.arange(len(days))
    k = np.clip(np.searchsorted(at, i), 1, len(at) - 1)
    return np.minimum(np.abs(at[k] - i), np.abs(i - at[k - 1]))


def kind(y2: float, yen: float, gold: float) -> str:
    """Rates: the two-year yield rose. Haven: it did not, and the yen or gold rose. Else only the dollar was wanted."""
    if y2 > 0:
        return "rates"
    return "haven" if yen > 0 or gold > 0 else "dollars only"


def apart(values: pd.Series, timely: pd.Series) -> dict:
    """Are all timely alarms among the most extreme on one side? The worst rank of the three from each side."""
    top = values.rank(ascending=False, method="max")[timely].max()
    low = values.rank(ascending=True, method="max")[timely].max()
    return {
        "from_the_top": int(top),
        "from_the_bottom": int(low),
        "tells": bool(min(top, low) <= EXTREME),
    }


def on_the_day(ctx) -> pd.DataFrame:
    """The numbers of the plan at every close, as a gate sees them."""
    days, win = ctx.bars.days, ctx.win
    ten = sc.before_alarms(ctx)
    y = li.described(["DGS2", "DGS10", "VIXCLS"], li.SEEN_END)
    seen = {c: sq.on_sessions(y[c].dropna(), days).shift(1) for c in y}
    import checks as ck

    value = (1 + ck.mix_daily(ctx).fillna(0.0)).cumprod()
    frame = pd.DataFrame(
        {
            "behind": value / value.rolling(sq.VOL, min_periods=1).max() - 1,
            **{k: ten[k] for k in ("dollar", "euro", "yen", "gold", "stocks")},
            "y2": seen["DGS2"].diff(sq.H),
            "y10": seen["DGS10"].diff(sq.H),
            "dollar_reading": ctx.pct["dollar"],
            "curve": ctx.one["vix_curve"],
            "credit": ctx.five["credit"],
            "fund_liquidity": ctx.five["fund_liquidity"],
            "calm": seen["VIXCLS"]
            .rolling(sq.VOL, min_periods=sq.VOL)
            .median()
            .shift(1),
        },
        index=days,
    ).loc[win]
    frame["fed"] = to_nearest(win, fed_decisions())
    return frame


def parts_089(comp: pd.Series, trips: list[dict], at: pd.DatetimeIndex) -> pd.DataFrame:
    """One row per round trip of IDEA-089, in shares of the four funds: minus the ten sessions after the alarm, the
    sessions between the tenth and the buy-back, trading at the next open, and three times the cost.
    """
    rows = []
    for t in trips:
        i, j = at.get_loc(pd.Timestamp(t["on"])), at.get_loc(pd.Timestamp(t["off"]))
        r = comp.reindex(at)
        ten = float((1 + r.iloc[i + 1 : i + 1 + sq.H]).prod() - 1)
        out = float((1 + r.iloc[i + 1 : j + 1]).prod() - 1)
        assert abs(-out - t["gross"]) < 2e-4, (t["on"], out, t["gross"])
        rows.append(
            {
                "on": str(at[i].date()),
                "sessions": j - i,
                "ten_sessions": -ten,
                "time_of_the_buy_back": ten - out,
                "next_open": t["gross_b"] - t["gross"],
                "cost": -t["cost_3x"],
                "paid": t["gross_b"] - t["cost_3x"],
            }
        )
    return pd.DataFrame(rows)


def build() -> dict:
    import checks as ck

    ctx = ck.build_context()
    frame = on_the_day(ctx)
    recorded = json.loads((HERE / "data" / "scopes.json").read_text())
    exits = recorded["rules"]["pair"]["exits"]
    rows = frame.loc[[pd.Timestamp(x["on"]) for x in exits]].reset_index(drop=True)
    rows.insert(0, "on", [x["on"] for x in exits])
    rows["alarm"] = [x["kind"] for x in exits]
    rows["known"] = [x["known"] for x in exits]
    rows["paid"] = [x["paid"]["whole"] for x in exits]
    rows["kind"] = [
        kind(a, b, c) for a, b, c in zip(rows["y2"], rows["yen"], rows["gold"])
    ]
    use = rows[(rows["alarm"] == "in time") | ~rows["known"]]
    timely = use["alarm"] == "in time"
    numbers = [c for c in frame]
    res = {
        "data_to": str(ctx.win[-1].date()),
        "alarms": json.loads(rows.to_json(orient="records")),
        "apart": {
            c: {
                **apart(use[c], timely),
                "timely": [float(v) for v in use.loc[timely, c]],
                "others_median": float(use.loc[~timely, c].median()),
                "others_quarter": float(use.loc[~timely, c].quantile(0.25)),
                "others_three_quarters": float(use.loc[~timely, c].quantile(0.75)),
            }
            for c in numbers
        },
        "kinds": {
            k: {
                "timely": int((use.loc[timely, "kind"] == k).sum()),
                "others": int((use.loc[~timely, "kind"] == k).sum()),
                "others_mean_paid": float(
                    use.loc[~timely & (use["kind"] == k), "paid"].mean()
                ),
            }
            for k in ("rates", "haven", "dollars only")
        },
    }
    sandbox_log.write(
        "nothing: the pair's recorded alarms",
        f"{len(numbers)} numbers and the kind of dollar rise at the close of each alarm",
        {
            "tell_apart": [c for c, v in res["apart"].items() if v["tells"]],
            "kinds": res["kinds"],
        },
    )
    old = json.loads(
        (
            HERE.parent / "2026-12-13_eda_stress_gate" / "data" / "looks_display.json"
        ).read_text()
    )
    comp = ctx.bars.ex[sq.FUNDS].mean(axis=1, skipna=False)
    p = parts_089(
        comp, [t for t in old["round_trips"] if not t["discovery"]], ctx.bars.days
    )
    lehman = p["on"].str.startswith("2008-09")
    keys = ["ten_sessions", "time_of_the_buy_back", "next_open", "cost", "paid"]
    early = p["sessions"] < sq.H
    res["idea_089"] = {
        "trips": json.loads(p.to_json(orient="records")),
        "mean": {k: float(p[k].mean()) for k in keys},
        "mean_without_2008_09": {k: float(p.loc[~lehman, k].mean()) for k in keys},
        "2008_09": {k: float(p.loc[lehman, k].sum()) for k in keys},
        "back_before_ten": {
            "n": int(early.sum()),
            "sum": float(p.loc[early, "time_of_the_buy_back"].sum()),
        },
        "back_after_ten": {
            "n": int((~early).sum()),
            "sum": float(p.loc[~early, "time_of_the_buy_back"].sum()),
        },
        "same_ten_sessions_on_other_days": old["after_gate_on"][
            "Equal weight of the four"
        ]["10"]["other_days"],
    }
    sandbox_log.write(
        "nothing: IDEA-089's 33 counted round trips",
        "the payoff cut into four parts",
        {k: round(100 * v, 3) for k, v in res["idea_089"]["mean"].items()},
    )
    (HERE / "data" / "alarm_days.json").write_text(json.dumps(res, indent=1) + "\n")
    return res


if __name__ == "__main__":
    build()
