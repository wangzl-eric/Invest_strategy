# 2026-12-13: written by researcher event-flows (goal G119). STATES and SCOPES were committed before any of their
# splits was read; the payoff of each round trip was known by then, so the lists are fixed but not blind.
"""Why the rule lost from 2012 to 2021: the two looks of IDEA-092 taken apart round trip by round trip.

    PYTHONPATH=. python knowledge/studies/2026-12-13_eda_real_yield_gate/failure_review.py

The failure review the owner asked for on 2026-12-13 (``eda.md``: Where it failed, Why in the data, Scope comparison,
What to add). Post hoc and descriptive. It reads the returns the two looks have read, on the same alarms and the same
round trips: the 10-year par bond of 1963 to 2002 (ledger row 55) and the plain book's seven bond funds of March 2012 to
2021 (row 56). No look, no trial, no number of either changes, and nothing after 2021-12-31 is opened.

Two parts, so that a reader can tell what was fixed beforehand. STATES and SCOPES were committed (741d18b4) before any of
their splits was read. ADDED and ``follow_up`` came after that first read, because the first read raised them: none of the
fixed states told the paying alarms apart, so the follow-up asks what the short rate did next. All of it is in the output.

A payoff is what stepping out made: minus the return over cash of what was sold. Writes ``data/failure_review.json`` and
two tables of round trips, ``data/failure_trips_{old,new}.csv``.
"""

from __future__ import annotations

import json
from typing import Dict

import checks as c
import numpy as np
import pandas as pd
from scipy import stats

from alpha_research.quant_data import research
from knowledge.shared.eda.stats import ols_hac

SAVED = c.DATA / "failure_review.json"
DRAWS = 5000

#: What was true at the alarm: name -> (what it says, why it should matter, the sign expected for stepping out).
#: The first five exist for both samples, the last three only since the real yield and SPY exist.
STATES = {
    "inflation_up": (
        "12-month CPI inflation above its value a year earlier, as published",
        "inflation news builds up over months, so the rise should go on",
        +1,
    ),
    "short_rate_up": (
        "3-month bill up at least 0.25 points in 63 sessions",
        "the Fed moves in steps, so the rise should go on",
        +1,
    ),
    "thin_premium": (
        "10-year yield less than 1.00 point above the 3-month bill",
        "little income is given up while out",
        +1,
    ),
    "new_high": (
        "the yield is the highest of 252 sessions",
        "every buyer of the past year shows a loss, so more holders should sell late",
        +1,
    ),
    "sudden": (
        "at least half of the 21-session rise came in its last 5 sessions",
        "news is in the price at once; a slow climb shows sellers still at work",
        -1,
    ),
    "nominal_too": (
        "the same rule on the ordinary 10-year yield is out as well",
        "a shock to all bonds, not to inflation-linked ones alone",
        +1,
    ),
    "breakeven_down": (
        "10-year breakeven inflation lower than 21 sessions earlier",
        "the real yield rose because inflation-linked bonds were sold for cash, which fades",
        -1,
    ),
    "stocks_down": (
        "SPY lower than 21 sessions earlier",
        "holders sell what they can, until the Fed steps in",
        -1,
    ),
}
BOTH_SAMPLES = list(STATES)[:5]
#: Two more states, tried after the first read. Neither threshold was searched: 4% is the repo's ``high_inflation`` proxy.
ADDED = {
    "high_inflation": (
        "12-month CPI inflation above 4%, as published",
        "the Fed has to raise rates, so the rise should go on",
        +1,
    ),
    "fed_behind": (
        "inflation above 4% and above the 3-month bill",
        "the Fed has the furthest to go, so the rise should go on",
        +1,
    ),
}
#: Two more that ``best_by_luck`` reads, by rank only: the 2-year yield had risen at least as much as the 10-year over the
#: month, and the Fed was buying bonds (the repo's ``qe_expanding`` proxy). Averaged too, so the table holds every split.
RANKED = ("led_by_2y", "fed_buying")
#: The Fed followed when the 3-month bill was at least this much higher 63 sessions after the alarm: one usual step
#: within a quarter. Known only then. No other pair was tried.
FOLLOWED, QUARTER = 0.25, 63

#: What the rule could have sold instead. "all bonds" is the recorded choice.
SCOPES = {
    "all bonds": c.SEVEN,
    "Treasuries": c.SLEEVES["rates"],
    "TIPS": c.SLEEVES["inflation"],
    "credit": c.SLEEVES["credit"],
}
#: sessions after the alarm in which a payoff was earned
SPANS = ((0, 5), (5, 21), (21, 42), (42, np.inf))


# --------------------------------------------------------------------------------------------- helpers
def total(trips: pd.DataFrame, nxt: pd.Series) -> np.ndarray:
    """Plain sum of a daily series over the sessions of each round trip; NaN where none counts."""
    r = nxt.to_numpy()
    return np.array(
        [
            np.nansum(r[a:b]) if np.isfinite(r[a:b]).any() else np.nan
            for a, b in zip(trips.a, trips.b)
        ]
    )


