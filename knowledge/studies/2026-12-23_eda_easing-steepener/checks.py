"""IDEA-099 EDA: the card's own analyses (design §3a), one @eda_check per row of eda_plan.md §2.

2026-12-23, exploration agent idea099 (G279). Plan committed before any data (26f7d366). FRED only; Treasury yields from 1993
(1970-1992 are reserved, RES-001), the funds rate from 1954; nothing after 2021-12-31 is read (this card's holdout, DX136).

No return or slope change after a month-end with the state on is computed here by that state. Units: points of slope
(1.00 = what a DV01-neutral steepener earns when the curve steepens by one percentage point). Yields are dated by the day
they are about; the state alone uses the funds rate as it was known (one day later).
"""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd

from knowledge.shared.eda import explore_nb as nb
from knowledge.shared.eda.checks import Outcome, eda_check
from knowledge.shared.eda.data import load_fred, load_regimes
from knowledge.shared.eda.panels import beta_hac

HERE = Path(__file__).resolve().parent
END = "2021-12-31"
START = "1993-01-01"
LOOKBACK, TRIGGER = 126, 0.75
RECORDED_STEEPENING = (
    1.35  # IDEA-097: mean 3m10y change in the 12 months after seven first cuts
)
REGIMES = ["hiking_cycle", "curve_inverted", "high_inflation", "zero_rates"]
CYCLES = {  # first cut, last cut (public record; each checked against DFF below)
    "1995-96": ("1995-07-06", "1996-01-31"),
    "1998": ("1998-09-29", "1998-11-17"),
    "2001-03": ("2001-01-03", "2003-06-25"),
    "2007-08": ("2007-09-18", "2008-12-16"),
    "2019-20": ("2019-07-31", "2020-03-15"),
}


def _f(x, k=3):
    return None if x is None or not np.isfinite(x) else round(float(x), k)


def par_duration(n, y):
    """Modified duration of an n-year par bond at yield y (percent), semi-annual coupons."""
    y = pd.Series(y).astype(float) / 100.0
    d = (1.0 - (1.0 + y / 2.0) ** (-2.0 * n)) / y
    return d.where(y.abs() > 1e-6, float(n))


def bill_bond_yield(d):
    """Discount rate of a 91-day bill (percent, 360 days) as a yield on the money paid (percent, 365 days)."""
    return 100.0 * 365.0 * (d / 100.0) / (360.0 - 91.0 * (d / 100.0))


def funds_365(f):
    """The overnight rate rolled for 91 days, on the bill yield's basis (percent, 365 days)."""
    return ((1.0 + f / 36000.0) ** 91 - 1.0) * 36500.0 / 91.0


def month_end(s):
    return s.groupby(s.index.to_period("M")).last()


def easing_state(
    dff_known: pd.Series, days: pd.DatetimeIndex, trigger=TRIGGER, smooth=1
):
    """The card's state on every day: funds rate LOOKBACK sessions earlier minus today, and whether it is above trigger."""
    f = dff_known.reindex(days.union(dff_known.index)).ffill().reindex(days)
    f = f.rolling(smooth).mean() if smooth > 1 else f
    eased = f.shift(LOOKBACK) - f
    # the threshold is compared at the precision of the data (FRED prints two decimals)
    on = (eased.round(6) > trigger).astype(float).where(eased.notna())
    return eased, on


def spells(on_me: pd.Series) -> list:
    """Runs of month-ends with the state on: [(first, last)]."""
    out, start, prev = [], None, None
    for p, v in on_me.items():
        if v == 1 and start is None:
            start = p
        if v != 1 and start is not None:
            out.append((start, prev))
            start = None
        prev = p
    if start is not None:
        out.append((start, prev))
    return out


