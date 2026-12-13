# 2026-12-13: written by researcher drawdown-leaders on the plan committed in 07247ada, before any return was read.
"""Cut half, or buy VIX, at IDEA-089's alarm: a training-period sandbox (DX136). Rules and sizes: plan.md section 3 and 4.

    PYTHONPATH=. python knowledge/studies/2026-12-13_vix_hedge_sandbox/sandbox.py selftest   # made-up prices, known answers
    PYTHONPATH=. python knowledge/studies/2026-12-13_vix_hedge_sandbox/sandbox.py run        # results.json + sandbox_log.jsonl

Nothing after 2021-12-31 is read: every loader gets the training period's end as its clock, and ``build`` refuses a later
row. A payoff is in % of the basket (or the book's NAV) at the alarm, against doing nothing. Values made from Cboe's
settles may not be published: one alarm at a time they go to the git-ignored LOCAL folder; results.json holds averages.
Everything tried after the first results of 21:29 is in ``later_grid`` and ``diagnose`` and marked so in the log.
"""

from __future__ import annotations

import json
import sys
from dataclasses import asdict, dataclass, replace
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
from typing import Dict, List, Optional, Tuple

import candidate
import numpy as np
import pandas as pd
from candidate import FUNDS as BASKET
from candidate import gate_state

from knowledge.shared.eda.data import (
    cut,
    load_cash,
    load_etf_panel,
    load_fred,
    train_end,
)

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
LOCAL = ROOT / "data" / "event_studies" / HERE.name
CLOCK = train_end()
EVENT = pd.Timestamp(
    "2020-02-26"
)  # the alarm of the one real event that VIX products cover
VIX_FROM = pd.Timestamp("2011-01-04")  # VIXY's and VIXM's first row
# one way; the two VIX funds' are assumed, the others measured or the recorded run's
COST = {"VIXY": 10e-4, "VIXM": 20e-4, "book": 5e-4, "whole book": 5e-4}
COST.update({"basket": 2e-4, "SPY": 2e-4, "60/40": 2e-4})
TICK = 0.05  # VIX points a contract, one way
BOOK_RUN = "d8cba4eb"
# IDEA-089's labels of the alarms that sit on a date everyone knew (its panels.json, P4, kind "date"), given before any
# VIX product was read. Under its own wording, "a scheduled event inside the next month", 2011-07-29 belongs there too:
# the US debt ceiling was due on 2011-08-02. STRICT adds it.
DATED = [
    "2013-10-09",
    "2015-07-10",
    "2016-06-28",
    "2016-11-04",
    "2017-04-17",
    "2020-10-28",
]
STRICT = DATED + ["2011-07-29"]
AFTER_2021 = 7  # alarms from 2022 to 2025-09-30 in IDEA-089's saved list: the count only, no return was read


# ------------------------------------------------------------------------------------------------ the alarm
# gate_state (in candidate.py) and spells are IDEA-089's (2026-12-13_eda_stress_gate/checks.py, pull request 297, not
# merged when this was written); control() checks that they give the same 34 alarms and payoffs.
def spells(on: pd.Series) -> pd.DataFrame:
    """One row per alarm: positions of its first day and of the all clear."""
    flag = on.to_numpy().astype(int)
    start = np.flatnonzero(np.diff(np.r_[0, flag]) == 1)
    end = np.flatnonzero(np.diff(np.r_[flag, 0]) == -1) + 1
    assert (end < len(on)).all(), "an alarm is still on at the end of the data"
    return pd.DataFrame(
        {"i": start, "j": end, "on": on.index[start], "off": on.index[end]}
    )


# ------------------------------------------------------------------------------------------------ inputs
def vix_mix(vx: pd.DataFrame, days: pd.DatetimeIndex) -> SimpleNamespace:
    """The short-term VIX futures mix from settles: its return, its average price, and the two nearest contracts.

    ``vix_term.index_returns`` gives the return of a basket set the day before, so a change is never taken across two
    contracts. ``price`` is the average settle of the basket held after each close: its change is what the curve did,
    and what the return has on top of it is the roll."""
    from alpha_research.quant_data import vix_term

    vx = vx.assign(expiry=pd.to_datetime(vx["expiry_day"], unit="D"))
    wide = vx.pivot(index="reference_date", columns="expiry", values="settle")
    sessions = vix_term.cfe_sessions(wide.index[0], wide.index[-1])
    wide = wide.reindex(sessions)
    ret = vix_term.index_returns(wide, "short")
    front, second = (vix_term.nth_contract(wide, n) for n in (1, 2))
    # share of the first contract in the basket, as in index_returns
    expiries = wide.columns
    calendar = vix_term.cfe_sessions(
        wide.index[0] - pd.Timedelta(days=45), expiries[-1]
    )
    roll = calendar.searchsorted(expiries, side="left") - 1
    day = calendar.get_indexer(wide.index)
    k = np.searchsorted(roll, day, side="right")
    share = np.where(
        (k >= 1) & (k < len(roll)),
        (roll[np.minimum(k, len(roll) - 1)] - day)
        / (roll[np.minimum(k, len(roll) - 1)] - roll[np.maximum(k - 1, 0)]),
        np.nan,
    )
    first = np.array([wide.iat[r, min(c, len(expiries) - 1)] for r, c in enumerate(k)])
    then = np.array(
        [wide.iat[r, min(c + 1, len(expiries) - 1)] for r, c in enumerate(k)]
    )
    price = pd.Series(
        np.where(share == 1, first, share * first + (1 - share) * then), wide.index
    )
    level = (1 + ret.fillna(0)).cumprod()
    return SimpleNamespace(
        wide=wide,
        ret=(level.reindex(level.index.union(days)).ffill().reindex(days).pct_change()),
        price=price.reindex(price.index.union(days)).ffill().reindex(days),
        front=front.reindex(days),
        second=second.reindex(days),
        start=ret.first_valid_index(),
    )


def load_book(days: pd.DatetimeIndex) -> SimpleNamespace:
    """The recorded base book's net return over cash and the part its LQD, HYG, EMB and TIP weights earn (over cash)."""
    from alpha_research.quant_data.qconfig import QuantDataSettings

    lake = QuantDataSettings.from_env().data_lake_root
    stages = lake.parent / "data" / "backtest_runs" / BOOK_RUN / "stages"

    def read(*parts: str) -> pd.DataFrame:
        return cut(pd.read_parquet(stages.joinpath(*parts)), CLOCK)

    weight = read("05_portfolio", "effective_weights.parquet")
    close, open_ = read("01_data", "prices.parquet"), read("01_data", "opens.parquet")
    cash = read("01_data", "rf_daily.parquet")["rf"].reindex(weight.index)
    net = read("05_portfolio", "vectorized_returns.parquet")["net"]
    night = (open_ / close.shift(1) - 1).reindex(weight.index)[BASKET]
    day = (close / open_ - 1).reindex(weight.index)[BASKET]
    held = weight[BASKET].shift(1)
    part = held * night + weight[BASKET] * day - held.mul(cash, axis=0)
    return SimpleNamespace(
        ex=(net - cash).reindex(days),
        part=part.sum(axis=1, min_count=4).reindex(days),
        weight=weight[BASKET].sum(axis=1).reindex(days),
    )


def build() -> SimpleNamespace:
    from alpha_research.quant_data import research

    clock = str(CLOCK.date())
    panel = load_etf_panel(BASKET + ["SPY", "IEF"], clock=clock, start="2002-01-01")
    cal = panel["ret"]["SPY"].dropna().index
    ret = panel["ret"].reindex(cal)
    curve = load_fred(["VIXCLS", "VXVCLS"], on=cal, clock=clock, start="2002-01-01")
    first = max(ret["EMB"].first_valid_index(), curve.dropna().index[0])
    days = cal[cal >= first]
    cash = load_cash(cal, clock=clock)
    bars = research.load("vix_etp_bars", ["VIXY", "VIXM"], "2010-01-01", clock)
    etp = bars.pivot(index="reference_date", columns="id", values="ret_total")
    vixy = bars[bars["id"] == "VIXY"].set_index("reference_date")
    vx = research.load("vix_futures", ["VX1", "VX2", "VX3"], "2012-01-01", clock)
    cboe = research.load("vol_indices", ["VIX"], "2007-01-01", clock)
    cboe = cboe.set_index("reference_date")["close"]
    for frame in (ret, curve, etp, cboe, vx.set_index("reference_date")):
        assert frame.index.max() <= CLOCK, "a row after the training period"
    # row t of ``curve`` shows the close before t, so one row up each close stands on its own day. Cboe's file agrees.
    spot = curve["VIXCLS"].shift(-1).loc[days]
    both = pd.concat([spot, cboe.reindex(days)], axis=1).dropna()
    assert np.allclose(both.iloc[:, 0], both.iloc[:, 1]), "FRED and Cboe differ"
    mix = vix_mix(vx, days)
    hedge = {
        n: (etp[n].reindex(cal) - cash).loc[days].loc[VIX_FROM:] for n in etp.columns
    }
    hedge["futures"] = mix.ret.loc[mix.start :]
    on = gate_state(curve.loc[days])
    ctx = SimpleNamespace(
        days=days,
        ret=ret,
        cash=cash.loc[days],
        curve=curve.loc[days],
        basket=(ret[BASKET].sub(cash, axis=0)).mean(axis=1, skipna=False).loc[days],
        spy=(ret["SPY"] - cash).loc[days],
        hedge=hedge,
        vixy_day=(vixy["close"] / vixy["open"]).reindex(days),  # growth, open to close
        mix=mix,
        spot=spot,
        on=on,
        alarms=spells(on),
        book=load_book(days),
    )
    ctx.alarms = describe(ctx, ctx.alarms)
    ctx.holdings = {
        "basket": ctx.basket,
        "book": ctx.book.part,  # its four funds only; the sale is of their weight that day
        "whole book": ctx.book.ex,
        "SPY": ctx.spy,
        "60/40": sixty_forty(ctx, days[0]),
    }
    return ctx