def moved(y: pd.Series, trips: pd.DataFrame, out: pd.Series) -> pd.DataFrame:
    """Change of a yield, in points, from the close of the alarm to the close of the return, and its highest point on
    the way. ``y`` is keyed by the day it describes, because the first return earned is that of the next session.
    """
    level = c.visible(y, out.index).to_numpy()
    rows = []
    for a, b in zip(trips.a, trips.b):
        path = level[a + 1 : min(b, len(level) - 1) + 1] - level[a]
        rows.append((path[-1], max(path.max(), 0.0), int(path.argmax()) + 1))
    return pd.DataFrame(
        rows, columns=["change", "further", "top_after"], index=trips.index
    )


def by_session(trips: pd.DataFrame, nxt: pd.Series) -> pd.DataFrame:
    """When in a trip its payoff was earned: one column per stretch of sessions after the alarm, plain sums."""
    r = nxt.to_numpy()
    return pd.DataFrame(
        {
            f"{low}_{high}": [
                -np.nansum(r[a + low : b if np.isinf(high) else min(b, a + int(high))])
                for a, b in zip(trips.a, trips.b)
            ]
            for low, high in SPANS
        },
        index=trips.index,
    )


def against_random(
    trips: pd.DataFrame, payoff: pd.Series, nxt: pd.Series, pick: np.ndarray
) -> Dict[str, float]:
    """Split the average payoff: what as many days out at random dates of those years would have made, and the rest,
    which is the timing of the alarm. ``nxt`` is the daily return behind ``payoff``."""
    r = nxt.to_numpy()
    days = np.array([np.isfinite(r[a:b]).sum() for a, b in zip(trips.a, trips.b)])
    use = days > 0
    random = pd.Series(-np.nanmean(r[pick]) * days, trips.index)[use]
    timing = payoff[use] - random
    return {
        "trips": int(use.sum()),
        "sessions": float(days[use].mean()),
        "payoff": float(payoff[use].mean()),
        "random_days": float(random.mean()),
        "timing": float(timing.mean()),
        "timing_t": c.mean_test(timing)["t"],
    }


def kept(trips: pd.DataFrame, flag, out: pd.Series) -> pd.Series:
    """The rule's own states with only the flagged alarms acted on."""
    state = out * 0.0
    for i in trips.index[np.asarray(flag, dtype=bool)]:
        state.iloc[trips.a[i] : trips.b[i]] = 1.0
    return state


def test(x) -> Dict[str, float]:
    m = c.mean_test(pd.Series(x))
    return {
        "n": m["n"],
        "mean": m["mean"],
        "median": m["median"],
        "paid": int(round(m["share_positive"] * m["n"])),
        "t": m["t"],
    }


def after_alarm(
    level: pd.Series,
    unit: pd.Series,
    trips: pd.DataFrame,
    count: pd.Series,
    least: int = 63,
) -> pd.DataFrame:
    """The yield's path after each alarm, in normal months' moves: one row per alarm, one column per session."""
    y, m = level.to_numpy(), unit.to_numpy()
    use = count.to_numpy()
    rows = {
        trips.alarm[i]: [
            (y[a + k] - y[a]) / m[a] if a + k < len(y) else np.nan
            for k in range(least + 1)
        ]
        for i, a in trips.a.items()
        if use[a]
    }
    return pd.DataFrame(rows).T


def any_day_path(
    level: pd.Series, unit: pd.Series, count: pd.Series
) -> Dict[int, float]:
    """The same from every session: how far the yield drifted anyway."""
    y, m = level.to_numpy(), unit.to_numpy()
    start = np.flatnonzero(count.to_numpy() & np.isfinite(m))
    got = {}
    for k in c.HORIZONS:
        a = start[start + k < len(y)]
        got[k] = float(np.nanmean((y[a + k] - y[a]) / m[a]))
    return got


def fed_by(payoff: pd.Series, state: pd.Series) -> Dict[str, dict]:
    """Payoffs with the state on and off."""
    got = {}
    for word, value in (("on", 1.0), ("off", 0.0)):
        part = payoff[(state == value) & payoff.notna()]
        got[word] = test(part) if len(part) else {"n": 0}
    return got


def best_by_luck(payoff: pd.Series, states: pd.DataFrame) -> Dict[str, float]:
    """How often the best of these splits would look as good if the states said nothing.

    Each split is read by the difference of the mean ranks, in standard errors, so one extreme trip cannot decide it. The
    payoffs are dealt out to the trips at random; the states keep their own overlap.
    """
    keep = payoff.notna()
    rank = stats.rankdata(payoff[keep])
    sides = []
    for name in states:
        s = states.loc[keep, name]
        known = s.notna().to_numpy()
        on = (s == 1.0).to_numpy()
        if min(on.sum(), (known & ~on).sum()) >= 3:
            sides.append((name, known, on))

    def z(r: np.ndarray, known: np.ndarray, on: np.ndarray) -> float:
        a, b = r[on], r[known & ~on]
        spread = r[known].std(ddof=1) * np.sqrt(1 / len(a) + 1 / len(b))
        return (a.mean() - b.mean()) / spread

    real = {name: z(rank, known, on) for name, known, on in sides}
    best = max(real, key=lambda k: abs(real[k]))
    rng = np.random.default_rng(c.SEED)
    drawn = []
    for _ in range(DRAWS):
        dealt = rng.permutation(rank)
        drawn.append(max(abs(z(dealt, known, on)) for _, known, on in sides))
    return {
        "splits": len(sides),
        "rank_z": {k: round(v, 2) for k, v in real.items()},
        "best": best,
        "as_good_by_luck": float(np.mean(np.array(drawn) >= abs(real[best]))),
    }