def build_context(clock=END):
    clock = min(pd.Timestamp(clock or END), pd.Timestamp(END))
    end = str(clock.date())
    raw = {s: nb.fred(s, START, end) for s in ("DTB3", "DGS2", "DGS10")}
    days = (
        raw["DGS10"]
        .index.intersection(raw["DTB3"].index)
        .intersection(raw["DGS2"].index)
    )
    known = load_fred(["DFF"], start="1954-07-01", clock=clock)["DFF"].dropna()
    dff = known.copy()  # known one day later: moved back to the day it is about
    dff.index = dff.index - pd.Timedelta(days=1)
    funds = dff.reindex(days)
    y = pd.DataFrame(
        {
            "f": funds,
            "y3": bill_bond_yield(raw["DTB3"]).reindex(days),
            "y2": raw["DGS2"].reindex(days),
            "y10": raw["DGS10"].reindex(days),
        }
    ).dropna()
    days = y.index
    y["f365"] = funds_365(y["f"])
    y["slope"] = y["y10"] - y["y3"]
    y["slope2"] = y["y10"] - y["y2"]
    dur = pd.DataFrame(
        {
            "D3": 0.25 / (1.0 + 0.25 * y["y3"] / 100.0),
            "D2": par_duration(2, y["y2"]),
            "D10": par_duration(10, y["y10"]),
        }
    )
    dt = pd.Series(days, index=days).diff().dt.days / 365.0
    # one unit of DV01: income over funding divided by duration, minus the change in yield (points)
    leg = {}
    for a, d in (("y3", "D3"), ("y2", "D2"), ("y10", "D10")):
        leg[a] = (y[a] - y["f365"]).shift(1) * dt / dur[d].shift(1) - y[a].diff()
    pnl = pd.DataFrame(
        {
            "steep3": leg["y3"] - leg["y10"],
            "steep2": leg["y2"] - leg["y10"],
            "short10": -leg["y10"],
            "leg3": leg["y3"],
        }
    ).dropna()
    # what a year of holding pays if nothing moves (points of slope), funds rate as a five-session mean
    f5 = funds_365(y["f"].rolling(5).mean())
    carry = pd.DataFrame(
        {
            "short_leg": (y["y3"] - f5) / dur["D3"],
            "long_leg": -(y["y10"] - f5) / dur["D10"],
        }
    )
    carry["total"] = carry["short_leg"] + carry["long_leg"]
    carry["total_daily_funds"] = (y["y3"] - y["f365"]) / dur["D3"] - (
        y["y10"] - y["f365"]
    ) / dur["D10"]
    eased, on = easing_state(known, days)
    long_days = pd.bdate_range(
        "1954-07-06", end
    )  # weekdays: Treasury dates before 1993 are not opened
    eased_long, on_long = easing_state(known, long_days)
    cpi = nb.fred("CPIAUCSL", "1993-01-01", end)
    # 1992 values only as the base of the first twelve-month rates
    cpi_all = load_fred(["CPIAUCSL"], start="1992-01-01", clock=clock)[
        "CPIAUCSL"
    ].dropna()
    reg = load_regimes(REGIMES, start=START, clock=clock).reindex(days).ffill()
    baa = nb.fred("BAA10Y", START, end)
    m = y.groupby(y.index.to_period("M")).last()
    m5 = y.rolling(5).mean().groupby(y.index.to_period("M")).last()
    return SimpleNamespace(
        clock=clock, days=days, y=y, dur=dur, pnl=pnl, carry=carry, known=known, dff=dff,
        eased=eased, on=on, on_me=month_end(on), eased_me=month_end(eased),
        long_days=long_days, eased_long=eased_long, on_long=on_long, on_long_me=month_end(on_long),
        cpi=cpi, cpi_known=cpi_all, reg=reg, baa=baa, m=m, m5=m5, dm=m.diff().dropna(), dm5=m5.diff().dropna(),
        pm=pnl.groupby(pnl.index.to_period("M")).sum(),
    )  # fmt: skip


def cpi_yoy(ctx) -> pd.Series:
    """CPI over 12 months by the month it is about (1994 on), from published values."""
    c = ctx.cpi.copy()
    c.index = c.index.to_period("M")
    return (100 * (c / c.shift(12) - 1)).dropna()