def describe(ctx, alarms: pd.DataFrame) -> pd.DataFrame:
    """Kind of every alarm (plan section 3), from the basket and from SPY, never from a VIX product."""
    level = (1 + ctx.ret[BASKET].mean(axis=1).loc[ctx.days]).cumprod()
    spy = (1 + ctx.ret["SPY"].loc[ctx.days]).cumprod()
    swing = np.sqrt((ctx.ret["SPY"].loc[ctx.days] ** 2).rolling(10).mean() * 252) * 100
    rows = []
    for a in alarms.itertuples():
        path = growth(ctx.basket, a.i, a.j) - 1
        stock = growth(ctx.spy, a.i, a.j) - 1
        before = float(level.iloc[a.i] / level.iloc[max(0, a.i - 21) : a.i].max() - 1)
        low = min(0.0, float(path.min()))
        kind = "timely" if low <= -0.02 else ("late" if before <= -0.02 else "false")
        rows.append(
            {
                "on": a.on,
                "off": a.off,
                "i": a.i,
                "j": a.j,
                "sessions": a.j - a.i,
                "R": float(path[-1]),
                "low": low,
                "low_at": int(np.argmin(path)),
                "before": before,
                "kind": kind,
                "real": low <= -0.05,
                "event": a.on <= EVENT <= a.off,
                # what the last close before the trade showed
                "ratio": float((ctx.curve["VIXCLS"] / ctx.curve["VXVCLS"]).iloc[a.i]),
                "swing_over_vix": float(swing.iloc[a.i - 1] / ctx.spot.iloc[a.i - 1]),
                "spy": float(stock[-1]),
                "spy_low": min(0.0, float(stock.min())),
                "spy_before": float(
                    spy.iloc[a.i] / spy.iloc[max(0, a.i - 21) : a.i].max() - 1
                ),
                "vix_on": float(ctx.spot.iloc[a.i]),
                "vix_top": float(ctx.spot.iloc[a.i + 1 : a.j + 1].max()),
            }
        )
    return pd.DataFrame(rows)


# ------------------------------------------------------------------------------------------------ one variant
@dataclass(frozen=True)
class Variant:
    id: str
    keep: float = 1.0  # share of the basket kept at the alarm
    second: Optional[str] = None  # when the kept half goes too: "5", "1.10", "either"
    hedge: Optional[str] = None
    size: float = 0.0
    freed: bool = False  # the hedge takes all the money the sale frees, instead of size
    hold: Optional[int] = None  # sessions; None = until the all clear
    only: Optional[str] = None  # "cheap", "no date", "no date, strict", "moving"
    # sale and purchase wait for the visible ratio to get here
    wait: Optional[float] = None
    # "curve", "stop", or the number of calm closes that ends the hedge ("2")
    leave: Optional[str] = None


def growth(ret: pd.Series, i: int, j: int) -> np.ndarray:
    """Value of 1 bought at the close of day ``i``, at the closes of i..j."""
    return np.r_[1.0, np.cumprod(1 + ret.to_numpy()[i + 1 : j + 1])]


def second_step(ctx, v: Variant, a) -> int:
    """Position of the close at which the kept half is sold (the all clear if never)."""
    if v.second is None:
        return a.j
    ratio = (ctx.curve["VIXCLS"] / ctx.curve["VXVCLS"]).to_numpy()
    time = {"either": 5}.get(v.second) or (int(v.second) if "." not in v.second else 0)
    deep = {"either": 1.10}.get(v.second) or (
        float(v.second) if "." in v.second else np.inf
    )
    hits = [a.i + time] if time else []
    hits += [s for s in range(a.i, a.j) if ratio[s] >= deep][:1]
    return min([h for h in hits if h < a.j], default=a.j)


def hedge_cost(ctx, v: Variant, i: int, j: int, worth: np.ndarray) -> float:
    """One-way costs at purchase and sale, per unit of hedge bought; futures also pay for the daily roll."""
    if v.hedge != "futures":
        return COST[v.hedge] * (1 + worth[-1])
    side = TICK / ctx.mix.price.to_numpy()
    rolled = 2 * side[i + 1 : j + 1] * worth[1:] / 21
    return float(side[i] + side[j] * worth[-1] + rolled.sum())


def payoffs(ctx, v: Variant, unit: str = "basket", alarms=None) -> pd.DataFrame:
    """One row per alarm the variant can act on: what it adds to doing nothing, in % of the basket (or the NAV)."""
    funds = ctx.holdings[unit]
    rows = []
    for a in (ctx.alarms if alarms is None else alarms).itertuples():
        if v.hedge and a.on < ctx.hedge[v.hedge].index[0]:
            continue
        if np.isnan(funds.to_numpy()[a.i + 1 : a.j + 1]).any():
            continue
        n = a.j - a.i
        path = growth(funds, a.i, a.j)
        go = first_deep(ctx, v, a)  # the close of the sale and of the purchase
        if go is None:
            fund, sold = np.zeros(n + 1), 0.0
        else:
            g, s = go - a.i, second_step(ctx, v, a) - a.i
            held = v.keep * np.r_[path[: s + 1], np.full(n - s, path[s])]
            after = held + (1 - v.keep) * path[g] - path  # against holding everything
            fund = np.where(np.arange(n + 1) < g, 0.0, after)
            sold = (1 - v.keep) + (v.keep if s < n else 0.0)
        scale = float(ctx.book.weight.iloc[a.i]) if unit == "book" else 1.0
        cost = 2 * sold * scale * COST[unit]
        size = (1 - v.keep) * scale if v.freed else v.size
        worth, fee = np.ones(n + 1), 0.0
        b, out = hedge_window(ctx, v, a)
        if b is not None:
            run = growth(ctx.hedge[v.hedge].reindex(ctx.days), b, out)
            worth = np.r_[np.ones(b - a.i), run, np.full(a.j - out, run[-1])]
            fee = size * hedge_cost(ctx, v, b, out, run)
        gain = fund + size * (worth - 1)
        rows.append(
            {
                "on": a.on,
                "kind": a.kind,
                "real": a.real,
                "event": a.event,
                "R": path[-1] - 1,
                "low": min(0.0, path.min() - 1),
                "H": worth[-1] - 1 if b is not None else np.nan,
                "H_best": worth.max() - 1 if b is not None else np.nan,
                "H_worst_fall": float((worth / np.maximum.accumulate(worth) - 1).min())
                if b is not None
                else np.nan,
                "gross": gain[-1],
                "cost": cost + fee,
                "net": gain[-1] - cost - fee,
                "net_3x": gain[-1] - 3 * (cost + fee),
                "at_low": gain[int(np.argmin(path))],
                "gain": gain.tolist(),
            }
        )
    return pd.DataFrame(rows)


def first_deep(ctx, v: Variant, a) -> Optional[int]:
    """Position of the close at which the variant acts: the alarm's first, or the first with the ratio at ``wait``."""
    if v.wait is None:
        return a.i
    ratio = (ctx.curve["VIXCLS"] / ctx.curve["VXVCLS"]).to_numpy()
    return next((s for s in range(a.i, a.j) if ratio[s] >= v.wait), None)


def hedge_window(ctx, v: Variant, a) -> Tuple[Optional[int], int]:
    """Positions of the closes at which the hedge is bought (None = never) and sold."""
    day, b = str(a.on.date()), first_deep(ctx, v, a)
    if (
        not v.hedge
        or b is None
        or (v.only == "cheap" and not cheap(ctx, a.i))
        or (v.only == "no date" and day in DATED)
        or (v.only == "no date, strict" and day in STRICT)
        or (v.only == "moving" and a.swing_over_vix < 1)
    ):
        return None, a.j
    out = a.j if v.hold is None else min(b + v.hold, a.j)
    if v.leave == "curve":  # seen at the last two closes, sold at this one
        calm = (ctx.mix.front < ctx.mix.second).to_numpy()
        out = next((s for s in range(b + 2, a.j) if calm[s - 1] and calm[s - 2]), a.j)
    elif v.leave == "stop":  # down 10% from the purchase at one close, sold at the next
        worth = growth(ctx.hedge[v.hedge].reindex(ctx.days), b, a.j)
        out = next((b + k + 1 for k in range(len(worth) - 1) if worth[k] <= 0.90), a.j)
    elif (
        v.leave
    ):  # the all clear's own count, only shorter; row s shows the close before it
        calm, k = (ctx.curve["VIXCLS"] < ctx.curve["VXVCLS"]).to_numpy(), int(v.leave)
        out = next((s for s in range(b + k, a.j) if calm[s - k + 1 : s + 1].all()), a.j)
    return b, out


def cheap(ctx, i: int) -> bool:
    """The front future under the VIX at the last close known before the trade (the session before)."""
    return bool(ctx.mix.front.iloc[i - 1] < ctx.spot.iloc[i - 1])


# ------------------------------------------------------------------------------------------------ readings
def f(x, n: int = 5):
    return (
        None
        if x is None or pd.isna(x) or not np.isfinite(float(x))
        else round(float(x), n)
    )


def summary(p: pd.DataFrame) -> Dict:
    """Plan section 5: per alarm, by kind, and the insurance account."""
    ordinary, event = p[~p["event"]], p[p["event"]].iloc[0]
    by_year = p.groupby(p["on"].dt.year)["net"].sum()
    events = set(p.loc[p["real"], "on"].dt.year)
    first = 2011 if p["on"].min() < pd.Timestamp("2012-01-01") else 2013
    first = 2008 if p["on"].min() < pd.Timestamp("2009-01-01") else first
    years = [y for y in range(first, 2022) if y not in events]
    calm = float(sum(by_year.get(y, 0.0) for y in years) / len(years))
    paid = float(by_year.get(2020, 0.0))
    out = {
        "alarms": len(p),
        "mean": f(p["net"].mean()),
        "mean_without_event": f(ordinary["net"].mean()),
        "se_without_event": f(ordinary["net"].std() / np.sqrt(len(ordinary))),
        "median_without_event": f(ordinary["net"].median()),
        "wins_without_event": int((ordinary["net"] > 0).sum()),
        "losses_without_event": int((ordinary["net"] < 0).sum()),
        "mean_without_event_3x": f(ordinary["net_3x"].mean()),
        "event": f(event["net"]),
        "event_at_the_low": f(event["at_low"]),
        "share_of_event_loss_covered_at_the_low": f(event["at_low"] / -event["low"], 3),
        "ordinary_alarms_paid_by_the_event": f(
            event["net"] / -ordinary["net"].mean(), 1
        ),
        "worst": f(p["net"].min()),
        "worst_on": str(p.loc[p["net"].idxmin(), "on"].date()),
        "ordinary_year": f(calm),
        "ordinary_years": len(years),
        "paid_2020": f(paid),
        "years_to_break_even": f(-paid / calm, 1)
        if calm < 0 < paid and events == {2020}
        else None,
        "by_kind": {
            k: {
                "n": len(g),
                "mean": f(g["net"].mean()),
                "wins": int((g["net"] > 0).sum()),
            }
            for k, g in ordinary.groupby("kind")
        },
        "by_year": {int(y): f(x) for y, x in by_year.items()},
    }
    if p["H"].notna().any():
        out["hedge"] = {
            "bought": int(p["H"].notna().sum()),
            "mean_without_event": f(ordinary["H"].mean(), 4),
            "median_without_event": f(ordinary["H"].median(), 4),
            "wins_without_event": int((ordinary["H"] > 0).sum()),
            "worst": f(p["H"].min(), 4),
            "worst_on": str(p.loc[p["H"].idxmin(), "on"].date()),
            "worst_fall_inside": f(p["H_worst_fall"].min(), 4),
            "event": f(event["H"], 4),
            "event_best": f(event["H_best"], 4),
        }
    return out


