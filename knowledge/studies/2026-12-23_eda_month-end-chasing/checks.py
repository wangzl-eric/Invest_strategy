"""IDEA-114 EDA: the card's own analyses, as eda_plan.md fixes them (goal G290, 2026-12-24). Nothing has been run.

The descriptive checks read the past window (``ctx.past``) or dates only, and none pairs one month-end reading with the next.
Everything that pairs the past with what comes next is one of the two counted looks: its arithmetic is here (``look_one``, ``look_two``, ``decide``), ``run_looks.py`` runs it
on the lead's release, and the predictive checks below only read what that run saved.
The arithmetic is tested on made-up series in ``tests/unit/test_eda_idea114_checks.py``; no made-up number is a result.
"""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Dict, Iterable, List, Optional, Tuple

import numpy as np
import pandas as pd

from knowledge.shared.eda.checks import Outcome, eda_check

HERE = Path(__file__).resolve().parent
DETAIL = HERE / "p7_detail.json"  # what the two looks computed beside their statistic
START, END = pd.Timestamp("1963-01-02"), pd.Timestamp("2000-12-29")
W = 21  # sessions back and ahead
MONTH_END = (0,)
MID = (8, 9, 10, 11, 12)
DIP = (15, 16)  # where IDEA-070 was lowest
EARLY, LATE = (1963, 1981), (1982, 2000)
QUARTER_ENDS, YEAR_TURN = (3, 6, 9, 12), (11, 12, 1)
STRETCHES = ("first4", "middle", "k9_to_4", "last4", "month_after")
NW_MONTHS = 2
T_LINE = 1.65


# ---------------------------------------------------------------- the series and the reading days
def load_mom(settings=None) -> pd.Series:
    """The daily US momentum factor, 1963-01-02 to 2000-12-29, on the day each return belongs to."""
    from alpha_research.quant_data import research
    from knowledge.shared.eda.data import cutoff

    long = research.load(
        "french_daily", ["Mom"], START, END, cutoff(), settings=settings
    )
    s = long.set_index("reference_date")["value"].sort_index().astype(float)
    s.index = pd.DatetimeIndex(s.index)
    return clip(s.rename("Mom"))


def clip(ret: pd.Series) -> pd.Series:
    """1963 to 2000 only, one row a session."""
    ret = ret.loc[START:END]
    if not len(ret) or ret.index.has_duplicates or ret.isna().any():
        raise ValueError("Mom: empty, repeated or missing days in 1963-2000")
    return ret


def past_table(ret: pd.Series) -> pd.DataFrame:
    """One row a session: its place in the month and what the factor earned up to it. Nothing after it."""
    m = np.log1p(ret)
    month = pd.Series(m.index.to_period("M"), index=m.index)
    place = m.groupby(month).cumcount()
    size = m.groupby(month).transform("size")
    by_month = m.groupby(month).sum()
    before = (month - 1).map(by_month)
    running = m.groupby(month).cumsum()
    k = size - 1 - place
    # sessions of the 21-session window inside the last completed month, from the dates alone: the running month is
    # complete on its last session, before that it is the month before
    size_before = (month - 1).map(m.groupby(month).size())
    shared = (W - 1 - place).clip(lower=0).clip(upper=size_before)
    shared = shared.where(k > 0, (place + 1).clip(upper=W))
    return pd.DataFrame(
        {
            "month": month,
            "k": k,
            "place": place + 1,
            "P": m.rolling(W).sum(),
            "shared": shared / W,
            "C": before,
            "B": running,
            "vol63": m.rolling(63).std(),
            "P252": m.rolling(252).sum(),
        }
    )


def next_table(ret: pd.Series) -> pd.DataFrame:
    """``past_table`` with the returns that follow: inside a counted look only."""
    d = past_table(ret)
    m = np.log1p(ret).to_numpy()
    cum = np.concatenate([[0.0], np.cumsum(m)])
    n, i = len(m), np.arange(len(m))
    full = i + W < n
    ahead = np.minimum(i + W, n - 1)
    d["N"] = np.where(full, cum[ahead + 1] - cum[i + 1], np.nan)
    d["N_skip"] = np.where(full, cum[ahead + 1] - cum[np.minimum(i + 2, n)], np.nan)
    d["R"] = cum[np.minimum(i + d["k"].to_numpy(), n - 1) + 1] - cum[i + 1]
    column = np.array([STRETCHES.index(s) for s in stretch_of(d)])
    number = d.index.year.to_numpy() * 12 + d.index.month.to_numpy()
    parts = np.zeros((n, len(STRETCHES)))
    for t in np.flatnonzero((d["k"] == 0).to_numpy() & full):
        j = np.arange(t + 1, t + W + 1)
        inside = number[j] == number[t] + 1
        where = np.where(inside, column[j], STRETCHES.index("month_after"))
        np.add.at(parts[t], where, m[j])
    return d.join(pd.DataFrame(parts, index=d.index, columns=list(STRETCHES)))