def cut_months(ctx) -> pd.PeriodIndex:
    """Months in which the funds rate (last five sessions) fell by 0.20 points or more."""
    return ctx.dm5.index[ctx.dm5["f"] <= -0.20]


def turning_points(ctx, k=2) -> pd.DataFrame:
    """Per cycle: the slope's low and high (hindsight), and where the slope stood when the state became known.

    ``k``: decimals of the slopes and their changes; sums over cycles are taken at 6, or they round twice.
    """
    s = ctx.y["slope"].rolling(5).mean()
    rows = []
    for name, (first, last) in CYCLES.items():
        a, b = pd.Timestamp(first), pd.Timestamp(last)
        lo_win = s.loc[a - pd.DateOffset(months=12) : a + pd.DateOffset(months=3)]
        lo = lo_win.idxmin()
        hi_win = s.loc[max(a, lo) : min(b + pd.DateOffset(months=12), ctx.clock)]
        hi = hi_win.idxmax()
        me = ctx.on_me.loc[
            a.to_period("M") : (b + pd.DateOffset(months=12)).to_period("M")
        ]
        known = me.index[me == 1]
        day = (
            ctx.days[ctx.days.to_period("M") == known[0]][-1] if len(known) else pd.NaT
        )
        l5 = ctx.y[["y3", "y10"]].rolling(5).mean()
        row = {
            "cycle": name, "first_cut": a.date(), "last_cut": b.date(), "low": lo.date(), "high": hi.date(),
            "slope_low": _f(s[lo], k), "slope_first_cut": _f(s[s.index <= a].iloc[-1], k), "slope_high": _f(s[hi], k),
            "rise": _f(s[hi] - s[lo], k),
            "short_leg": _f(-(l5["y3"][hi] - l5["y3"][lo]), k), "long_leg": _f(l5["y10"][hi] - l5["y10"][lo], k),
            "known": None if pd.isna(day) else day.date(),
        }  # fmt: skip
        if not pd.isna(day):
            row["slope_known"] = _f(s[day], k)
            row["done_when_known"] = _f((s[day] - s[lo]) / (s[hi] - s[lo]), 2)
            row["done_before_first_cut"] = _f(
                (s[s.index <= a].iloc[-1] - s[lo]) / (s[hi] - s[lo]), 2
            )
            row["months_first_cut_to_known"] = _f((day - a).days / 30.44, 1)
            row["funds_fall_when_known"] = _f(ctx.eased[day], 2)
        rows.append(row)
    return pd.DataFrame(rows).set_index("cycle")


def quarters(ctx) -> pd.DataFrame:
    """Calendar quarters: the bill bought at the last quote before the quarter against overnight money during it."""
    rows = []
    d = ctx.dff
    for q in pd.period_range("1993Q2", pd.Timestamp(END).to_period("Q"), freq="Q"):
        before = ctx.y.loc[: q.start_time - pd.Timedelta(days=1)].iloc[-1]
        inside = d.loc[q.start_time : q.end_time]
        n = len(inside)
        cost = (np.prod(1 + inside / 36000.0) - 1) * 36500.0 / n
        f0 = d.loc[: q.start_time - pd.Timedelta(days=1)].iloc[-5:].mean()
        f1 = inside.iloc[-5:].mean()
        rows.append(
            {
                "q": str(q),
                "bill": before["y3"],
                "overnight": cost,
                "gain": before["y3"] - cost,
                "dff": f1 - f0,
            }
        )
    return pd.DataFrame(rows).set_index("q")


# ----------------------------------------------------------------------------------------------------------- the chain
@eda_check(
    link="who",
    implication="the 3-month rate moves with the policy rate, the 10-year much less",
    refuted_if="the 10-year's slope coefficient on the funds rate is at least the 3-month's",
)
def front_follows_policy(ctx):
    d = ctx.dm5
    out = {}
    for c in ("y3", "y2", "y10"):
        b = beta_hac(d[c], d["f"])
        out[c] = {
            "beta": _f(b["beta"], 2),
            "se": _f(b["se"], 2),
            "r2": _f(b["r2"], 2),
            "n": b["n"],
        }
    ok = out["y3"]["beta"] > out["y10"]["beta"]
    return Outcome(
        "holds" if ok else "refuted", out, "monthly changes, five-session means"
    )