# averages only: these keys of a futures variant hold one alarm or one year, so they stay in the LOCAL folder
ONE_ALARM = [
    "mean",
    "event",
    "event_at_the_low",
    "share_of_event_loss_covered_at_the_low",
    "worst",
    "paid_2020",
]
ONE_ALARM += ["by_kind", "by_year", "ordinary_alarms_paid_by_the_event"]


KEPT_LOCAL = "kept local (Cboe settles)"


def counts_only(row: Dict) -> Dict:
    """A futures row whose size was set by one alarm's payoff, without that size and without the averages at it: next to
    the averages at 2% they would give the payoff away. Counts, t and the half-sale's own average stay.
    """
    if row.get("size") == 0.02:
        return row
    hide = ("size", "hedge", "gap", "hedge_ordinary", "mean")
    return {
        k: counts_only(x) if isinstance(x, dict) else x
        for k, x in row.items()
        if k not in hide
    }


def public(v: Variant, s: Dict) -> Dict:
    """What results.json may hold of a variant."""
    s = {**{k: x for k, x in asdict(v).items() if k != "id"}, **s}
    if v.hedge == "futures":
        s = {k: x for k, x in s.items() if k not in ONE_ALARM}
        if "hedge" in s:
            keep = (
                "bought",
                "mean_without_event",
                "median_without_event",
                "wins_without_event",
            )
            s["hedge"] = {k: s["hedge"][k] for k in keep}
    return s


def curve_returns(
    ctx, base: pd.Series, p: pd.DataFrame, start: pd.Timestamp
) -> pd.Series:
    """``base`` (over cash, a day) with the variant on top at every alarm in ``p``; costs on the first day."""
    out = base.loc[start:].copy()
    at = {d: n for n, d in enumerate(ctx.days)}
    for row in p[p["on"] >= start].itertuples():
        i, n = at[row.on], len(row.gain) - 1
        value = growth(base, i, i + n) + np.array(row.gain)
        value[1:] -= row.cost
        out.loc[ctx.days[i + 1 : i + n + 1]] = value[1:] / value[:-1] - 1
    return out


def always_on(ctx, size: float, start: pd.Timestamp) -> pd.Series:
    """Basket plus VIXY at ``size`` every day, set back to size at each month end (run N)."""
    r, h = ctx.basket.loc[start:], ctx.hedge["VIXY"].loc[start:].fillna(0.0)
    out, held, prev = [], size, None
    for d in r.index:
        day = 0.0
        if prev is None or d.month != prev.month:
            day -= COST["VIXY"] * (abs(size - held) if prev is not None else size)
            held = size
        day += r[d] + held * h[d]
        held *= (1 + h[d]) / (1 + day)
        out.append(day)
        prev = d
    return pd.Series(out, r.index)


def deepest(total: pd.Series) -> float:
    level = np.r_[1.0, (1 + total).cumprod()]
    return float((level / np.maximum.accumulate(level) - 1).min())


def fall_dates(total: pd.Series) -> List[str]:
    """Top and bottom of the deepest fall."""
    level = (1 + total).cumprod()
    low = (level / level.cummax() - 1).idxmin()
    return [str(level.loc[:low].idxmax().date()), str(low.date())]


def path_stats(ex: pd.Series, cash: pd.Series) -> Dict:
    """Sharpe, deepest fall and Calmar, also at 10% volatility and at a 10% deepest fall (cash plus k times the excess)."""
    c = cash.reindex(ex.index)
    vol, mean = float(ex.std() * np.sqrt(252)), float(ex.mean() * 252)
    k = 0.10 / vol
    at_vol = deepest(c + k * ex)
    lo, hi = 0.0, 60.0
    for _ in range(60):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if -deepest(c + mid * ex) < 0.10 else (lo, mid)
    five = (1 + ex).rolling(5).apply(np.prod, raw=True) - 1
    return {
        "excess_a_year": f(mean),
        "vol": f(vol),
        "sharpe": f(mean / vol, 3),
        "deepest_fall": f(deepest(c + ex), 4),
        "deepest_fall_dates": fall_dates(c + ex),
        "calmar": f(mean / -deepest(c + ex), 3),
        "worst_5_days": f(five.min(), 4),
        "at_10_vol": {
            "k": f(k, 2),
            "excess": f(k * mean, 4),
            "fall": f(at_vol, 4),
            "calmar": f(k * mean / -at_vol, 3),
        },
        "at_10_fall": {"k": f(lo, 2), "excess": f(lo * mean, 4)},
    }


def slide(ctx, v: Variant, without_event: bool = True) -> Dict:
    """The variant's own holding windows moved along the calendar by every number of days: was the alarm a better time?

    ``without_event`` takes the alarm of February 2020 out, and its days out of the series.
    """
    r, at, length = ctx.hedge[v.hedge], [], []
    e = ctx.alarms[ctx.alarms["event"]].iloc[0]
    if without_event:
        r = r[(r.index <= e["on"]) | (r.index > e["off"])]
    for a in ctx.alarms[ctx.alarms["on"] >= r.index[0]].itertuples():
        b, out = hedge_window(ctx, v, a)
        if b is not None and not (without_event and a.event):
            at.append(r.index.get_loc(ctx.days[b]))
            length.append(out - b)
    at, length = np.array(at), np.array(length)
    log = np.log1p(r.fillna(0).to_numpy())
    total = np.r_[0.0, np.cumsum(np.r_[log, log])]
    n = len(log)

    def mean(shift: int) -> float:
        s = (at + shift) % n + 1
        return float(np.mean(np.exp(total[s + length] - total[s]) - 1))

    real, moved = mean(0), np.array([mean(k) for k in range(1, n)])
    return {
        "windows": len(at),
        "mean_H": f(real, 4),
        "mean_of_other_placements": f(moved.mean(), 4),
        "share_at_least_as_good": f((moved >= real).mean(), 3),
        "placements": n - 1,
        "all": [f(x, 4) for x in moved],
    }


def roll_account(ctx) -> Dict:
    """Return of the futures mix split into the move of its average price and the roll; alarm days against the rest."""
    log = np.log1p(ctx.mix.ret)
    move = np.log(ctx.mix.price).diff()
    roll = (log - move).loc[ctx.mix.start :]
    held = ctx.on.shift(1, fill_value=False).loc[ctx.mix.start :]
    front, second, spot = (
        x.loc[ctx.mix.start :] for x in (ctx.mix.front, ctx.mix.second, ctx.spot)
    )
    out: Dict = {}
    event = (held.index > EVENT) & (held.index <= pd.Timestamp("2020-05-01"))
    for name, mask in {
        "alarm_on": held,
        "alarm_on_without_event": held & ~event,
        "alarm_off": ~held,
    }.items():
        out[name] = {
            "days": int(mask.sum()),
            "roll_bp_a_day": f(roll[mask].mean() * 1e4, 1),
            "price_move_bp_a_day": f(move.loc[roll.index][mask].mean() * 1e4, 1),
            "return_bp_a_day": f(log.loc[roll.index][mask].mean() * 1e4, 1),
            "front_over_second": f((front > second)[mask].mean(), 3),
            "front_under_vix": f((front < spot)[mask].mean(), 3),
        }
    for k in ("price_move_bp_a_day", "return_bp_a_day"):
        del out["alarm_on"][
            k
        ]  # less the days without the event, these would be the event's own
    per = []
    for a in ctx.alarms[ctx.alarms["on"] >= ctx.mix.start].itertuples():
        w = slice(a.i + 1, a.j + 1)
        days = ctx.days[w]
        per.append(
            {
                "on": str(a.on.date()),
                "sessions": a.sessions,
                "roll": f(np.expm1(roll.reindex(days).sum()), 4),
                "price_move": f(np.expm1(move.reindex(days).sum()), 4),
                "H": f(np.expm1(log.reindex(days).sum()), 4),
                "inverted_days": f(
                    (ctx.mix.front > ctx.mix.second).reindex(days).mean(), 2
                ),
                "front_under_vix_at_trade": cheap(ctx, a.i),
            }
        )
    calm = [x for x in per if x["on"] != str(EVENT.date())]
    out["alarms"] = len(per)
    out["alarms_with_positive_roll_without_event"] = sum(x["roll"] > 0 for x in calm)
    out["mean_roll_without_event"] = f(np.mean([x["roll"] for x in calm]), 4)
    out["mean_price_move_without_event"] = f(
        np.mean([x["price_move"] for x in calm]), 4
    )
    out["event_roll"] = next(x["roll"] for x in per if x["on"] == str(EVENT.date()))
    out["local"] = per
    return out