# --------------------------------------------------------------------------------------------- states at the alarm
def states_at(
    trips: pd.DataFrame,
    shown: pd.Series,
    ten: pd.Series,
    bill: pd.Series,
    inflation: pd.Series,
) -> pd.DataFrame:
    """The five states both samples have. Every input is what the alarm's row showed."""
    rise, last = shown - shown.shift(c.WINDOW), shown - shown.shift(5)
    flags = pd.DataFrame(
        {
            "inflation_up": inflation > inflation.shift(c.YEAR),
            "short_rate_up": (bill - bill.shift(63)) >= 0.25,
            "thin_premium": (ten - bill) < 1.0,
            "new_high": shown >= shown.rolling(c.YEAR).max(),
            "sudden": last >= 0.5 * rise,
        }
    ).astype(float)
    return flags.reindex(trips.alarm).set_index(trips.index)


def policy_at(
    trips: pd.DataFrame, ten: pd.Series, bill: pd.Series, inflation: pd.Series
) -> pd.DataFrame:
    """Inflation, the curve and the bill at the alarm, and what the bill and the 10-year yield did in the 63 sessions after.

    The two ``after`` columns explain a payoff; nobody could trade on them. They stop where the sample stops.
    """
    ahead = {"bill_after": bill, "ten_after": ten}
    got = pd.DataFrame(
        {
            "inflation": inflation * 100,
            "bill": bill,
            "curve": ten - bill,
            "bill_before": bill - bill.shift(c.WINDOW),
            **{name: y.shift(-QUARTER) - y for name, y in ahead.items()},
        }
    )
    got["high_inflation"] = (got.inflation > 4).astype(float)
    got["fed_behind"] = ((got.inflation > 4) & (got.inflation > got.bill)).astype(float)
    got["followed"] = (
        (got.bill_after >= FOLLOWED).astype(float).where(got.bill_after.notna())
    )
    return got.reindex(trips.alarm).set_index(trips.index)


def inflation_shown(days: pd.DatetimeIndex, end) -> pd.Series:
    """12-month CPI inflation on the day it was public (today's data, not the first print)."""
    raw = research.load("fred", ["CPIAUCSL"], "1958-01-01", end, research_clock=end)
    rate = raw.sort_values("date").set_index("date")["value"].pct_change(12)
    return c.visible(rate, days)


# --------------------------------------------------------------------------------------------- 1963 to 2002
def old_sample(ctx) -> tuple[pd.DataFrame, dict, pd.DataFrame]:
    """The 129 trips of the first look: what the yield did and what the income was, and the states at the alarm."""
    o = ctx.old
    out = c.cut(o.out, c.OLD_END)
    trips = c.round_trips(out)
    y = o.yields / 100
    years = y.index.to_series().diff().dt.days / 365
    price = (
        c.par_price(y, y.shift(1), 10 - years) - 1
    )  # the part a move of the yield makes
    size = o.scale.shift(1)
    trips["payoff"] = c.payoffs(out, c.next_return(out, o.risk_excess))
    trips["from_yield"] = -total(trips, c.next_return(out, price * size))
    trips["from_income"] = -total(trips, c.next_return(out, (o.excess - price) * size))
    trips["payoff_one_bond"] = c.payoffs(out, c.next_return(out, o.excess))
    unit = c.normal_move(o.shown)
    trips["normal_move"] = unit.reindex(trips.alarm).to_numpy()
    trips = trips.join(moved(o.yields, trips, out))

    raw = research.load(
        "fred", ["DTB3"], "1962-01-01", c.OLD_END, research_clock=c.OLD_END
    )
    bill = c.visible(raw.set_index("date")["value"], o.shown.index)
    inflation = inflation_shown(o.shown.index, c.OLD_END)
    trips = trips.join(states_at(trips, o.shown, o.shown, bill, inflation))
    trips = trips.join(policy_at(trips, o.shown, bill, inflation))
    trips["led_by_2y"] = (
        ((o.two - o.two.shift(c.WINDOW)) >= (o.shown - o.shown.shift(c.WINDOW)))
        .where((o.two - o.two.shift(c.WINDOW)).notna())
        .astype(float)
        .reindex(trips.alarm)
        .to_numpy()
    )

    spans = by_session(trips, c.next_return(out, o.risk_excess))
    everything = pd.Series(True, out.index)
    level = o.yields.reindex(out.index)
    path = after_alarm(level, unit.reindex(out.index), trips, everything)
    early = out.index < "1990"
    raw_nxt, even_nxt = c.next_return(out, o.excess), c.next_return(out, o.risk_excess)
    facts = {
        "held_a_year": {
            era: {
                "one_bond": float(raw_nxt[pick].mean() * c.YEAR),
                "at_10_vol": float(even_nxt[pick].mean() * c.YEAR),
                "volatility": float(raw_nxt[pick].std() * np.sqrt(c.YEAR)),
            }
            for era, pick in (("1963 to 1989", early), ("1990 to 2002", ~early))
        },
        "spans": {
            era: {k: float(spans.loc[pick, k].mean()) for k in spans}
            for era, pick in (
                ("1963 to 1989", trips.alarm < "1990"),
                ("1990 to 2002", trips.alarm >= "1990"),
            )
        },
        "any_day": {
            "1963 to 1989": any_day_path(
                level, unit.reindex(out.index), pd.Series(early, out.index)
            ),
            "1990 to 2002": any_day_path(
                level, unit.reindex(out.index), pd.Series(~early, out.index)
            ),
        },
    }
    return trips, facts, path