@eda_check(
    link="pressure",
    implication="in quarters when the Fed cut, the bill bought at the start yielded more than overnight money cost",
    refuted_if="the median in cut quarters is zero or less",
)
def bill_prices_too_few_cuts(ctx):
    q = quarters(ctx)
    cut, quiet, hike = (
        q[q["dff"] <= -0.20],
        q[q["dff"].abs() < 0.10],
        q[q["dff"] >= 0.20],
    )
    fit = beta_hac(q["gain"], -q["dff"])
    num = {
        n: {"n": len(x), "median": _f(x["gain"].median()), "mean": _f(x["gain"].mean()), "share_positive": _f((x["gain"] > 0).mean(), 2)}
        for n, x in (("cut", cut), ("quiet", quiet), ("hike", hike), ("all", q))
    }  # fmt: skip
    num["per_point_of_cut"] = _f(fit["beta"], 2)
    num["break_even_cut"] = _f(-fit["alpha"] / fit["beta"], 2)
    num["cut_quarters"] = {
        i: [_f(r["dff"], 2), _f(r["gain"], 2)] for i, r in cut.iterrows()
    }
    ok = cut["gain"].median() > 0
    return Outcome(
        "holds" if ok else "refuted",
        num,
        "same-quarter fact, sorted by what the Fed did in the quarter",
    )


@eda_check(
    link="trace",
    implication="the 0.75-point rule switches on in the easing cycles",
    refuted_if="the state is on in 3 or fewer of the 5 cycles since 1993",
)
def state_sees_the_cycles(ctx):
    num = {}
    for trig in (0.50, 0.75, 1.00):
        for smooth in (1, 5):
            _, on = easing_state(ctx.known, ctx.days, trig, smooth)
            me = month_end(on)
            res = {}
            for name, (a, b) in CYCLES.items():
                w = me.loc[pd.Period(a, "M") : pd.Period(b, "M") + 12]
                hit = w.index[w == 1]
                res[name] = None if not len(hit) else [str(hit[0]), int(len(hit))]
            num[
                f"trigger {trig:.2f}, {'daily' if smooth == 1 else 'five-session'} funds rate"
            ] = res
    base = num["trigger 0.75, daily funds rate"]
    seen = sum(v is not None for v in base.values())
    num["seen"] = seen
    num["months_on"] = int((ctx.on_me == 1).sum())
    return Outcome(
        "holds" if seen > 3 else "refuted",
        num,
        "first month-end on, number of month-ends on",
    )


@eda_check(
    link="trace",
    implication="at least half of the low-to-high steepening is still ahead when the state is known",
    refuted_if="more than half was done in most of the cycles the state saw",
)
def steepening_left_when_known(ctx):
    t = turning_points(ctx)
    seen = t.dropna(subset=["done_when_known"])
    late = int((seen["done_when_known"] > 0.5).sum())
    num = {
        "table": t.astype(object).where(t.notna(), None).astype(str).to_dict("index"),
        "seen": len(seen),
        "more_than_half_done": late,
    }
    return Outcome(
        "refuted" if late * 2 > len(seen) else "holds",
        num,
        "low and high are picked with hindsight: what is left is a ceiling",
    )


@eda_check(
    link="returns",
    implication="the steepening is the short rate falling, not the 10-year rising",
    refuted_if="the 10-year's rise is the larger part in 3 or more of the 5 cycles",
)
def short_leg_does_it(ctx):
    t = turning_points(ctx)
    share = t["short_leg"] / t["rise"]
    n = int((t["long_leg"] > t["short_leg"]).sum())
    return Outcome(
        "refuted" if n >= 3 else "holds",
        {"short_leg_share": share.round(2).to_dict(), "long_leg_larger": n},
    )