def published_rule(ctx, lagged: bool = True) -> pd.DataFrame:
    """Simon and Campasano's long side, without the stock hedge, on data after their sample (run E1).

    Contract: the nearest with at least 10 sessions to expiry. Daily roll = (future - VIX) / sessions to expiry. In when
    it is under -0.10, out when it is over -0.05 or after 9 sessions. ``lagged``: decided on the close before the trade,
    because a settle is published after the session; the paper trades at the same close.
    """
    wide, days = ctx.mix.wide, ctx.mix.wide.index
    spot = ctx.spot.reindex(days)
    from alpha_research.quant_data.vix_term import cfe_sessions

    cal = cfe_sessions(days[0], wide.columns[-1])
    at, ends = cal.get_indexer(days), cal.searchsorted(wide.columns)

    def daily_roll(r: int, c: int) -> float:
        return (wide.iat[r, c] - spot.iat[r]) / (ends[c] - at[r])

    def nearest(r: int) -> int:
        return int(np.argmax(ends - at[r] >= 10))

    lag, rows, r = int(lagged), [], 1
    while r < len(days) - 1:
        c = nearest(r)
        if not daily_roll(r - lag, c) < -0.10:
            r += 1
            continue
        s = r + 1
        while s < min(r + 9, len(days) - 1) and not daily_roll(s - lag, c) > -0.05:
            s += 1
        buy, sell = wide.iat[r, c], wide.iat[s, c]
        rows.append(
            {
                "on": days[r],
                "off": days[s],
                "sessions": s - r,
                "H": sell / buy - 1,
                "dollars": (sell - buy - 2 * TICK) * 1000,
                "cost": TICK / buy * (1 + sell / buy),
            }
        )
        r = s + 1
    return pd.DataFrame(rows)


def weekly_2008(ctx) -> List[Dict]:
    """Side evidence: the alarms of 2008 to 2010 in pysystemtrade's VIX futures, Friday to Friday, one contract at a time."""
    from alpha_research.quant_data.pipelines.ingest_pysystemtrade import (
        load_pysystemtrade,
    )

    m = load_pysystemtrade("multiple", ["VIX"], daily=True)
    m = m[m["ts"] < VIX_FROM].assign(
        day=lambda x: pd.to_datetime(x["ts"]).dt.normalize()
    )
    w = m.set_index("day").resample("W-FRI").last()
    same = w["price_contract"] == w["price_contract"].shift(1)
    rolled = w["price_contract"] == w["forward_contract"].shift(1)
    base = w["price"].shift(1).where(same, w["forward"].shift(1).where(rolled))
    ret = w["price"] / base - 1
    fund = (1 + ctx.basket).groupby(pd.Grouper(freq="W-FRI")).prod() - 1
    spot = ctx.spot.resample("W-FRI").last()
    rows = []
    for a in ctx.alarms[ctx.alarms["on"] < VIX_FROM].itertuples():
        weeks = ret.index[
            (ret.index > a.on) & (ret.index <= a.off + pd.Timedelta(days=6))
        ]
        first, deep = weeks[0], first_deep(ctx, Variant("", wait=1.10), a)
        later = weeks[weeks >= ctx.days[deep]][1:] if deep is not None else []
        used = weeks[1:]  # bought at the first Friday close after the alarm
        rows.append(
            {
                "on": str(a.on.date()),
                "bought": str(first.date()),
                "sold": str(used[-1].date()) if len(used) else None,
                "weeks": len(used),
                "weeks_without_a_return": int(ret[used].isna().sum()),
                "H": f((1 + ret[used]).prod(skipna=False) - 1, 4)
                if len(used)
                else None,
                "H_best": f((1 + ret[used]).cumprod().max() - 1, 4)
                if len(used)
                else None,
                "basket_same_weeks": f((1 + fund.reindex(used)).prod() - 1, 4)
                if len(used)
                else None,
                "basket_low_same_weeks": f(
                    min(0.0, (1 + fund.reindex(used)).cumprod().min() - 1), 4
                )
                if len(used)
                else None,
                "vix_bought": f(spot.get(first), 1),
                "deep_on": str(ctx.days[deep].date()) if deep is not None else None,
                "H_deep": f((1 + ret[later]).prod(skipna=False) - 1, 4)
                if len(later)
                else None,
                "real": a.real,
            }
        )
    return rows


# ------------------------------------------------------------------------------------------------ why, in the data
def diagnose(ctx) -> Dict:
    """What VIXY did around each purchase, and what could be seen before it. After the first results (after_results)."""
    level = (1 + ctx.hedge["VIXY"].fillna(0)).cumprod().reindex(ctx.days).to_numpy()
    spot = ctx.spot.to_numpy()
    ratio = (ctx.curve["VIXCLS"] / ctx.curve["VXVCLS"]).to_numpy()
    rows, paths = [], {}
    for a in ctx.alarms[ctx.alarms["on"] >= VIX_FROM].itertuples():
        day = str(a.on.date())
        held = level[a.i : a.j + 1] / level[a.i]
        rows.append(
            {
                "on": day,
                "kind": a.kind,
                "dated": day in DATED,
                "first_day": f(
                    level[a.i - 2] / level[a.i - 3] - 1, 4
                ),  # the day of the first inverted close
                "waiting": f(
                    level[a.i] / level[a.i - 2] - 1, 4
                ),  # the two sessions the rule waits
                "H": f(held[-1] - 1, 4),
                "best": f(held.max() - 1, 4),
                "best_after": int(held.argmax()),
                "vix_top_was_before": bool(
                    spot[a.i - 10 : a.i + 1].max() >= spot[a.i + 1 : a.j + 1].max()
                ),
                "ratio": f(a.ratio, 3),
                "ratio_top": f(ratio[a.i : a.j].max(), 3),
                "swing_over_vix": f(a.swing_over_vix, 2),
                "R": f(a.R, 4),
                "low": f(a.low, 4),
                "spy_before": f(a.spy_before, 4),
                "spy_low": f(a.spy_low, 4),
            }
        )
        paths[day] = [f(x, 4) for x in level[a.i - 5 : a.i + 21] / level[a.i] - 1]
    table = pd.DataFrame(rows)
    ordinary = table[table["on"] != str(EVENT.date())]
    groups = {
        "ordinary": ordinary,
        "dated": ordinary[ordinary["dated"]],
        "not dated": ordinary[~ordinary["dated"]],
        "not dated, without 2011-07-29": ordinary[
            ~ordinary["dated"] & (ordinary["on"] != "2011-07-29")
        ],
        "ratio never reached 1.10": ordinary[ordinary["ratio_top"] < 1.10],
        "never 1.10, not dated": ordinary[
            (ordinary["ratio_top"] < 1.10) & ~ordinary["dated"]
        ],
        "ratio reached 1.10": ordinary[ordinary["ratio_top"] >= 1.10],
        "ratio reached 1.10, without 2011-07-29": ordinary[
            (ordinary["ratio_top"] >= 1.10) & (ordinary["on"] != "2011-07-29")
        ],
        "SPY fell 5% or more after": table[table["spy_low"] <= -0.05],
        "SPY fell less": table[table["spy_low"] > -0.05],
    }
    return {
        "alarms": rows,
        "paths_from_5_before_to_20_after": paths,
        "groups": {
            k: {
                "n": len(g),
                "wins": int((g["H"] > 0).sum()),
                **{
                    c: f(g[c].mean(), 4)
                    for c in ("first_day", "waiting", "H", "best", "swing_over_vix")
                },
                "se_H": f(g["H"].std() / np.sqrt(len(g)), 4),
            }
            for k, g in groups.items()
        },
        "vix_top_was_before_the_purchase": int(table["vix_top_was_before"].sum()),
        "correlation_of_H_with_the_basket": f(table["H"].corr(table["R"]), 2),
        "correlation_without_the_event": f(ordinary["H"].corr(ordinary["R"]), 2),
    }


def against_selling(ctx, wait: Optional[float] = None) -> Dict:
    """Is the hedge cheaper than selling half? Paired, alarm by alarm, on the ordinary alarms, at the size that pays the
    same as selling half in February 2020: at the all clear, and at the basket's low, where the deepest fall is made.
    """
    half = payoffs(ctx, Variant("A2", keep=0.5, wait=wait)).set_index("on")
    event = half[half["event"]].iloc[0]
    ordinary = half.index[(half.index >= VIX_FROM) & ~half["event"]]
    sets = {
        "all 23": ordinary,
        "without 2011-07-29": ordinary.drop(pd.Timestamp("2011-07-29")),
        "the 19 from 2013": ordinary[ordinary >= ctx.mix.start],
    }
    out: Dict = {}
    for n in ("VIXY", "VIXM", "futures"):
        one = payoffs(ctx, Variant(n, hedge=n, size=1.0, wait=wait)).set_index("on")
        paid = one[one["event"]].iloc[0]
        for yard, want, got in (
            ("2%", 0.02, 1.0),
            ("same payoff at the all clear", event["net"], paid["net"]),
            ("same payoff at the low", event["at_low"], paid["at_low"]),
        ):
            size = want / got
            row: Dict = {"size": f(size, 4)}
            for name, days in sets.items():
                if days[0] < one.index[0]:
                    continue
                gap = size * one.loc[days, "net"] - half.loc[days, "net"]
                row[name] = {
                    "hedge": f(size * one.loc[days, "net"].mean()),
                    "half": f(half.loc[days, "net"].mean()),
                    "gap": f(gap.mean()),
                    "t": f(gap.mean() / gap.std() * np.sqrt(len(gap)), 2),
                }
            out[f"{n}, {yard}"] = counts_only(row) if n == "futures" else row
    e, x = (
        payoffs(ctx, Variant(n, hedge=n, size=1.0)).set_index("on")["H"]
        for n in ("VIXY", "futures")
    )
    gap = (e - x).dropna()
    out["VIXY minus futures, one alarm"] = {
        "mean": f(gap.mean(), 4),
        "median_size": f(gap.abs().median(), 4),
        "over_5_points": int((gap.abs() > 0.05).sum()),
    }
    return out


def paired(gap: pd.Series) -> Dict:
    """Mean, t, number above zero, and the chance of such a mean if every sign were a coin flip."""
    flips = np.random.default_rng(0).choice([-1.0, 1.0], (20_000, len(gap)))
    return {
        "n": len(gap),
        "mean": f(gap.mean()),
        "t": f(gap.mean() / gap.std() * np.sqrt(len(gap)), 2),
        "above_zero": int((gap > 0).sum()),
        "p_sign_flip": f(
            ((flips * gap.to_numpy()).mean(axis=1) >= gap.mean()).mean(), 4
        ),
    }