# --------------------------------------------------------------------------------------------- 2012 to 2021
def new_sample(ctx) -> tuple[pd.DataFrame, dict, pd.DataFrame]:
    """The 27 trips of the second look by holding and by cause, the states at the alarm and the choice of what to sell."""
    core = c.cut(ctx.core, c.TRAIN)
    out, counted = ctx.out.reindex(core.index), c.outside_known(core.index)
    trips = c.round_trips(out)
    trips["payoff"] = c.payoffs(out, c.next_return(out, core["excess"], counted))
    trips["payoff_with_known"] = c.payoffs(out, c.next_return(out, core["excess"]))
    for fund in c.SEVEN:
        trips[fund] = -total(trips, c.next_return(out, core[f"p_{fund}"], counted))
        trips[f"{fund}_with_known"] = -total(
            trips, c.next_return(out, core[f"p_{fund}"])
        )
    unit = c.normal_move(ctx.shown["DFII10"])
    trips["normal_move"] = unit.reindex(trips.alarm).to_numpy()
    real, ten = ctx.dated["DFII10"], ctx.dated["DGS10"]
    trips = trips.join(moved(real, trips, out))
    for name, series in (
        ("nominal", ten),
        ("breakeven", ten - real),
        ("two_year", ctx.dated["DGS2"]),
    ):
        trips[f"{name}_change"] = moved(series, trips, out)["change"]
        before = c.visible(series, core.index)
        month = before.shift(1) - before.shift(1 + c.WINDOW)
        trips[f"{name}_rise_before"] = month.reindex(trips.alarm).to_numpy()
    month = ctx.shown["DFII10"] - ctx.shown["DFII10"].shift(c.WINDOW)
    trips["real_rise_before"] = month.reindex(trips.alarm).to_numpy()
    trips["real_at_alarm"] = ctx.dated["DFII10"].asof(trips.alarm).to_numpy()

    inflation = inflation_shown(ctx.sessions, c.TRAIN)
    ten_shown, bill = (c.cut(ctx.shown[k], c.TRAIN) for k in ("DGS10", "DTB3"))
    trips = trips.join(
        states_at(trips, ctx.shown["DFII10"], ten_shown, bill, inflation)
    )
    trips = trips.join(
        policy_at(trips, ten_shown, bill, inflation.reindex(ten_shown.index))
    )
    part = core["excess"]
    size = 0.10 / (part.rolling(63).std().shift(1) * np.sqrt(c.YEAR))
    even_nxt = c.next_return(out, part * size.shift(1), counted)
    trips["payoff_10_vol"] = c.payoffs(out, even_nxt)
    breakeven = ctx.shown["DGS10"] - ctx.shown["DFII10"]
    spy = (1 + c.cut(ctx.etf["ret"]["SPY"], c.TRAIN).fillna(0)).cumprod()
    late = pd.DataFrame(
        {
            "nominal_too": ctx.out_nominal.reindex(ctx.sessions),
            "breakeven_down": (breakeven < breakeven.shift(c.WINDOW)).astype(float),
            "stocks_down": (spy < spy.shift(c.WINDOW)).astype(float),
        }
    )
    trips = trips.join(late.reindex(trips.alarm).set_index(trips.index))
    two = ctx.shown["DGS2"]
    trips["led_by_2y"] = (
        (
            (two - two.shift(c.WINDOW))
            >= (ctx.shown["DGS10"] - ctx.shown["DGS10"].shift(c.WINDOW))
        )
        .astype(float)
        .reindex(trips.alarm)
        .to_numpy()
    )
    trips["fed_buying"] = ctx.regimes["qe_expanding"].reindex(trips.alarm).to_numpy()

    level = c.visible(real, core.index)
    path = after_alarm(level, unit.reindex(core.index), trips, counted)
    facts = {
        "any_day": any_day_path(level, unit.reindex(core.index), counted),
        "causes": causes(ctx, core, out, counted, trips),
        "scope": scope(ctx, core, out, counted, trips),
        "funds": funds(core, out, counted, trips),
    }
    return trips, facts, path