def stretch_of(d: pd.DataFrame) -> np.ndarray:
    """Where a session lies in its month: the first four, k = 9 to 4, the last four, or the middle."""
    k, place = d["k"].to_numpy(), d["place"].to_numpy()
    return np.select(
        [place <= 4, k <= 3, k <= 9], ["first4", "last4", "k9_to_4"], default="middle"
    )


def predicted_share(k) -> np.ndarray:
    """The story's slope with ``k`` sessions left, as a share of the month-end one (plan section 2)."""
    k = np.asarray(k, float)
    return (k**2 + (W - k) ** 2) / W**2


# ---------------------------------------------------------------- slopes, a month as one observation
def ols_by_month(
    y: pd.Series, x: pd.DataFrame, month: pd.Series
) -> Tuple[np.ndarray, pd.DataFrame]:
    """OLS with an intercept. Returns the slopes and, per calendar month, each slope's summed error terms."""
    X = np.column_stack([np.ones(len(x)), x.to_numpy(float)])
    inv = np.linalg.inv(X.T @ X)
    beta = inv @ X.T @ y.to_numpy(float)
    e = y.to_numpy(float) - X @ beta
    terms = pd.DataFrame((X * e[:, None]) @ inv, columns=["const", *x.columns])
    return beta[1:], terms.groupby(month.to_numpy()).sum().drop(columns="const")


def se_months(terms: pd.Series) -> float:
    """Newey-West over consecutive calendar months (Bartlett, two lags); a month without a reading counts as 0."""
    grid = pd.period_range(terms.index.min(), terms.index.max(), freq="M")
    v = terms.reindex(grid, fill_value=0.0).to_numpy()
    s = v @ v
    for lag in range(1, NW_MONTHS + 1):
        s += 2 * (1 - lag / (NW_MONTHS + 1)) * (v[lag:] @ v[:-lag])
    return float(np.sqrt(max(s, 0.0)))


def _entry(b: float, terms: pd.Series, n: int) -> Dict[str, float]:
    se = se_months(terms)
    return {
        "b": float(b),
        "se": se,
        "t": float(b / se) if se > 0 else np.nan,
        "n": int(n),
    }


def group_slope(
    d: pd.DataFrame, rows: pd.Series, y: str = "N", ranks: bool = False
) -> Tuple[Dict[str, float], pd.Series]:
    """Slope of ``y`` on the past 21 sessions over ``rows``, own intercept; in ranks it is the Spearman correlation."""
    g = d.loc[rows & d["P"].notna() & d[y].notna(), ["P", y, "month"]]
    if ranks:
        z = g[["P", y]].rank()
        g = g.assign(**{c: (z[c] - z[c].mean()) / z[c].std() for c in ("P", y)})
    b, terms = ols_by_month(g[y], g[["P"]], g["month"])
    return _entry(b[0], terms["P"], len(g)), terms["P"]


def slope_gap(
    d: pd.DataFrame,
    keep: Optional[pd.Series] = None,
    y: str = "N",
    ranks: bool = False,
) -> Dict[str, Dict[str, float]]:
    """Month-end slope, mid-month slope and their difference, on the readings ``keep`` lets through."""
    keep = pd.Series(True, index=d.index) if keep is None else keep
    end, te = group_slope(d, keep & d["k"].isin(MONTH_END), y, ranks)
    mid, tm = group_slope(d, keep & d["k"].isin(MID), y, ranks)
    diff = _entry(end["b"] - mid["b"], te.sub(tm, fill_value=0.0), end["n"] + mid["n"])
    return {"end": end, "mid": mid, "diff": diff}