@eda_check(
    link="returns",
    implication="holding costs less than the steepening usually brings",
    refuted_if="the median cost over the month-ends with the state on is above 1.35 points a year",
)
def cost_below_the_steepening(ctx):
    c = ctx.carry.groupby(ctx.carry.index.to_period("M")).last()
    on = ctx.on_me.reindex(c.index) == 1
    med = c.median()
    num = {
        "state_on_median": c[on].median().round(2).to_dict(),
        "state_on_mean": c[on].mean().round(2).to_dict(),
        "all_months_median": med.round(2).to_dict(),
        "n_on": int(on.sum()),
        "at_first_known": {
            str(a): c.loc[a].round(2).to_dict() for a, _ in spells(ctx.on_me)
        },
        "recorded_steepening": RECORDED_STEEPENING,
    }
    cost = -num["state_on_median"]["total"]
    return Outcome(
        "refuted" if cost > RECORDED_STEEPENING else "holds",
        num,
        "negative = cost, points of slope a year, known on the day; roll-down left out",
    )


# --------------------------------------------------------------------------------------------------- failure conditions
@eda_check(
    link="failure:zero_rates",
    implication="at the zero bound the slope moves with the 10-year only",
    refuted_if="the 3-month rate explains no less of the slope's changes inside zero_rates than outside",
)
def zero_bound_pins_front(ctx):
    z = month_end(ctx.reg["zero_rates"]).reindex(ctx.dm.index) == 1
    num = {}
    for n, k in (("inside", z), ("outside", ~z)):
        d = ctx.dm[k]
        num[n] = {
            "r2_3m": _f(d["slope"].corr(d["y3"]) ** 2, 2), "r2_10y": _f(d["slope"].corr(d["y10"]) ** 2, 2), "n": int(len(d)),
        }  # fmt: skip
    return Outcome(
        "holds" if num["inside"]["r2_3m"] < num["outside"]["r2_3m"] else "refuted", num
    )


@eda_check(
    link="failure:flight_to_quality",
    implication="the steepener is partly a short position in bonds",
    refuted_if="beta on the 10-year above -0.2 and bull flattening in fewer than 10% of cut months",
)
def long_end_rallies_more(ctx):
    p = ctx.pm.iloc[1:]
    z = p / p.std()
    b = beta_hac(z["steep3"], -z["short10"])
    d = ctx.dm.loc[ctx.dm.index.isin(cut_months(ctx))]
    flat = d[(d["y10"] < 0) & (d["y10"] < d["y3"])]
    num = {
        "beta_on_10y_equal_vol": _f(b["beta"], 2), "se": _f(b["se"], 2), "n_months": b["n"],
        "cut_months": len(d), "bull_flattening": len(flat), "share": _f(len(flat) / len(d), 2),
        "which": [str(i) for i in flat.index],
        "all_months_flattening_by_10y": _f(((ctx.dm["y10"] < 0) & (ctx.dm["y10"] < ctx.dm["y3"])).mean(), 2),
    }  # fmt: skip
    ok = b["beta"] <= -0.2 or num["share"] >= 0.10
    return Outcome("holds" if ok else "refuted", num, "same month")


@eda_check(
    link="failure:cuts_already_priced",
    implication="in some cycles the bill had priced as much as came",
    refuted_if="no cycle in which less came than was priced",
)
def cuts_already_priced(ctx):
    num = {}
    for name, (a, _) in CYCLES.items():
        d = ctx.y.loc[: pd.Timestamp(a) - pd.Timedelta(days=1)]
        f0 = ctx.dff.loc[: pd.Timestamp(a) - pd.Timedelta(days=1)].iloc[-5:].mean()
        later = pd.Timestamp(a) + pd.DateOffset(months=12)
        f1 = ctx.dff.loc[:later].iloc[-5:].mean()
        num[name] = {
            "priced_by_bill": _f(funds_365(f0) - d["y3"].iloc[-1], 2),
            "came_in_12m": _f(f0 - f1, 2),
        }
    n = [k for k, v in num.items() if v["came_in_12m"] < v["priced_by_bill"]]
    num["less_came"] = n
    return Outcome(
        "holds" if n else "refuted",
        num,
        "the bill reaches three months ahead; change of the funds rate, not a return",
    )