def causes(ctx, core, out, counted, trips) -> dict:
    """Split the loss of the average trip: income given up, the real yield, breakeven inflation, the rest.

    Each fund's daily return over cash is regressed on the day's change of the 10-year real yield and of breakeven
    inflation, over every counted session of the look (one fit per fund for the whole window, so this describes and does
    not predict). The constant is what the fund earned on a day on which neither moved.
    """
    real = c.visible(ctx.dated["DFII10"], core.index).diff()
    even = c.visible(ctx.dated["DGS10"] - ctx.dated["DFII10"], core.index).diff()
    use = counted & real.notna() & even.notna()
    parts = {
        k: pd.Series(0.0, core.index) for k in ("income", "real", "breakeven", "rest")
    }
    slopes = {}
    for fund in c.SEVEN:
        weight = core[f"w_{fund}"]
        ret = (core[f"p_{fund}"] / weight).where(weight > 0)
        ok = use & ret.notna()
        fit = ols_hac(ret[ok], np.column_stack([np.ones(ok.sum()), real[ok], even[ok]]))
        a, b, g = fit["beta"]
        slopes[fund] = {
            "income_a_year": float(a * c.YEAR * 100),
            "per_point_of_real_yield": float(b * 100),
            "per_point_of_breakeven": float(g * 100),
            "r2": float(fit["r2"]),
            "weight": float(weight[counted].mean()),
        }
        parts["income"] += a * weight
        parts["real"] += b * real * weight
        parts["breakeven"] += g * even * weight
        parts["rest"] += core[f"p_{fund}"] - (a + b * real + g * even) * weight
    split = pd.DataFrame(
        {k: -total(trips, c.next_return(out, v, counted)) for k, v in parts.items()},
        index=trips.index,
    )
    n = trips.payoff.notna()
    calm = trips.alarm != "2020-03-18"
    return {
        "per_trip": {k: float(split.loc[n, k].mean()) for k in split},
        "per_trip_without_2020": {
            k: float(split.loc[n & calm, k].mean()) for k in split
        },
        "by_trip": {
            str(trips.alarm[i].date()): {k: float(split.at[i, k]) for k in split}
            for i in trips.index[n]
        },
        "funds": slopes,
        "sessions_per_trip": float(
            np.mean(
                [
                    np.isfinite(
                        c.next_return(out, core["excess"], counted).to_numpy()[a:b]
                    ).sum()
                    for a, b in zip(trips.a[n], trips.b[n])
                ]
            )
        ),
        "any_day": float(c.next_return(out, core["excess"], counted).mean()),
    }


def one_scope(part: pd.Series, weight: pd.Series, out, counted, trips) -> dict:
    """The recorded rule, selling only this part of the book."""
    nxt = c.next_return(out, part, counted)
    pay = c.payoffs(out, nxt)
    at = weight.reindex(trips.alarm).to_numpy()
    size = 0.10 / (part.rolling(63).std().shift(1) * np.sqrt(c.YEAR))
    even = c.payoffs(out, c.next_return(out, part * size.shift(1), counted))
    ratio = c.information_ratio(out, nxt)
    calm = trips.alarm != "2020-03-18"
    return {
        "weight_at_alarm": float(np.nanmedian(at)),
        "payoff": test(pay),
        "worst": float(pay.min()),
        "best": float(pay.max()),
        "without_2020": test(pay[calm]),
        "after_1x": test(pay - 2 * c.COST_1X * at),
        "after_3x": test(pay - 2 * c.COST_3X * at),
        "at_10_vol": test(even),
        "at_10_vol_without_2020": test(even[calm]),
        "sharpe_held": ratio["sharpe_held"],
        "sharpe_with_rule": ratio["sharpe_gated"],
        "information_ratio": ratio["ratio"],
        "a_year_held": float(nxt.mean() * c.YEAR),
        "a_year_with_rule": float((nxt * (1 - out)).mean() * c.YEAR),
    }


def scope(ctx, core, out, counted, trips) -> dict:
    """The same alarms with another choice of what is sold, and another choice of what is done."""
    got = {"what": {}, "how": {}}
    for name, names in SCOPES.items():
        got["what"][name] = one_scope(
            core[[f"p_{t}" for t in names]].sum(axis=1),
            core[[f"w_{t}" for t in names]].sum(axis=1),
            out,
            counted,
            trips,
        )
    # keep the bonds and sell IEF short against their moves: the slope of the seven on IEF, known at the alarm
    ief = (core["p_IEF"] / core["w_IEF"]).where(core["w_IEF"] > 0)
    slope = (
        core["excess"].rolling(c.YEAR, min_periods=60).cov(ief)
        / ief.rolling(c.YEAR, min_periods=60).var()
    )
    size = slope.reindex(trips.alarm).to_numpy()
    whole = c.payoffs(out, c.next_return(out, core["excess"], counted))
    short = pd.Series(size, trips.index) * c.payoffs(
        out, c.next_return(out, ief, counted)
    )
    weight = core["weight"].reindex(trips.alarm).to_numpy()
    calm = trips.alarm != "2020-03-18"
    for name, pay, traded in (
        ("all to cash", whole, weight),
        ("half to cash", whole / 2, weight / 2),
        ("keep them, short IEF against them", short, size),
    ):
        got["how"][name] = {
            "traded": float(np.nanmedian(traded)),
            "payoff": test(pay),
            "worst": float(pay.min()),
            "without_2020": test(pay[calm]),
            "after_3x": test(pay - 2 * c.COST_3X * traded),
        }
    return got


def book_numbers(ctx) -> dict:
    """What the plain book earned over cash to 2021 and what its bonds added to it: every day, the known stretches too."""
    core = c.cut(ctx.core, c.TRAIN)
    net = pd.read_parquet(c._stages() / "05_portfolio/returns_ungated.parquet").iloc[
        :, 0
    ]
    cash = c.visible(c._pivot(ctx._fred, "date")["DTB3"], net.index) / 100 / c.YEAR
    over = (net - cash).loc[core.index[0] : c.TRAIN]
    return {
        "over_cash_a_year": float(over.mean() * c.YEAR),
        "bonds_a_year_before_cost": float(core["excess"].mean() * c.YEAR),
    }