# ---------------------------------------------------------------- the two looks and the rule
def look_one(ret: pd.Series, ranks: bool = False) -> Dict[str, Any]:
    """P7-1 and everything the plan reports under its count. ``ranks`` is set by ``equal_ruler`` before the look."""
    d = next_table(clip(ret))
    year, cal = d.index.year, pd.Series(d.index.month, index=d.index)
    d_all = slope_gap(d, ranks=ranks)
    near = pd.Series(False, index=d.index)
    neighbours = {}
    for name, rows in {
        "k2": d["k"] == 2,
        "k1": d["k"] == 1,
        "first": d["place"] == 1,
        "second": d["place"] == 2,
    }.items():
        neighbours[name] = group_slope(d, rows, ranks=ranks)[0]
        near |= rows
    ends = d[(d["k"] == 0) & d["P"].notna() & d["N"].notna()]
    at_end = pd.Series(d.index.isin(ends.index), index=d.index)
    parts = {s: group_slope(d, at_end, s)[0] for s in STRETCHES}
    raw_end = group_slope(d, at_end)[0]["b"]
    worst = ends.nsmallest(10, "N")
    wild = ends["vol63"] > ends["vol63"].quantile(0.8)
    calm_wild = {
        name: group_slope(d, pd.Series(d.index.isin(ends.index[mask]), index=d.index))[
            0
        ]
        for name, mask in {
            "wild": wild,
            "calm": ends["vol63"].notna() & ~wild,
        }.items()
    }
    pay = np.log1p(clip(ret)).groupby(stretch_of(d)).mean()
    early = slope_gap(d, _years(year, EARLY, d.index), ranks=ranks)
    late = slope_gap(d, _years(year, LATE, d.index), ranks=ranks)
    return {
        "ranks_lead": bool(ranks),
        **d_all,
        "k15_16": group_slope(d, d["k"].isin(DIP), ranks=ranks)[0],
        "curve": [
            {
                "k": k,
                "predicted_share": float(predicted_share(k)),
                **group_slope(d, d["k"] == k, ranks=ranks)[0],
            }
            for k in range(0, 21)
            if (d["k"] == k).sum() >= 24
        ],
        "neighbours": neighbours,
        "neighbours_mean": float(np.mean([v["b"] for v in neighbours.values()])),
        "other_ruler": slope_gap(d, ranks=not ranks),
        "early": early,
        "late": late,
        "late_minus_early": halves_gap(early["diff"], late["diff"]),
        "no_quarter_ends": slope_gap(d, ~cal.isin(QUARTER_ENDS), ranks=ranks),
        "no_year_turn": slope_gap(d, ~cal.isin(YEAR_TURN), ranks=ranks),
        "skip_first": slope_gap(d, y="N_skip", ranks=ranks),
        "stretches": parts,
        "first4_share": (parts["first4"]["b"] / raw_end if raw_end > 0 else None),
        "pay_by_stretch": {k: float(v) for k, v in pay.items()},
        "worst_ten": {
            "dates": [str(x.date()) for x in worst.index],
            "after_winning": int((worst["P"] > 0).sum()),
            "winning_share": float((ends["P"] > 0).mean()),
        },
        "by_volatility": calm_wild,
    }


def halves_gap(early: Dict[str, float], late: Dict[str, float]) -> Dict[str, float]:
    """The later half's difference minus the earlier half's; the two squared standard errors are added."""
    b, se = late["b"] - early["b"], float(np.hypot(early["se"], late["se"]))
    return {"b": b, "se": se, "t": b / se if se > 0 else np.nan}


def _years(year: Iterable[int], span: Tuple[int, int], index) -> pd.Series:
    y = np.asarray(year)
    return pd.Series((y >= span[0]) & (y <= span[1]), index=index)


def look_two(ret: pd.Series) -> Dict[str, Any]:
    """P7-2: in mid-month, the completed month against the running one, for the rest of the month."""
    d = next_table(clip(ret))
    g = d[d["k"].isin(MID)].dropna(subset=["C", "B", "R"])
    b, terms = ols_by_month(g["R"], g[["C", "B"]], g["month"])
    return {
        "completed": _entry(b[0], terms["C"], len(g)),
        "running": _entry(b[1], terms["B"], len(g)),
        "diff": _entry(b[0] - b[1], terms["C"] - terms["B"], len(g)),
    }