@eda_check(
    link="failure:hiking_cycle",
    implication="the state stays on after the last cut and may meet the first hike",
    refuted_if="no rise of 0.20 or more in the funds rate inside any spell",
)
def state_ends_late(ctx):
    num = {"after_last_cut_months": {}}
    for name, (_, b) in CYCLES.items():
        w = ctx.on_me.loc[pd.Period(b, "M") : pd.Period(b, "M") + 14]
        hit = w.index[w == 1]
        num["after_last_cut_months"][name] = (
            0 if not len(hit) else int((hit[-1] - pd.Period(b, "M")).n)
        )
    d = ctx.dff.rolling(7).mean()
    fm = d.groupby(d.index.to_period("M")).last().diff()
    sp = spells(ctx.on_long_me)
    rows = []
    for a, b in sp:
        w = fm.loc[a + 1 : b + 1]
        rows.append(
            {
                "from": str(a),
                "to": str(b),
                "months": (b - a).n + 1,
                "funds_rose_0.20": [str(i) for i in w.index[w >= 0.20]],
            }
        )
    num["spells_since_1993"] = [r for r in rows if r["to"] >= "1993"]
    hits = [r for r in rows if r["funds_rose_0.20"]]
    num["spells_1954_2021"], num["with_a_rise"] = len(rows), len(hits)
    num["with_a_rise_since_1993"] = sum(r["from"] >= "1993" for r in hits)
    num["spells_by_decade"] = (
        pd.Series([r["from"][:3] + "0s" for r in rows])
        .value_counts()
        .sort_index()
        .to_dict()
    )
    return Outcome(
        "holds" if hits else "refuted",
        num,
        "funds rate only; weekdays as sessions before 1993",
    )


@eda_check(
    link="failure:high_inflation",
    implication="with inflation above 3 percent the 10-year rises or falls less in cut months",
    refuted_if="the 10-year's mean change is not higher in cut months with inflation above 3 percent",
)
def inflation_lifts_long_end(ctx):
    infl = cpi_yoy(ctx)
    d = ctx.dm.loc[ctx.dm.index.isin(cut_months(ctx))]
    hot = infl.reindex(d.index) > 3
    num = {}
    for n, k in (("above_3", hot), ("below_3", ~hot)):
        x = d[k]
        num[n] = {
            "n": len(x), "years": sorted({int(i.year) for i in x.index}),
            **{f"{c}_{s}": _f(getattr(x[c], s)(), 2) for c in ("y3", "y10", "slope") for s in ("mean", "median")},
        }  # fmt: skip
    ok = num["above_3"]["y10_mean"] > num["below_3"]["y10_mean"]
    return Outcome("holds" if ok else "refuted", num, "same month")


# ---------------------------------------------------------------------------------- added after the first run (post hoc)
# Days the target was cut (public record; survey.py checks each against the funds rate). The rule "fell by 0.20 or more"
# of the plan also catches year-end noise in the funds rate (1993Q4, 1997Q3, 1999Q4, 2000Q4), which was not a cut.
CUT_DAYS = """1995-07-06 1995-12-19 1996-01-31 1998-09-29 1998-10-15 1998-11-17 2001-01-03 2001-01-31 2001-03-20
2001-04-18 2001-05-15 2001-06-27 2001-08-21 2001-09-17 2001-10-02 2001-11-06 2001-12-11 2002-11-06 2003-06-25 2007-09-18
2007-10-31 2007-12-11 2008-01-22 2008-01-30 2008-03-18 2008-04-30 2008-10-08 2008-10-29 2008-12-16 2019-07-31 2019-09-18
2019-10-30 2020-03-03 2020-03-15""".split()