def funds(core, out, counted, trips) -> dict:
    """Each fund by itself: its price while the rule was out, and its premium on every day."""
    got = {}
    for fund in c.SEVEN:
        weight = core[f"w_{fund}"]
        ret = (core[f"p_{fund}"] / weight).where(weight > 0)
        nxt = c.next_return(out, ret, counted)
        pay = c.payoffs(out, nxt)
        got[fund] = {
            "weight_at_alarm": float(weight.reindex(trips.alarm).median()),
            "payoff_of_the_fund": test(pay),
            "premium_a_year": float(nxt.mean() * c.YEAR),
            "volatility": float(nxt.std() * np.sqrt(c.YEAR)),
            "share_of_the_loss": float(trips[fund].sum() / trips[c.SEVEN].sum().sum()),
        }
    return got


# --------------------------------------------------------------------------------------------- after the first read
def follow_up(ctx, old: pd.DataFrame, new: pd.DataFrame) -> dict:
    """Did the Fed follow, could anyone tell, and how much of a payoff was timing. Added after the first read."""
    o = ctx.old
    out = c.cut(o.out, c.OLD_END)
    nxt = c.next_return(out, o.risk_excess)
    early = np.asarray(out.index < "1990")
    core = c.cut(ctx.core, c.TRAIN)
    late, counted = ctx.out.reindex(core.index), c.outside_known(core.index)
    book = c.next_return(late, core["excess"], counted)
    size = 0.10 / (core["excess"].rolling(63).std().shift(1) * np.sqrt(c.YEAR))
    even = c.next_return(late, core["excess"] * size.shift(1), counted)
    calm, seen = new.alarm != "2020-03-18", counted.to_numpy()

    def bill_up(bill: pd.Series, days: pd.DatetimeIndex) -> float:
        later = (bill.shift(-QUARTER) - bill).reindex(days).dropna()
        return float((later >= FOLLOWED).mean())

    raw = research.load(
        "fred", ["DTB3"], "1962-01-01", c.OLD_END, research_clock=c.OLD_END
    )
    old_bill = c.visible(raw.set_index("date")["value"], o.shown.index)
    new_bill = c.cut(ctx.shown["DTB3"], c.TRAIN)
    stretches = {
        "1963 to 1989": (old[old.alarm < "1990"], "payoff", old_bill, out.index[early]),
        "1990 to 2002": (
            old[old.alarm >= "1990"],
            "payoff",
            old_bill,
            out.index[~early],
        ),
        "2012 to 2021": (
            new[new.payoff.notna()],
            "payoff_10_vol",
            new_bill,
            core.index[counted.to_numpy()],
        ),
    }
    fed = {}
    for era, (trips, pay, bill, days) in stretches.items():
        went, stayed = trips[trips.followed == 1], trips[trips.followed == 0]
        known = trips.dropna(subset=["bill_after"])
        alike = stats.spearmanr(known.bill_after, known[pay])
        # of the alarms with a state on, and of those without it, how many did the Fed follow
        told = {
            s: {
                word: [int(part.followed.sum()), int(part.followed.notna().sum())]
                for word, part in (
                    ("on", trips[trips[s] == 1]),
                    ("off", trips[trips[s] == 0]),
                )
            }
            for s in [*BOTH_SAMPLES, *ADDED, *RANKED]
            if s in trips
        }
        fed[era] = {
            # the same question without a line at 0.25: do the two go together, by rank
            "rank_correlation": float(alike.statistic),
            "rank_correlation_p": float(alike.pvalue),
            "alarms": int(trips.followed.notna().sum()),
            "followed": int((trips.followed == 1).sum()),
            "share": float(trips.followed.mean()),
            "share_any_day": bill_up(bill, days),
            "payoff": {
                "followed": test(went[pay]) if len(went) else {"n": 0},
                "not": test(stayed[pay]),
            },
            "ten_year_after": {
                "followed": float(went.ten_after.mean()),
                "not": float(stayed.ten_after.mean()),
            },
            "bill_after": {
                "followed": float(went.bill_after.mean()),
                "not": float(stayed.bill_after.mean()),
            },
            "at_the_alarm": {
                k: float(trips[k].mean())
                for k in ("inflation", "bill", "curve", "bill_before")
            },
            "told_by": told,
            # how often chance alone gives one such split a gap as wide (Fisher, two-sided)
            "told_by_luck": {
                s: float(stats.fisher_exact([[k, n - k] for k, n in t.values()])[1])
                for s, t in told.items()
            },
        }

    worth = {}
    for name, a, b in (
        ("all alarms", old.payoff.notna(), new.payoff.notna()),
        ("the Fed followed (hindsight)", old.followed == 1, new.followed == 1),
        *[(s, old[s] == 1, new[s] == 1) for s in [*BOTH_SAMPLES, *ADDED]],
        ("nominal_too", None, new.nominal_too == 1),
    ):
        row = {}
        if a is not None:
            state = kept(old, a, out)
            row["1963 to 1989"] = c.information_ratio(state[early], nxt[early])["ratio"]
            row["1990 to 2002"] = c.information_ratio(state[~early], nxt[~early])[
                "ratio"
            ]
        row["2012 to 2021"] = c.information_ratio(kept(new, b, late), book)["ratio"]
        worth[name] = row

    return {
        "fed": fed,
        # on one scale, 10% volatility; some states exist for the new sample only
        "by_era": {
            s: {
                era: fed_by(trips[pay], trips[s])
                for era, (trips, pay, *_) in stretches.items()
                if s in trips
            }
            for s in [*STATES, *ADDED, *RANKED, "followed"]
        },
        "information_ratio": worth,
        "random_days": {
            "1963 to 1989": against_random(
                old[old.alarm < "1990"], old.payoff[old.alarm < "1990"], nxt, early
            ),
            "1990 to 2002": against_random(
                old[old.alarm >= "1990"], old.payoff[old.alarm >= "1990"], nxt, ~early
            ),
            "2012 to 2021": against_random(new, new.payoff_10_vol, even, seen),
            "2012 to 2021, without March 2020": against_random(
                new[calm], new.payoff_10_vol[calm], even, seen
            ),
            "2012 to 2021, % of the book": against_random(new, new.payoff, book, seen),
            "2012 to 2021, % of the book, without March 2020": against_random(
                new[calm], new.payoff[calm], book, seen
            ),
        },
        "new_by_session": {
            word: {
                k: float(v)
                for k, v in by_session(part, book)[part.payoff.notna()].mean().items()
            }
            for word, part in (("all", new), ("without_2020", new[calm]))
        },
    }