def what_is_protected(ctx, weekly: List[Dict]) -> Dict:
    """The same alarm and the same two actions on other holdings: the VIX insures stocks, and the basket is bonds. The
    hedge's size gives what selling half gave at the holding's own low of March 2020. ``weekly`` adds the alarms of 2008
    to 2010 to the 14-year account of the hedge."""
    out: Dict = {}
    july = pd.Timestamp("2011-07-29")
    for unit in ctx.holdings:
        for wait in (None, 1.10):
            half = Variant("A2", keep=0.5, wait=wait)
            half = payoffs(ctx, half, unit).set_index("on")
            row: Dict = {
                "falls_of_5_percent_after_an_alarm": int((half["low"] <= -0.05).sum()),
                "half_all_34_a_year": f(half["net"].sum() / 14),
            }
            for name in ("VIXY", "futures"):
                one = Variant("C", hedge=name, size=1.0, wait=wait)
                one = payoffs(ctx, one, unit).set_index("on")
                event, paid = half[half["event"]].iloc[0], one[one["event"]].iloc[0]
                size = event["at_low"] / paid["at_low"]
                days = one.index[~one["event"]]
                gap = size * one.loc[days, "net"] - half.loc[days, "net"]
                got = {
                    "size": f(size, 4),
                    "half_ordinary": f(half.loc[days, "net"].mean()),
                    "hedge_ordinary": f(size * one.loc[days, "net"].mean()),
                    "cheaper_by": paired(gap),
                }
                got = counts_only(got) if name == "futures" else got
                if name == "VIXY":
                    got["without_2011_07"] = paired(gap.drop(july))
                    got["worst_half"] = f(half.loc[days, "net"].min())
                    got["worst_hedge"] = f(size * one.loc[days, "net"].min())
                    key = "H" if wait is None else "H_deep"
                    early = [r[key] - 2 * 25e-4 for r in weekly if r[key] is not None]
                    row["hedge_all_34_a_year"] = f(
                        size * (sum(early) + one["net"].sum()) / 14
                    )
                    row["event"] = {
                        "fall": f(event["low"]),
                        "half": f(event["net"]),
                        "half_at_the_low": f(event["at_low"]),
                        "hedge": f(size * paid["net"]),
                    }
                    deep = half.loc[one.index]
                    row["in_each_fall_of_5_percent"] = [
                        {
                            "on": str(d.date()),
                            "fall": f(r["low"], 4),
                            "half_at_the_low": f(r["at_low"], 4),
                            "hedge_at_the_low": f(size * one.loc[d, "at_low"], 4),
                        }
                        for d, r in deep[deep["low"] <= -0.05].iterrows()
                    ]
                row[name] = got
            out[unit if wait is None else f"{unit}, from 1.10"] = row
    return out


def later_test_of_the_gap(ctx, unit: str = "60/40", draws: int = 20_000) -> Dict:
    """Chance that 7 later ordinary alarms show the hedge cheaper than selling half at the 5% level, at the gap seen here
    and at half of it. Drawn from the 23 ordinary training alarms."""
    from scipy import stats

    half = payoffs(ctx, Variant("A2", keep=0.5), unit).set_index("on")
    one = payoffs(ctx, Variant("C", hedge="VIXY", size=1.0), unit).set_index("on")
    size = half[half["event"]].iloc[0]["at_low"] / one[one["event"]].iloc[0]["at_low"]
    days = one.index[~one["event"]]
    gap = (size * one.loc[days, "net"] - half.loc[days, "net"]).to_numpy()
    out = {}
    for name, part in {"as seen": 1.0, "half as large": 0.5}.items():
        x = gap - gap.mean() * (1 - part)
        x = np.random.default_rng(0).choice(x, (draws, AFTER_2021))
        score = x.mean(axis=1) / x.std(axis=1, ddof=1) * np.sqrt(AFTER_2021)
        out[name] = f((score > stats.t.ppf(0.95, AFTER_2021 - 1)).mean(), 3)
    return out


def fourteen_years(ctx, weekly: List[Dict]) -> Dict:
    """The whole account of 2008 to 2021, all 34 alarms and all three real events, in % of the basket a year. The hedge's
    first ten alarms are Friday closes of older futures (one source), the other 24 are VIXY.
    """
    years, out = 14, {}
    for name, v in {
        "sell half": Variant("A2", keep=0.5),
        "sell all": Variant("A1", keep=0),
    }.items():
        out[name] = f(payoffs(ctx, v)["net"].sum() / years)
    for name, key, wait in (
        ("2% VIX", "H", None),
        ("2% VIX from 1.10", "H_deep", 1.10),
    ):
        late = payoffs(ctx, Variant("C", hedge="VIXY", size=0.02, wait=wait))[
            "net"
        ].sum()
        early = [r[key] for r in weekly if r[key] is not None]
        fee = len(early) * 0.02 * 2 * 25e-4  # 0.05 points on a future at 20, each way
        out[name] = f((0.02 * sum(early) - fee + late) / years)
        out[f"{name}, bought before 2011"] = len(early)
    return out


def years_needed(ctx, v: Variant, weekly: Optional[List[Dict]] = None) -> Dict:
    """Years of data until a gain of the size seen here shows at the 5% level four times in five: (2.49 / Sharpe)^2, with
    the Sharpe of the yearly sums. From the sample's own average, so it flatters the variant.
    """
    p = payoffs(ctx, v)
    by = p.groupby(p["on"].dt.year)["net"].sum()
    if weekly is not None:
        key = "H" if v.wait is None else "H_deep"
        for r in weekly:
            if r[key] is not None:
                year = int(r["on"][:4])
                by[year] = by.get(year, 0.0) + v.size * (r[key] - 2 * 25e-4)
    x = by.reindex(
        range(2008 if weekly is not None or v.hedge is None else 2011, 2022),
        fill_value=0.0,
    )
    sharpe = float(x.mean() / x.std())
    return {
        "years": len(x),
        "mean_a_year": f(x.mean()),
        "sd": f(x.std()),
        "sharpe": f(sharpe, 2),
        "years_needed": f((2.487 / sharpe) ** 2, 0) if sharpe > 0 else None,
    }


def seven_more(net: np.ndarray, draws: int = 20_000) -> np.ndarray:
    """The 7 alarms after 2021 as if they were like the training ones: drawn with replacement. Uses no later number but
    the count of alarms."""
    return np.random.default_rng(0).choice(net, (draws, AFTER_2021))


def holdout_power(ctx, v: Variant, p: Optional[pd.DataFrame] = None) -> Dict:
    """Chance that 7 such alarms (the event is one of the 24) show a gain at the 5% level."""
    from scipy import stats

    net = (payoffs(ctx, v) if p is None else p)["net"].to_numpy()
    x = seven_more(net)
    t = x.mean(axis=1) / x.std(axis=1, ddof=1) * np.sqrt(AFTER_2021)
    return {
        "chance_of_a_significant_gain": f(
            (t > stats.t.ppf(0.95, AFTER_2021 - 1)).mean(), 3
        ),
        "chance_that_the_seven_hold_no_event": f((1 - 1 / len(net)) ** AFTER_2021, 2),
    }


# ------------------------------------------------------------------------------------------------ the bench's candidate
# Plan section 7, written after the results. In % of the book's NAV, from base_book_v1's prior Sharpe of 0.50 and its
# volatility target of 2.1%: a tenth of what it should earn in a year, and one ordinary month.
COST_CAP, WORST_CAP = 0.1 * 0.50 * 0.021, 0.021 / np.sqrt(12)
PICKED = Variant("C keep all, VIXY 1%, all clear", hedge="VIXY", size=0.01)


def three_lines(out: Dict, name: str) -> List[bool]:
    """Plan section 5's lines, on the four funds."""
    v, path = out["variants"][name], out["paths"][name]
    small = out["paths"]["held smaller, as half-selling"]
    return [
        v["mean_without_event"] >= out["variants"]["A2 half"]["mean_without_event"],
        v["ordinary_year"] >= 0 or (v["years_to_break_even"] or 0) >= 5,
        all(path[k] >= small[k] for k in ("deepest_fall", "calmar")),
    ]


def chosen(rows: Dict, cost_cap: float, worst_cap: float, lines: bool) -> List[str]:
    """Plan section 7: inside both limits (and past the three lines), the largest payoff in February 2020; all on a tie."""
    left = {
        k: r
        for k, r in rows.items()
        if -r["quiet_year"] <= cost_cap
        and -r["worst"] <= worst_cap
        and (all(r["lines"]) or not lines)
    }
    top = max((r["event"] for r in left.values()), default=None)
    return [k for k, r in left.items() if r["event"] == top]


def module_matches(ctx) -> Dict:
    """candidate.py against this study's own code, and its alarm against the stress gate the bench already has."""
    import importlib.util

    closes = load_fred(
        ["VIXCLS", "VXVCLS"], clock=str(CLOCK.date()), start="2002-01-01"
    )
    on = candidate.alarm(closes, ctx.days)
    path = ROOT / "knowledge/studies/2026-12-12_base_book_components/variants.py"
    spec = importlib.util.spec_from_file_location("g120_variants", path)
    g120 = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(g120)
    gate = g120.on_calendar(
        g120.stress_state(closes["VIXCLS"], closes["VXVCLS"]), ctx.days
    )
    shorter = [
        candidate.alarm(closes.loc[:d], ctx.days[: n + 1]).equals(on.iloc[: n + 1])
        for n, d in list(enumerate(ctx.days))[300::400]
    ]
    trades = candidate.hedge_trades(on, candidate.ACTIONS[candidate.PICK])
    kept = candidate.share_kept(
        on,
        ctx.curve["VIXCLS"] / ctx.curve["VXVCLS"],
        candidate.ACTIONS["two_steps"],
    ).to_numpy()
    two = Variant("A4", keep=0.5, second="1.10")
    rest = [
        int(np.r_[np.flatnonzero(kept[a.i : a.j] == 0) + a.i, a.j][0])
        == second_step(ctx, two, a)
        for a in ctx.alarms.itertuples()
    ]
    p, size = payoffs(ctx, PICKED, "book"), candidate.ACTIONS[candidate.PICK]["size"]
    cost = candidate.HEDGE_COST_BP["VIXY"] * 1e-4
    mine = []
    for day in p["on"]:
        t = trades.set_index("alarm_close").loc[day]
        worth = float(
            (1 + ctx.hedge["VIXY"].loc[day : t["clear_close"]].iloc[1:]).prod()
        )
        mine.append(size * (worth - 1) - size * cost * (1 + worth))
    return {
        "sessions": len(on),
        "sessions_with_the_alarm_on": int(on.sum()),
        "sessions_unlike_this_study": int((on != ctx.on).sum()),
        "sessions_unlike_the_g120_gate": int((on != gate.astype(bool)).sum()),
        "shorter_histories_equal": f"{sum(shorter)} of {len(shorter)}",
        "trade_days_equal": bool(
            (trades["alarm_close"].to_numpy() == ctx.alarms["on"].to_numpy()).all()
            and (trades["clear_close"].to_numpy() == ctx.alarms["off"].to_numpy()).all()
        ),
        "two_step_sales_equal": f"{sum(rest)} of {len(rest)}",
        "largest_payoff_difference": float(np.abs(np.array(mine) - p["net"]).max()),
    }