def read_dip(one: Dict[str, Any]) -> str:
    """What the days with 15 and 16 sessions left say (plan section 5)."""
    b, t = one["k15_16"]["b"], one["k15_16"]["t"]
    if b > 0 and t >= T_LINE:
        return "clearly above zero: the story's sign; IDEA-070's dip is not seen here"
    if b > 0:
        return "the story's sign, not clearly above zero"
    if t <= -T_LINE:
        return (
            "clearly below zero: the dip repeats on other data and this payer does "
            "not explain it"
        )
    return "zero or below, not clearly: the story's curve is not there"


def second_look(one: Dict[str, Any], two: Dict[str, Any]) -> Tuple[str, str]:
    """``support``, ``silent`` (no support, but the response was over by mid-month) or ``none``."""
    c, r = two["completed"], two["running"]
    if c["b"] > 0 and c["b"] > r["b"]:
        return "support", "completed month above zero and above the running month"
    silent = abs(c["b"]) <= c["se"] and abs(r["b"]) <= r["se"]
    share = one["first4_share"]
    if silent and share is not None and share > 0.5:
        return (
            "silent",
            "no support: both slopes silent, most of the month-end slope in the first four "
            "sessions; a yes rests on P7-1 alone",
        )
    return "none", "no support from the second look"


# the fixed sentences for IDEA-070 (plan section 5)
RECORD = {
    "no carry-over": "No month-end carry-over in this factor, so the reading-day question is not answered here.",
    "no support": "No support for a month-end effect on independent years (single stocks, 1963-2000).",
    "recency": "Carry-over follows recency.",
    "narrow": "Not supported; the month-end gap stays unexplained and no rule may rest on it.",
    "go on": "The calendar reading has support on independent years (single stocks, 1963-2000); "
    "this is no trade and changes no rule.",
}


def decide(one: Dict[str, Any], two: Dict[str, Any]) -> Dict[str, Any]:
    """The rule of plan section 5: close is read first, then go on, and everything else is narrow."""
    d1, end, mid = one["diff"], one["end"], one["mid"]
    early, late = one["early"], one["late"]
    neighbours = one["neighbours_mean"] > mid["b"]
    close = {
        "difference or month-end slope not above zero": d1["b"] <= 0 or end["b"] <= 0,
        "neighbour days do not support it": not neighbours,
        "running month clearly better": two["diff"]["b"] < 0
        and two["diff"]["t"] <= -T_LINE,
    }
    state, _ = second_look(one, two)
    go = {
        "difference above zero, t 1.65 or more": d1["b"] > 0 and d1["t"] >= T_LINE,
        "month-end slope above zero": end["b"] > 0,
        "slope at 15 and 16 left above zero": one["k15_16"]["b"] > 0,
        "mid-month slope not negative": mid["b"] >= 0,
        "second look supports it, or is silent with an early response": state
        in ("support", "silent"),
        "above zero in 1982-2000": late["diff"]["b"] > 0 and late["end"]["b"] > 0,
        "larger in 1982-2000 than in 1963-1981": late["diff"]["b"] > early["diff"]["b"],
        "neighbour days above mid-month": neighbours,
        "holds without quarter-ends": one["no_quarter_ends"]["diff"]["b"] > 0,
        "holds without November to January": one["no_year_turn"]["diff"]["b"] > 0,
        "month-end slope with the first session left out": one["skip_first"]["end"]["b"]
        > 0,
    }
    if any(close.values()):
        say = []
        if end["b"] <= 0:
            say.append(RECORD["no carry-over"])
        elif d1["b"] <= 0 or not neighbours:
            say.append(RECORD["no support"])
        if close["running month clearly better"]:
            say.append(RECORD["recency"])
        why = [k for k, v in close.items() if v]
        return {"verdict": "close", "why": why, "record": " ".join(say)}
    if all(go.values()):
        return {"verdict": "go on", "why": list(go), "record": RECORD["go on"]}
    why = [k for k, v in go.items() if not v]
    return {"verdict": "narrow", "why": why, "record": RECORD["narrow"]}


# ---------------------------------------------------------------- context, standard panels
def build_context(settings=None) -> SimpleNamespace:
    ret = load_mom(settings)
    detail = json.loads(DETAIL.read_text()) if DETAIL.exists() else None
    return SimpleNamespace(ret=ret, past=past_table(ret), looks=detail)


def _group(past: pd.DataFrame, ks: Iterable[int]) -> pd.DataFrame:
    return past[past["k"].isin(list(ks)) & past["P"].notna()]