# --------------------------------------------------------------------------------------------- a yield with no memory
def no_memory_trips(paths: int = 60, years: int = 41) -> dict:
    """The rule on simulated yields whose days are independent: how many trips pay before any income is counted."""
    rng = np.random.default_rng(c.SEED)
    n = years * c.YEAR
    days = pd.bdate_range("1962-01-02", periods=n)
    got = []
    for _ in range(paths):
        y = pd.Series(rng.standard_normal(n).cumsum(), index=days)
        out = c.gate(y).dropna()
        unit, level = (
            c.normal_move(y).reindex(out.index).to_numpy(),
            y.reindex(out.index).to_numpy(),
        )
        t = c.round_trips(out).dropna()
        got += [((level[b] - level[a]) / unit[a], b - a) for a, b in zip(t.a, t.b)]
    move, sessions = (np.array(v, float) for v in zip(*got))
    return {
        "trips": len(move),
        "mean_move": float(move.mean()),
        "share_that_paid": float((move > 0).mean()),
        "share_that_paid_up_to_21": float((move[sessions <= 21] > 0).mean()),
        "move": move,
        "sessions": sessions,
    }


# --------------------------------------------------------------------------------------------- the jumps, part by part
BOOK = {
    "stocks": ["SPY", "IWM", "EFA", "EEM", "EWJ"],
    "commodities": ["GLD", "SLV", "USO", "CPER", "DBA", "GSG"],
    "Treasuries": c.SLEEVES["rates"],
    "TIPS": c.SLEEVES["inflation"],
    "credit": c.SLEEVES["credit"],
}


def jumps_by_part() -> dict:
    """What each part of the plain book made in the review's dated jumps that end by 2021 (dates known afterwards).

    The book's total in each jump is in the review (``shocks.csv``); this splits it by holding, weight times return.
    """
    folder = c._stages()
    names = [t for group in BOOK.values() for t in group]

    def read(name: str) -> pd.DataFrame:
        return c.cut(pd.read_parquet(folder / name)[names], c.TRAIN)

    target = read("03_scores/weights_ungated.parquet").dropna(how="all").fillna(0.0)
    level = read("01_data/etf_bars.tr_index.parquet")
    opens = (
        read("01_data/etf_bars.open.parquet")
        * level
        / read("01_data/etf_bars.close.parquet")
    )
    held = target.reindex(level.index).ffill().shift(1)
    profit = (held.shift(1) * (opens / level.shift(1) - 1)).fillna(0) + (
        held * (level / opens - 1)
    ).fillna(0)
    table = pd.read_csv(c.JUMPS, parse_dates=["low", "high"]).dropna(subset=["core"])
    table = table[table.high <= c.TRAIN]
    rows = []
    for jump in table.itertuples():
        inside = profit[(profit.index > jump.low) & (profit.index <= jump.high)].sum()
        rows.append(
            {
                "low": str(jump.low.date()),
                "high": str(jump.high.date()),
                "points": jump.real_bp / 100,
                "book_net": jump.core,
                **{part: float(inside[g].sum() * 100) for part, g in BOOK.items()},
            }
        )
    frame = pd.DataFrame(rows)
    return {
        "jumps": rows,
        "mean": {part: float(frame[part].mean()) for part in BOOK},
        "lost": {part: int((frame[part] < 0).sum()) for part in BOOK},
        "n": len(frame),
    }