def at_the_open(ctx, v: Variant, later: int = 0) -> pd.DataFrame:
    """``payoffs`` of a VIXY-only variant at the bench's clock: bought and sold at the open of the session after the
    close that decides, or ``later`` more sessions on. In % of the book's NAV. ``total``: VIXY's return, cash included.
    """
    hedge, cash = ctx.hedge["VIXY"].reindex(ctx.days).to_numpy(), ctx.cash.to_numpy()
    day = ctx.vixy_day.to_numpy()
    rows = []
    for a in ctx.alarms[ctx.alarms["on"] >= VIX_FROM].itertuples():
        p, q = a.i + 1 + later, a.j + 1 + later  # bought and sold at these opens
        night = (1 + hedge[q] + cash[q]) / day[q]  # the last one, into the sale
        held = day[p] * np.r_[1.0, np.cumprod(1 + hedge[p + 1 : q])]
        worth = np.r_[np.ones(p - a.i), held, held[-1] * (night - cash[q])]
        path = growth(ctx.holdings["book"], a.i, a.j)
        gain, cost = v.size * (worth - 1), v.size * COST["VIXY"] * (1 + worth[-1])
        rows.append(
            {
                "on": a.on,
                "kind": a.kind,
                "real": a.real,
                "event": a.event,
                "low": min(0.0, path.min() - 1),
                "H": worth[-1] - 1,
                "H_best": worth.max() - 1,
                "H_worst_fall": float((worth / np.maximum.accumulate(worth) - 1).min()),
                "net": gain[-1] - cost,
                "net_3x": gain[-1] - 3 * cost,
                "at_low": gain[int(np.argmin(path))],
                "cost": cost,
                "gain": gain.tolist(),
                "total": day[p]
                * np.prod(1 + hedge[p + 1 : q] + cash[p + 1 : q])
                * night
                - 1,
            }
        )
    return pd.DataFrame(rows)


def limits(out: Dict) -> Tuple[Dict, Dict]:
    """Plan section 7's rule on the saved table: every VIXY or sale row of section 4, and the pick at other limits."""
    rows = {
        v.id: {
            "lines": three_lines(out, v.id),
            "quiet_year": out["book"][v.id]["ordinary_year"],
            "worst": out["book"][v.id]["worst"],
            "event": out["book"][v.id]["event"],
        }
        for v in grid()
        if v.hedge in (None, "VIXY")
    }
    other = {
        f"{'past the lines' if lines else 'limits only'}, {share:.0%} of a year, {months} months": chosen(
            rows, share * COST_CAP / 0.1, months * WORST_CAP, lines
        )
        for lines in (True, False)
        for share in (0.05, 0.1, 0.2, 0.5)
        for months in (0.5, 1, 2, 3)
    }
    pick = chosen(rows, COST_CAP, WORST_CAP, True)
    assert pick == [PICKED.id], pick
    rule = {"quiet_year": f(-COST_CAP), "worst": f(-WORST_CAP), "pick": pick}
    log(
        "candidate, rule of plan section 7",
        "limits on the saved table, no new return",
        f"{len(rows)} rows of plan section 4",
        json.dumps(rule),
        True,
    )
    log(
        "candidate, other limits",
        "the same table, no new return",
        f"{len(other)} pairs of limits",
        json.dumps(
            pd.Series([", ".join(x) or "none" for x in other.values()])
            .value_counts()
            .to_dict()
        ),
        True,
    )
    return rows, {**rule, "other_limits": other}


def bench_candidate(ctx) -> Dict:
    """The checks of plan section 7; also writes candidate_alarms.csv, the known answers for the bench."""
    out = {"module": module_matches(ctx), "clock": {}}
    assert out["module"]["largest_payoff_difference"] < 1e-12, out["module"]
    trades = {
        "close of the alarm": payoffs(ctx, PICKED, "book"),
        "next open": at_the_open(ctx, PICKED),
        "open after that": at_the_open(ctx, PICKED, 1),
    }
    alone = ctx.book.ex.loc[VIX_FROM:]
    out["book_to_2019"] = path_stats(alone.loc[:"2019-12-31"], ctx.cash)
    for name, p in trades.items():
        s, line = summary(p), curve_returns(ctx, ctx.book.ex, p, VIX_FROM)
        path = path_stats(line, ctx.cash)
        out["clock"][name] = {
            **public(PICKED, s),
            "path": path,
            "path_to_2019": path_stats(line.loc[:"2019-12-31"], ctx.cash),
        }
        if name == "close of the alarm":
            continue  # in the log already, as PICKED.id
        seen = ("mean_without_event", "event", "ordinary_year", "worst")
        log(
            f"candidate, traded at the {name}",
            "VIXY 1% of the book's NAV, to the all clear",
            f"{len(p)} alarms",
            json.dumps(
                {
                    **{k: s[k] for k in seen},
                    **{k: path[k] for k in ("sharpe", "deepest_fall")},
                }
            ),
            True,
        )
    p = trades["next open"].set_index("on")
    covered = ctx.alarms[ctx.alarms["on"] >= VIX_FROM]
    weight, event = ctx.book.weight.to_numpy()[covered["i"]], covered["event"]
    out["weight_of_the_four_funds"] = {
        "event": f(weight[event][0], 3),
        "others_mean": f(weight[~event].mean(), 3),
        "others_median": f(np.median(weight[~event]), 3),
    }
    wait = (p["H"] - trades["close of the alarm"].set_index("on")["H"])[~p["event"]]
    out["a_night_later"] = {
        **paired(wait),
        "mean_without_2011-07-29": f(wait.drop(pd.Timestamp("2011-07-29")).mean()),
    }
    quiet = seven_more(p.loc[~p["event"], "net"].to_numpy()).sum(axis=1)
    out["later_run"] = {
        **holdout_power(ctx, PICKED, p),
        "sum_without_an_event_median": f(np.median(quiet)),
        "sum_without_an_event_1_in_20": f(np.quantile(quiet, 0.05)),
        "chance_of_a_gain_without_an_event": f((quiet > 0).mean(), 3),
    }
    for name in ("weight_of_the_four_funds", "a_night_later", "later_run"):
        log(f"candidate, {name}", "", "24 alarms", json.dumps(out[name]), True)
    out["sessions_held"] = {
        "median": f(covered["sessions"].median(), 1),
        "longest": int(covered["sessions"].max()),
    }
    table = candidate.hedge_trades(ctx.on, candidate.ACTIONS[candidate.PICK])
    ratio = ctx.curve["VIXCLS"] / ctx.curve["VXVCLS"]
    kept = candidate.share_kept(ctx.on, ratio, candidate.ACTIONS["two_steps"])
    table["sessions_held"] = ctx.alarms["sessions"]
    table["two_steps_rest_close"] = [
        next(iter(kept.index[a.i : a.j][kept.iloc[a.i : a.j] == 0]), pd.NaT)
        for a in ctx.alarms.itertuples()
    ]
    table["vixy_open_to_open"] = table["alarm_close"].map(p["total"]).round(6)
    table["pick_net_of_nav"] = table["alarm_close"].map(p["net"]).round(8)
    table.drop(columns=["ticker", "size"]).to_csv(
        HERE / "candidate_alarms.csv", index=False, date_format="%Y-%m-%d"
    )
    return out


def one_line_an_entry(out: Dict) -> str:
    """JSON with every entry of a part on its own line, so a changed number shows as one changed line."""
    parts = []
    for name, part in out.items():
        head = json.dumps(name) + ": "
        if isinstance(part, dict) and any(isinstance(x, dict) for x in part.values()):
            rows = [f"{json.dumps(k)}: {json.dumps(x)}" for k, x in part.items()]
            parts.append(head + "{\n  " + ",\n  ".join(rows) + "\n }")
        elif isinstance(part, list):
            rows = [json.dumps(x) for x in part]
            parts.append(head + "[\n  " + ",\n  ".join(rows) + "\n ]")
        else:
            parts.append(head + json.dumps(part))
    return "{\n " + ",\n ".join(parts) + "\n}\n"


# ------------------------------------------------------------------------------------------------ the log
LOG = HERE / "sandbox_log.jsonl"


def log(
    run: str, changed: str, read: str, number: str, after_results: bool = False
) -> None:
    """One line per run. The same run with the same number again is the same line, so a re-run adds nothing."""
    past = [json.loads(x) for x in LOG.read_text().splitlines()] if LOG.exists() else []
    if any(x["run"] == run and x["number"] == number for x in past):
        return
    line = {
        "time": datetime.now().astimezone().isoformat(timespec="seconds"),
        "run": run,
        "changed": changed,
        "read": read,
        "number": number,
        "after_results": after_results,
    }
    with LOG.open("a", encoding="utf-8") as out:
        out.write(json.dumps(line, ensure_ascii=False) + "\n")