def cut_periods(freq: str) -> pd.PeriodIndex:
    return pd.PeriodIndex(sorted({pd.Timestamp(d).to_period(freq) for d in CUT_DAYS}))


def funded_legs(ctx, funding=None, roll=False) -> dict:
    """Each leg per unit of DV01, financed at ``funding`` (the funds rate if None).

    ``roll``: add a rough gain from the leg growing shorter, one rule for all three: the straight line between the two
    nearest yields we have (3 months to 2 years for both front legs, 2 to 10 years for the 10-year).
    """
    y, dur = ctx.y, ctx.dur
    f = y["f365"] if funding is None else funding
    dt = pd.Series(ctx.days, index=ctx.days).diff().dt.days / 365.0
    front, back = (y["y2"] - y["y3"]) / 1.75, (y["y10"] - y["y2"]) / 8.0
    out = {}
    for a, d, r in (("y3", "D3", front), ("y2", "D2", front), ("y10", "D10", back)):
        out[a] = (y[a] - f).shift(1) * dt / dur[d].shift(1) - y[a].diff()
        if roll:
            out[a] = out[a] + r.shift(1) * dt
    return out


def low_to_high(ctx, funding=None, k=2, roll=False) -> pd.DataFrame:
    """Between the slope's low and its high (both hindsight): what the slope did and what the funded position paid.

    ``funding``: another overnight or cash rate (percent, 365 days) in place of the funds rate.
    """
    y = ctx.y
    leg = funded_legs(ctx, funding, roll)
    rows = []
    s2 = y["slope2"].rolling(5).mean()
    s2.index = [d.date() for d in s2.index]
    for name, r in turning_points(ctx, k).iterrows():
        w = slice(
            pd.Timestamp(r["low"]) + pd.Timedelta(days=1), pd.Timestamp(r["high"])
        )
        s = {k: float(v.loc[w].sum()) for k, v in leg.items()}
        rows.append({
            "cycle": name, "years": _f((r["high"] - r["low"]).days / 365.25, 1), "slope_rise": r["rise"],
            "short_leg_fall": r["short_leg"], "short_leg_paid": _f(s["y3"], k), "long_leg_paid": _f(-s["y10"], k),
            "steepener_paid": _f(s["y3"] - s["y10"], k), "slope_2s10s_rise": _f(s2[r["high"]] - s2[r["low"]], k), "steepener_2s10s_paid": _f(s["y2"] - s["y10"], k),
        })  # fmt: skip
    return pd.DataFrame(rows).set_index("cycle")


def same_volatility(ctx, cheaper=0.0, roll=False) -> dict:
    """The five episodes for both front legs when money is ``cheaper`` than the funds rate: the sum in points, and the
    average a year at 10% volatility (each book's own, whole window, after the fact); the always-held Sharpe beside it.
    """
    f = ctx.y["f365"] - cheaper
    leg, t = funded_legs(ctx, f, roll), low_to_high(ctx, f, 6, roll)
    tp = turning_points(ctx)
    years = sum((r["high"] - r["low"]).days for _, r in tp.iterrows()) / 365.25
    out = {}
    for n, a, c in (
        ("3m10y", "y3", "steepener_paid"),
        ("2s10s", "y2", "steepener_2s10s_paid"),
    ):
        m = (leg[a] - leg["y10"]).dropna()
        m = m.groupby(m.index.to_period("M")).sum().iloc[1:]
        vol = m.std() * 12**0.5
        out[n] = {
            "points": _f(t[c].sum(), 2), "a_year_at_10_vol": _f(0.10 * t[c].sum() / vol / years, 4),
            "always_held_sharpe": _f(m.mean() * 12 / vol, 2),
        }  # fmt: skip
    return out