# --------------------------------------------------------------------------------------------- everything
def eras(old: pd.DataFrame, old_path, new: pd.DataFrame, new_path, facts) -> dict:
    """The three stretches side by side: did the rise go on after the alarm, and what moved with it."""
    early = old.alarm < "1990"
    got = {}
    for name, t, path, usual in (
        (
            "1963 to 1989",
            old[early],
            old_path[old_path.index < "1990"],
            facts["old"]["any_day"]["1963 to 1989"],
        ),
        (
            "1990 to 2002",
            old[~early],
            old_path[old_path.index >= "1990"],
            facts["old"]["any_day"]["1990 to 2002"],
        ),
        ("2012 to 2021", new[new.payoff.notna()], new_path, facts["new"]["any_day"]),
    ):
        got[name] = {
            "alarms": len(t),
            "path": {
                int(k): {
                    "mean": float(path[k].mean()),
                    "se": float(path[k].std(ddof=1) / np.sqrt(path[k].notna().sum())),
                    "higher": float((path[k].dropna() > 0).mean()),
                    "any_day": usual[k],
                }
                for k in c.HORIZONS
            },
            "mean_path": [float(v) for v in path.mean()],
            "while_out": {
                "change_in_normal_moves": float((t.change / t.normal_move).mean()),
                "change_points": float(t.change.mean()),
                "further_points": float(t.further.median()),
                "share_higher_at_the_return": float((t.change > 0).mean()),
            },
            "states": {k: float(t[k].mean()) for k in BOTH_SAMPLES},
            "led_by_2y": float(t.led_by_2y.mean()),
        }
    return got


def build(ctx) -> dict:
    old, old_facts, old_path = old_sample(ctx)
    new, new_facts, new_path = new_sample(ctx)
    for name, frame in (("old", old), ("new", new)):
        frame.drop(columns=["a", "b"]).to_csv(
            c.DATA / f"failure_trips_{name}.csv", index=False, float_format="%.6f"
        )
    facts = {"old": old_facts, "new": new_facts}
    blank = no_memory_trips()
    income_part = {
        era: {
            "from_yield": float(old.loc[pick, "from_yield"].mean()),
            "from_income": float(old.loc[pick, "from_income"].mean()),
            "payoff": float(old.loc[pick, "payoff"].mean()),
        }
        for era, pick in (
            ("1963 to 1989", old.alarm < "1990"),
            ("1990 to 2002", old.alarm >= "1990"),
        )
    }
    early = old.alarm < "1990"
    calm = new.alarm != "2020-03-18"
    splits = {
        name: {
            "old": fed_by(old.payoff, old[name]) if name in BOTH_SAMPLES else None,
            "old_before_1990": fed_by(old.payoff[early], old.loc[early, name])
            if name in BOTH_SAMPLES
            else None,
            "new": fed_by(new.payoff, new[name]),
            "new_without_2020": fed_by(new.payoff[calm], new.loc[calm, name]),
            "expected": STATES[name][2],
        }
        for name in STATES
    }
    luck = {
        "old": best_by_luck(old.payoff, old[[*BOTH_SAMPLES, "led_by_2y"]]),
        "new": best_by_luck(new.payoff, new[[*STATES, "led_by_2y", "fed_buying"]]),
    }
    touched = new.payoff.isna() | ~np.isclose(
        new.payoff.fillna(0), new.payoff_with_known
    )
    groups = {
        "paid": new[~touched & (new.payoff > 0)],
        "lost": new[~touched & (new.payoff <= 0)],
        "in a known stretch": new[touched],
    }
    seen = new[new.payoff.notna()]
    return {
        "eras": eras(old, old_path, new, new_path, facts),
        "while_out": {
            "trips": len(seen),
            "paid": int((seen.payoff > 0).sum()),
            "paid_without_memory": float(blank["share_that_paid"] * len(seen)),
            "as_few_by_chance": float(
                stats.binom.cdf(
                    (seen.payoff > 0).sum(), len(seen), blank["share_that_paid"]
                )
            ),
            "never_higher": int((groups["lost"].further < 0.005).sum()),
            **{
                k: float(seen[k].mean())
                for k in ("change", "nominal_change", "breakeven_change")
            },
        },
        "book": book_numbers(ctx),
        "old_payoff_by_part": income_part,
        "old_payoff_by_session": old_facts["spans"],
        "old_held_a_year": old_facts["held_a_year"],
        "new_causes": new_facts["causes"],
        "scope": new_facts["scope"],
        "funds": new_facts["funds"],
        "splits": splits,
        "luck": luck,
        "no_memory": {k: v for k, v in blank.items() if k not in ("move", "sessions")},
        "winners_and_losers": {
            word: {
                "n": len(t),
                "payoff": float(t.payoff_with_known.mean()),
                "sessions": float(t.sessions.median()),
                "further_points": float(t.further.median()),
                "top_after": float(t.top_after.median()),
                "change_points": float(t.change.median()),
                "nominal_change": float(t.nominal_change.median()),
                "breakeven_change": float(t.breakeven_change.median()),
                "normal_move": float(t.normal_move.median()),
            }
            for word, t in groups.items()
        },
        "jumps_by_part": jumps_by_part(),
        "follow_up": follow_up(ctx, old, new),
    }


def main() -> None:
    ctx = c.build_context()
    got = build(ctx)
    SAVED.write_text(json.dumps(got, indent=2, default=float) + "\n")
    print(f"wrote {SAVED.relative_to(c.HERE)}")


if __name__ == "__main__":
    main()