def grid() -> List[Variant]:
    """Plan section 4, A to I and E2."""
    out = [Variant("A1 full", keep=0), Variant("A2 half", keep=0.5)]
    out += [
        Variant(f"A3 two steps, {n} sessions", keep=0.5, second=n)
        for n in ("3", "5", "10")
    ]
    out += [
        Variant(f"A4 two steps, ratio {x}", keep=0.5, second=x)
        for x in ("1.05", "1.10", "1.15")
    ]
    out += [Variant("A5 two steps, either", keep=0.5, second="either")]
    holds = {"all clear": None, "5 sessions": 5, "10 sessions": 10}
    for tag, keep in (("B1 full", 0.0), ("B2 half", 0.5), ("C keep all", 1.0)):
        for size in (0.01, 0.02, 0.05):
            for name, hold in holds.items():
                out.append(
                    Variant(
                        f"{tag}, VIXY {size:.0%}, {name}",
                        keep=keep,
                        hedge="VIXY",
                        size=size,
                        hold=hold,
                    )
                )
    out += [
        Variant("B3 full, all freed into VIXY", keep=0, hedge="VIXY", freed=True),
        Variant("B3 half, all freed into VIXY", keep=0.5, hedge="VIXY", freed=True),
    ]
    for which in ("futures", "VIXM"):
        out += [
            Variant(
                f"I keep all, {which} 2%, {name}", hedge=which, size=0.02, hold=hold
            )
            for name, hold in holds.items()
        ]
    return out + [
        Variant(
            "E2 keep all, futures 2%, only under the VIX",
            hedge="futures",
            size=0.02,
            only="cheap",
        )
    ]


def later_grid() -> List[Variant]:
    """Tried after the first results, each for a cause seen in the alarms. Those with a hedge buy 2% of the basket."""
    c = {"hedge": "VIXY", "size": 0.02}
    lines = (1.05, 1.10, 1.15, 1.20)
    out = [
        Variant("L1 out when the futures curve is back to normal", leave="curve", **c),
        Variant("L2 out after a 10% loss", leave="stop", **c),
    ]
    out += [
        Variant(f"L3 VIXY once the ratio reaches {x:.2f}", wait=x, **c) for x in lines
    ]
    out += [
        Variant("L4 not on a known date", only="no date", **c),
        Variant("L4 not on a known date, strict", only="no date, strict", **c),
        Variant(
            "L5 only if SPY already swings as much as the VIX says", only="moving", **c
        ),
    ]
    out += [
        Variant(f"L7 out after {k} calm closes", leave=str(k), **c) for k in (1, 2, 3)
    ]
    out += [
        Variant(f"L8 sell half once the ratio reaches {x:.2f}", keep=0.5, wait=x)
        for x in lines
    ]
    out += [
        Variant(
            "L9 VIXM once the ratio reaches 1.10", hedge="VIXM", size=0.02, wait=1.10
        ),
        Variant(
            "L9 futures once the ratio reaches 1.10",
            hedge="futures",
            size=0.02,
            wait=1.10,
        ),
        Variant(
            "L10 VIXY from 1.10, out after 2 calm closes", wait=1.10, leave="2", **c
        ),
    ]
    return out