def cut_quarters_split(ctx) -> dict:
    """The quarters with an announced cut, before and from 2001: the bill held to maturity, and the 3-month leg renewed every day."""
    q = cut_periods("Q")
    g = quarters(ctx)["gain"].loc[[str(p) for p in q]]
    g.index = q
    leg = ctx.pnl["leg3"].groupby(ctx.pnl.index.to_period("Q")).sum().loc[q]
    out = {}
    for n, k in (
        ("1995-98", q.year < 2001),
        ("2001-20", q.year >= 2001),
        ("all", q.year > 0),
    ):
        out[n] = {
            "n": int(k.sum()), "bill_median": _f(g[k].median()), "bill_mean": _f(g[k].mean()), "bill_positive": int((g[k] > 0).sum()),
            "leg_median": _f(leg[k].median(), 2), "leg_positive": int((leg[k] > 0).sum()),
        }  # fmt: skip
    return out


@eda_check(
    link="pressure",
    implication="the same as bill_prices_too_few_cuts, in quarters with an announced cut instead of a noisy fall in the funds rate",
    refuted_if="the median in quarters with a cut is zero or less",
    post_hoc=True,
)
def bill_in_quarters_with_a_cut(ctx):
    q = quarters(ctx)
    g = q.loc[[str(p) for p in cut_periods("Q")]]
    pq = ctx.pnl.groupby(ctx.pnl.index.to_period("Q")).sum()
    pq["leg2"] = pq["steep2"] - pq["short10"]
    p = pq.loc[cut_periods("Q")]
    num = {
        "n": len(g), "median": _f(g["gain"].median()), "mean": _f(g["gain"].mean()), "positive": int((g["gain"] > 0).sum()),
        "funded_result_points_of_yield": {
            k: {"mean": _f(p[c].mean(), 2), "median": _f(p[c].median(), 2), "positive": int((p[c] > 0).sum())}
            for k, c in (("3m", "leg3"), ("2y", "leg2"), ("short_10y", "short10"), ("3m10y", "steep3"), ("2s10s", "steep2"))
        },
        "split_at_2001": cut_quarters_split(ctx), "median_turns_positive_if_funding_is_lower_by": _f(-g["gain"].median(), 2),
    }  # fmt: skip
    return Outcome(
        "holds" if g["gain"].median() > 0 else "refuted",
        num,
        "same quarter; sorted with hindsight by what the Fed did",
    )


@eda_check(
    link="returns",
    implication="between the slope's low and high (hindsight) the funded steepener earns most of the steepening",
    refuted_if="it earns less than half of the slope's rise in most cycles",
    post_hoc=True,
)
def funded_low_to_high(ctx):
    t, exact = low_to_high(ctx), low_to_high(ctx, k=6)
    few = int((t["steepener_paid"] < 0.5 * t["slope_rise"]).sum())
    num = {
        "table": t.to_dict("index"), "sum": exact.sum().round(2).to_dict(), "less_than_half": few,
        "sum_if_funding_0.10_lower": _f(low_to_high(ctx, ctx.y["f365"] - 0.10, 6)["steepener_paid"].sum(), 2),
        "sum_if_funding_0.25_lower": _f(low_to_high(ctx, ctx.y["f365"] - 0.25, 6)["steepener_paid"].sum(), 2),
        "sum_if_funded_at_the_bill_rate_itself": _f(low_to_high(ctx, ctx.y["y3"], 6)["steepener_paid"].sum(), 2),
        "2s10s_sum_if_funded_at_the_bill_rate": _f(low_to_high(ctx, ctx.y["y3"], 6)["steepener_2s10s_paid"].sum(), 2),
        "same_volatility_by_cheaper_funding": {f"{c:.2f}": same_volatility(ctx, c) for c in (0.0, 0.10, 0.20, 0.25, 0.30, 0.35)},
        "same_volatility_with_rough_roll_down": same_volatility(ctx, 0.0, True),
    }  # fmt: skip
    return Outcome(
        "refuted" if few > len(t) / 2 else "holds",
        num,
        "whole episodes picked with hindsight, not the card's rule",
    )