def panel_p1(ctx) -> Dict[str, Any]:
    """Sessions a month and a year, weekdays without a value, the ten largest days, readings per group."""
    idx = ctx.ret.index
    weekdays = pd.bdate_range(idx[0], idx[-1])
    absent = weekdays.difference(idx)
    big = ctx.ret.abs().nlargest(10).index
    return {
        "sessions_per_month": ctx.past.groupby("month").size().value_counts(),
        "sessions_per_year": ctx.ret.groupby(idx.year).size(),
        "weekdays_absent_per_year": pd.Series(absent.year).value_counts().sort_index(),
        "largest_days": ctx.ret.loc[big],
        "readings": {
            "month_end": len(_group(ctx.past, MONTH_END)),
            "k15_16": len(_group(ctx.past, DIP)),
            "mid": len(_group(ctx.past, MID)),
        },
    }


def panel_p4(ctx) -> pd.DataFrame:
    """By decade, month-end readings: past-month return and share of winning months. No month meets the next one."""
    g = _group(ctx.past, MONTH_END)
    win = g["P"] > 0
    decade = g.index.year // 10 * 10
    return pd.DataFrame(
        {
            "months": g.groupby(decade).size(),
            "mean_past_month": g["P"].groupby(decade).mean(),
            "winning_share": win.groupby(decade).mean(),
        }
    )


def panel_p8(ctx) -> Dict[str, float]:
    """How often the past month and the factor's past year have the same sign at month-end."""
    g = _group(ctx.past, MONTH_END).dropna(subset=["P252"])
    same = np.sign(g["P"]) == np.sign(g["P252"])
    return {
        "n": len(g),
        "same_sign": float(same.mean()),
        "year_positive": float((g["P252"] > 0).mean()),
    }


# ---------------------------------------------------------------- the rows of plan section 3
@eda_check(
    link="who",
    implication="fund clients became large holders within the sample",
    refuted_if="already known from a published table; it fixes the halves and decides nothing",
)
def fund_share(ctx):
    return Outcome(
        "holds",
        {"share_1980": 0.046, "share_1982": 0.050, "share_2000": 0.244},
        "published (French 2008, Table I), not computed here",
    )


@eda_check(
    link="pressure",
    implication="the groups of days see the completed month to different degrees (calendar only)",
    refuted_if="more than 0.8 of the mid-month window in the completed month: the groups do not differ, no look is run",
)
def overlap_with_month(ctx):
    r = {
        name: float(_group(ctx.past, ks)["shared"].mean())
        for name, ks in {"month_end": MONTH_END, "k15_16": DIP, "mid": MID}.items()
    }
    return Outcome(
        "refuted" if r["mid"] > 0.8 else "holds",
        r,
        "sessions counted from the dates; no fund flow is read, so the pressure itself is untested",
    )


@eda_check(
    link="trace",
    implication="the past 21 sessions are equally spread out at month-end and in mid-month",
    refuted_if="standard deviations more than 25% apart: the rank version is then the statistic",
)
def equal_ruler(ctx):
    end, mid = _group(ctx.past, MONTH_END)["P"], _group(ctx.past, MID)["P"]
    gap = abs(float(end.std() / mid.std()) - 1)
    status = "holds" if gap <= 0.10 else "refuted" if gap > 0.25 else "undecided"
    return Outcome(
        status,
        {
            "sd_month_end": float(end.std()),
            "sd_mid": float(mid.std()),
            "gap": gap,
            "skew_month_end": float(end.skew()),
            "skew_mid": float(mid.skew()),
            "largest_month_end": [round(v, 4) for v in end.abs().nlargest(10)],
            "largest_mid": [round(v, 4) for v in mid.abs().nlargest(10)],
        },
    )


def _saved(ctx, look: str) -> Optional[Dict[str, Any]]:
    return (getattr(ctx, "looks", None) or {}).get(look)


NOT_RUN = Outcome("undecided", {}, "the counted look has not been run")


@eda_check(
    link="returns",
    implication="carry-over is stronger read at month-end than in mid-month (P7-1)",
    refuted_if="difference zero or negative",
    tier="predictive",
)
def month_end_against_mid(ctx):
    one = _saved(ctx, "P7-1")
    if one is None:
        return NOT_RUN
    b, t = one["diff"]["b"], one["diff"]["t"]
    status = "refuted" if b <= 0 else "holds" if t >= T_LINE else "undecided"
    return Outcome(
        status,
        {"b_end": one["end"]["b"], "b_mid": one["mid"]["b"], "diff": b, "t": t},
    )