def control(ctx) -> Dict:
    """The alarms and the payoff of selling everything must be the ones IDEA-089 saved."""
    import subprocess

    name = "knowledge/studies/2026-12-13_eda_stress_gate/data/looks_display.json"
    if (ROOT / name).exists():
        saved = json.loads((ROOT / name).read_text())
    else:
        ref = "origin/claude/rf-etf-pairs-rv-G129-close-20261213"
        out = subprocess.run(
            ["git", "show", f"{ref}:{name}"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=True,
        )
        saved = json.loads(out.stdout)
    theirs = pd.DataFrame(saved["round_trips"])
    mine = ctx.alarms
    assert len(theirs) == len(mine)
    return {
        "alarms": len(mine),
        "dates_equal": bool(
            (pd.to_datetime(theirs["on"]).to_numpy() == mine["on"].to_numpy()).all()
            and (
                pd.to_datetime(theirs["off"]).to_numpy() == mine["off"].to_numpy()
            ).all()
        ),
        "largest_payoff_difference": float(
            np.abs(theirs["gross"].to_numpy() + mine["R"].to_numpy()).max()
        ),
        "largest_low_difference": float(
            np.abs(theirs["low"].to_numpy() - mine["low"].to_numpy()).max()
        ),
        "largest_book_difference": float(
            np.nanmax(
                np.abs(
                    theirs["book"].to_numpy()
                    - payoffs(ctx, Variant("x", keep=0), "book")
                    .set_index("on")["gross"]
                    .reindex(mine["on"])
                    .to_numpy()
                )
            )
        ),
    }


def sixty_forty(ctx, start: pd.Timestamp) -> pd.Series:
    """60% SPY, 40% IEF, reset at month ends, over cash, no costs."""
    r = ctx.ret[["SPY", "IEF"]].loc[start:]
    parts = []
    for _, g in r.groupby(r.index.to_period("M")):
        v = ((1 + g).cumprod() * [0.6, 0.4]).sum(axis=1)
        parts.append(v / v.shift(1).fillna(1.0) - 1)
    return pd.concat(parts) - ctx.cash.loc[start:]


def run() -> Dict:
    ctx = build()
    out: Dict = {
        "made": datetime.now().astimezone().isoformat(timespec="minutes"),
        "clock": str(CLOCK.date()),
        "control": control(ctx),
        "alarms": [
            {
                k: str(v.date())
                if isinstance(v, pd.Timestamp)
                else (f(v) if isinstance(v, float) else v)
                for k, v in row.items()
                if k not in "ij"
            }
            for row in ctx.alarms.to_dict("records")
        ],
        "variants": {},
        "book": {},
        "paths": {},
        "paths_to_2019": {},
        "book_paths": {},
    }
    print("control", json.dumps(out["control"]))
    local: Dict = {"variants": {}, "summaries": {}, "curves": {}, "book_curves": {}}
    cash = ctx.cash

    def keep_path(name: str, series: pd.Series) -> None:
        out["paths"][name] = path_stats(series, cash)
        out["paths_to_2019"][name] = path_stats(series.loc[:"2019-12-31"], cash)
        local["curves"][name] = {
            str(d.date()): round(float(x), 7) for d, x in series.items()
        }

    def keep_book(name: str, series: pd.Series) -> None:
        out["book_paths"][name] = path_stats(series, cash)
        local["book_curves"][name] = {
            str(d.date()): round(float(x), 7) for d, x in series.items()
        }

    def keep(v: Variant, after: bool, alarms: Optional[pd.DataFrame] = None) -> None:
        p = payoffs(ctx, v, alarms=alarms)
        if v.hedge is None:  # all 34 alarms, then the 24 that VIXY covers
            out["variants"][f"{v.id}, 34 alarms"] = public(v, summary(p))
            p = p[p["on"] >= VIX_FROM]
        s = summary(p)
        out["variants"][v.id], local["summaries"][v.id] = public(v, s), s
        day = p.assign(on=p["on"].dt.strftime("%Y-%m-%d")).drop(columns="gain")
        local["variants"][v.id] = json.loads(day.to_json(orient="records"))
        start = VIX_FROM if v.hedge != "futures" else ctx.mix.start
        keep_path(v.id, curve_returns(ctx, ctx.basket, p, start))
        b = payoffs(ctx, v, "book", alarms)
        b = b[b["on"] >= VIX_FROM]
        out["book"][v.id] = public(v, summary(b))
        keep_book(v.id, curve_returns(ctx, ctx.book.ex, b, start))
        log(
            v.id,
            ", ".join(
                f"{k} {x}"
                for k, x in asdict(v).items()
                if k != "id" and x not in (None, False, 0.0)
            ),
            f"{s['alarms']} alarms to 2021-12-31",
            f"mean net without 2020-02 {s['mean_without_event']:+.3%} of the basket, 2020-02 "
            + (KEPT_LOCAL if v.hedge == "futures" else f"{s['event']:+.2%}"),
            after,
        )

    for v in grid():
        keep(v, False)
    for v in later_grid():
        keep(v, True)
    early = describe(ctx, spells(gate_state(ctx.curve, entry=1)))
    keep(
        Variant("L6 in at the first inverted close", hedge="VIXY", size=0.02),
        True,
        early,
    )

    plain = ctx.basket.loc[VIX_FROM:]
    on = always_on(ctx, 0.02, VIX_FROM)
    keep_path("N VIXY 2% always", on)
    extra = (on - plain).groupby(on.index.year).sum()
    out["always_on_by_year"] = {int(y): f(x) for y, x in extra.items()}
    log(
        "N VIXY 2% always",
        "2% every day, reset monthly",
        "2011-01-04 to 2021-12-31",
        f"{extra.drop(2020).mean():+.2%} in an ordinary year, {extra[2020]:+.2%} in 2020",
    )
    half, five = {"keep": 0.5}, {"hedge": "VIXY", "size": 0.05}
    ways = {
        "half sold": Variant("A2", **half),
        "VIXY 5%": Variant("C", **five),
        "half sold from 1.10": Variant("A2", wait=1.10, **half),
        "VIXY 5% from 1.10": Variant("C", wait=1.10, **five),
    }
    for unit in ("60/40", "SPY", "whole book"):
        for tag, v in ways.items():
            if unit == "whole book" and v.hedge:
                continue  # the book with VIXY is in book_paths already
            p = payoffs(ctx, v, unit)
            p = p[p["on"] >= VIX_FROM]
            name = f"{unit}, {tag}"
            kept = keep_book if unit == "whole book" else keep_path
            kept(name, curve_returns(ctx, ctx.holdings[unit], p, VIX_FROM))
            s = summary(p)
            got = {
                k: s[k]
                for k in (
                    "mean_without_event",
                    "se_without_event",
                    "event",
                    "ordinary_year",
                    "worst",
                )
            }
            out.setdefault("other_holdings", {})[name] = got
            what = "the same alarm on another holding"
            log(name, what, "24 alarms", json.dumps(got), True)
    keep_path("basket", plain)
    keep_path("SPY", ctx.spy.loc[VIX_FROM:])
    keep_path("60/40", ctx.holdings["60/40"].loc[VIX_FROM:])
    keep_path("basket from 2012-12, as the futures", ctx.basket.loc[ctx.mix.start :])
    keep_book("book", ctx.book.ex.loc[VIX_FROM:])
    share = float(ctx.on.shift(1, fill_value=False).loc[VIX_FROM:].mean())
    out["share_of_days_with_the_alarm_on"] = f(share, 4)
    keep_path("held smaller, as half-selling", (1 - 0.5 * share) * plain)
    keep_path("held smaller, as full selling", (1 - share) * plain)

    c2 = Variant("C", hedge="VIXY", size=0.02)
    deep = Variant("L3", hedge="VIXY", size=0.02, wait=1.10)
    for v, name, flag in (
        (c2, "without_event", True),
        (c2, "with_event", False),
        (deep, "from 1.10, without_event", True),
        (deep, "from 1.10, with_event", False),
    ):
        got = slide(ctx, v, flag)
        local[f"slide, {name}"] = got.pop("all")
        out.setdefault("slide", {})[name] = got
        what = "VIXY over the same windows moved along the calendar"
        log(f"slide, {name}", what, "2011 to 2021", json.dumps(got), v is deep)
    roll = roll_account(ctx)
    local["roll"], local["event_roll"] = roll.pop("local"), roll.pop("event_roll")
    out["roll"] = roll
    log(
        "roll account",
        "futures mix return = average price move + roll",
        "2012-12 to 2021-12",
        f"roll {roll['alarm_on']['roll_bp_a_day']} bp a day with the alarm on, {roll['alarm_off']['roll_bp_a_day']} off",
    )
    out["published_rule"] = {}
    for name, lag in {
        "decided a day before": True,
        "same close, as the paper": False,
    }.items():
        e = published_rule(ctx, lag)
        n, calm = e["H"] - e["cost"], e["on"].dt.year != 2020
        got = {
            "trades": len(e),
            "mean_dollars": f(e["dollars"].mean(), 0),
            "mean_dollars_without_2020": f(e.loc[calm, "dollars"].mean(), 0),
            "trades_without_2020": int(calm.sum()),
            "mean_net": f(n.mean(), 4),
            "mean_net_without_2020": f(n[calm].mean(), 4),
            "se_without_2020": f(n[calm].std() / np.sqrt(calm.sum()), 4),
            "wins_without_2020": int((n[calm] > 0).sum()),
            "sessions": f(e["sessions"].mean(), 1),
        }
        out["published_rule"][name] = got
        days = {c: e[c].dt.strftime("%Y-%m-%d") for c in ("on", "off")}
        local[f"published_rule, {name}"] = json.loads(
            e.assign(net=n, **days).to_json(orient="records")
        )
        what = "Simon and Campasano long side, no stock hedge"
        log(f"E1 published rule, {name}", what, "2012-12 to 2021-12", json.dumps(got))
    out["weekly_2008_2010"] = weekly_2008(ctx)
    log(
        "2008 to 2010, Friday closes",
        "older VIX futures, one contract at a time",
        "10 alarms, 2008-01 to 2010-06",
        "; ".join(f"{r['on']} {r['H']}" for r in out["weekly_2008_2010"]),
    )
    out["later_test_of_the_gap_60_40"] = later_test_of_the_gap(ctx)
    log(
        "7 later alarms, VIXY against selling half of a 60/40",
        "ordinary training alarms drawn again",
        "23 alarms",
        json.dumps(out["later_test_of_the_gap_60_40"]),
        True,
    )
    out["fourteen_years"] = fourteen_years(ctx, out["weekly_2008_2010"])
    log(
        "2008 to 2021, all alarms",
        "the whole account a year",
        "34 alarms",
        json.dumps(out["fourteen_years"]),
        True,
    )
    out["diagnosis"] = diagnose(ctx)
    local["around_the_purchase"] = out["diagnosis"].pop(
        "paths_from_5_before_to_20_after"
    )
    for name, g in out["diagnosis"]["groups"].items():
        log(
            f"diagnosis, {name}",
            "VIXY around the purchase, by group",
            f"{g['n']} alarms",
            json.dumps(g),
            True,
        )
    out["against_selling_half"] = against_selling(ctx)
    deep_only = against_selling(ctx, 1.10)
    deep_only.pop("VIXY minus futures, one alarm")
    out["against_selling_half_from_1.10"] = deep_only
    for name, g in deep_only.items():
        what = f"against selling half from 1.10, {name}"
        log(what, "paired by alarm", "to 2021-12-31", json.dumps(g), True)
    out["what_is_protected"] = what_is_protected(ctx, out["weekly_2008_2010"])
    for name, g in out["what_is_protected"].items():
        what = "half sold, or VIXY with the same payoff at the low"
        log(f"protecting {name}", what, "to 2021-12-31", json.dumps(g), True)
    for name, g in out["against_selling_half"].items():
        log(
            f"against selling half, {name}",
            "paired by alarm",
            "to 2021-12-31",
            json.dumps(g),
            True,
        )
    pairs = {"C 2%": c2, "from 1.10, 2%": deep, "A2 half": Variant("A2", keep=0.5)}
    weekly = out["weekly_2008_2010"]
    out["years_needed"] = {
        "C 2%": years_needed(ctx, c2, weekly),
        "from 1.10, 2%": years_needed(ctx, deep, weekly),
        "A2 half": years_needed(ctx, pairs["A2 half"]),
        "half from 1.10": years_needed(ctx, Variant("L8", keep=0.5, wait=1.10)),
    }
    log(
        "years a test would need",
        "yearly sums, 2008 to 2021",
        "34 alarms",
        json.dumps(out["years_needed"]),
        True,
    )
    out["holdout_power"] = {k: holdout_power(ctx, v) for k, v in pairs.items()}
    log(
        "power of 7 later alarms",
        "training alarms drawn again",
        "24 alarms",
        json.dumps(out["holdout_power"]),
        True,
    )
    common = pd.concat(
        [ctx.hedge["VIXY"], ctx.hedge["futures"]], axis=1, keys=["e", "f"]
    ).dropna()
    out["vixy_against_futures"] = {
        "days": len(common),
        "correlation": f(common.corr().iloc[0, 1], 4),
    }
    out["candidate_rule"], out["candidate_limits"] = limits(out)
    out["candidate"] = bench_candidate(ctx)
    out["runs_logged"] = len(LOG.read_text().splitlines())
    LOCAL.mkdir(parents=True, exist_ok=True)
    (HERE / "results.json").write_text(one_line_an_entry(out))
    (LOCAL / "local.json").write_text(json.dumps(local))
    return out


# ------------------------------------------------------------------------------------------------ known answers
def selftest() -> None:
    """Made-up prices whose answers can be worked out by hand."""
    days = pd.bdate_range("2019-01-01", periods=60)
    curve = pd.DataFrame({"VIXCLS": 15.0, "VXVCLS": 20.0}, index=days)
    curve.iloc[10:16, 0] = 21.0  # six inverted closes, then calm
    curve.iloc[14, 0] = 23.0  # ratio 1.15 on one of them
    on = gate_state(curve)
    a = spells(on)
    assert len(a) == 1 and (a.i[0], a.j[0]) == (11, 20)
    basket, vixy = pd.Series(0.0, days), pd.Series(0.0, days)
    basket.iloc[12:21] = -0.01
    vixy.iloc[12:21] = 0.10
    vixy.iloc[18:21] = -0.20
    ctx = SimpleNamespace(
        days=days, basket=basket, curve=curve, hedge={"VIXY": vixy}, on=on
    )
    ctx.holdings = {"basket": basket}
    ctx.alarms = a.assign(kind="timely", real=True, event=True, swing_over_vix=0.5)
    down = 0.99**9

    def net(v: Variant) -> pd.Series:
        return payoffs(ctx, v).iloc[0]

    assert np.isclose(net(Variant("full", keep=0))["gross"], 1 - down)
    assert np.isclose(net(Variant("half", keep=0.5))["gross"], (1 - down) / 2)
    assert np.isclose(net(Variant("full", keep=0))["cost"], 4e-4)
    two = net(Variant("time", keep=0.5, second="5"))
    assert np.isclose(two["gross"], 0.5 + 0.5 * 0.99**5 - down) and np.isclose(
        two["cost"], 4e-4
    )
    deep = net(Variant("deep", keep=0.5, second="1.10"))
    assert np.isclose(
        deep["gross"], 0.5 + 0.5 * 0.99**3 - down
    )  # row 14 is three closes after row 11
    h = net(Variant("c", hedge="VIXY", size=0.02))
    assert np.isclose(h["H"], 1.1**6 * 0.8**3 - 1)
    assert np.isclose(h["H_worst_fall"], 0.8**3 - 1) and np.isclose(
        h["H_best"], 1.1**6 - 1
    )
    assert np.isnan(net(Variant("m", hedge="VIXY", size=0.02, only="moving"))["H"])
    deep_in = net(
        Variant("d", hedge="VIXY", size=0.02, wait=1.10)
    )  # three closes later
    assert np.isclose(deep_in["H"], 1.1**3 * 0.8**3 - 1)
    late_sale = net(Variant("w", keep=0, wait=1.10))
    assert np.isclose(late_sale["gross"], 0.99**3 - down)
    assert np.isclose(late_sale["cost"], 4e-4)
    assert net(Variant("n", keep=0, wait=1.50))["net"] == 0
    # calm from row 16 on: two calm closes are first seen at row 17, six rows after the purchase
    quick = net(Variant("q", hedge="VIXY", size=0.02, leave="2"))
    assert np.isclose(quick["H"], 1.1**6 - 1)
    ctx.hedge["down"] = pd.Series(-0.06, days)
    COST[
        "down"
    ] = 0.0  # 0.94, 0.8836: under 0.90 at the second close, sold at the third
    assert np.isclose(
        net(Variant("s", hedge="down", size=1.0, leave="stop"))["H"], 0.94**3 - 1
    )
    freed = net(Variant("f", keep=0.5, hedge="VIXY", freed=True))
    assert np.isclose(
        freed["net"], net(Variant("half", keep=0.5))["net"] + 25 * h["net"]
    )
    assert np.isclose(h["net"], 0.02 * h["H"] - 0.02 * 1e-3 * (2 + h["H"]))
    five = net(Variant("c5", hedge="VIXY", size=0.02, hold=5))
    assert np.isclose(five["H"], 1.1**5 - 1)
    both = net(Variant("b", keep=0, hedge="VIXY", size=0.02))
    assert np.isclose(both["net"], net(Variant("full", keep=0))["net"] + h["net"])
    flat = replace(Variant("x"), size=0.0)
    assert np.isclose(net(flat)["net"], 0)
    ctx.cash = pd.Series(0.0, days)
    path = curve_returns(ctx, basket, payoffs(ctx, Variant("full", keep=0)), days[0])
    assert np.isclose((1 + path).prod(), 1 - 4e-4)
    print("selftest ok")


if __name__ == "__main__":
    {"selftest": selftest, "run": run}[sys.argv[1]]()