@eda_check(
    link="trace",
    implication="with 15 and 16 sessions left the slope is above zero, about 0.6 of the month-end one (P7-1)",
    refuted_if="zero or negative, as IDEA-070's dip",
    tier="predictive",
)
def dip_15_16(ctx):
    one = _saved(ctx, "P7-1")
    if one is None:
        return NOT_RUN
    s = one["k15_16"]
    return Outcome(
        "holds" if s["b"] > 0 else "refuted",
        {"b": s["b"], "t": s["t"], "n": s["n"]},
        read_dip(one),
    )


@eda_check(
    link="trace",
    implication="the completed month matters, the running month less (P7-2)",
    refuted_if="the running month's slope at least as large",
    tier="predictive",
)
def completed_against_running(ctx):
    one, two = _saved(ctx, "P7-1"), _saved(ctx, "P7-2")
    if one is None or two is None:
        return NOT_RUN
    state, how = second_look(one, two)
    against = two["diff"]["b"] <= 0 and state == "none"
    return Outcome(
        "holds" if state == "support" else "refuted" if against else "undecided",
        {
            "completed": two["completed"]["b"],
            "running": two["running"]["b"],
            "t_diff": two["diff"]["t"],
            "first4_share": one["first4_share"],
        },
        how,
    )


@eda_check(
    link="failure:not measurable (clients stop acting by the month)",
    implication="fund clients pay, so the difference is larger in 1982-2000 than in 1963-1981 (inside P7-1)",
    refuted_if="clearly stronger in 1963-1981 (gap between the halves at t -1.65 or lower): the payer named is wrong",
    tier="predictive",
)
def flow_data(ctx):
    one = _saved(ctx, "P7-1")
    if one is None:
        return NOT_RUN
    a, b, gap = one["early"]["diff"], one["late"]["diff"], one["late_minus_early"]
    status = "undecided"
    if gap["t"] <= -T_LINE:
        status = "refuted"
    elif gap["t"] >= T_LINE and b["b"] > 0:
        status = "holds"
    return Outcome(
        status,
        {
            "early": a["b"],
            "t_early": a["t"],
            "late": b["b"],
            "t_late": b["t"],
            "late_minus_early": gap["b"],
            "t_gap": gap["t"],
        },
        "no daily fund flows in the lake; the halves are the only trace and do not identify the payer",
    )


@eda_check(
    link="failure:bear_rebound",
    implication="the worst next months do not gather after winning months (inside P7-1)",
    refuted_if="more of the ten worst follow a winning month than winning months occur",
    tier="predictive",
)
def loser_rebound(ctx):
    one = _saved(ctx, "P7-1")
    if one is None:
        return NOT_RUN
    w = one["worst_ten"]
    more = w["after_winning"] / 10 > w["winning_share"]
    return Outcome(
        "refuted" if more else "holds",
        {"after_winning": w["after_winning"], "winning_share": w["winning_share"]},
        ", ".join(w["dates"]),
    )


@eda_check(
    link="failure:high_vol",
    implication="carry-over is weaker when the factor itself is wild (inside P7-1)",
    refuted_if="nothing: it sizes the failure",
    tier="predictive",
)
def restless_factor(ctx):
    one = _saved(ctx, "P7-1")
    if one is None:
        return NOT_RUN
    v = one["by_volatility"]
    return Outcome(
        "undecided",
        {
            "wild": v["wild"]["b"],
            "t_wild": v["wild"]["t"],
            "calm": v["calm"]["b"],
            "t_calm": v["calm"]["t"],
            "n_wild": v["wild"]["n"],
        },
        "a size only, nothing refutes or confirms it; the factor's own 63-session volatility, top fifth of month-ends; not the VIX",
    )


@eda_check(
    link="failure:post_2021",
    implication="known and traded, the effect fades",
    refuted_if="cannot be seen here: nothing after 2000 is read",
)
def after_publication(ctx):
    return Outcome("undecided", {}, "outside the window, not read")


def decision(ctx) -> Optional[Dict[str, Any]]:
    one, two = _saved(ctx, "P7-1"), _saved(ctx, "P7-2")
    return None if one is None or two is None else decide(one, two)


__all__: List[str] = ["build_context", "decide", "look_one", "look_two"]
