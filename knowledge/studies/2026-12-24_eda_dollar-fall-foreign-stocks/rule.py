"""IDEA-116: the one rule of eda_plan.md and the numbers that decide it (goal G297, 2026-12-24).

Pure functions on tables that are handed in: nothing here reads a file. Every fixed choice of the plan is a constant
below; changing one is a new decision and a new counted try.

A row is a calendar month. The switch of row t is known at the end of month t and is paired with the return of row t+1.
"""

from __future__ import annotations

from typing import Callable, Dict, Optional, Sequence

import numpy as np
import pandas as pd

from knowledge.shared.eda.stats import ols_hac

LOOK_BACK = pd.Timedelta(days=91)  # 13 weeks
MIN_AGE = pd.Timedelta(days=10)  # the Wednesday must be at least this old
FALLBACK = pd.Timedelta(
    days=6
)  # no value that day: the nearest within this many days before
WEDNESDAY = 2
LAGS = (6, 19)  # Newey-West, both; the smaller t counts
T_LINE = 1.65
GAIN_LINE = 0.024  # a year, after costs
CUT = 24  # months in a row that may be left out
NAMED_CUT = (pd.Period("1985-03", "M"), pd.Period("1987-12", "M"))
HALF = 0.5
US = "US"


class EarlyDate(ValueError):
    """The switch would use a dollar value before it was released, or a series dated on the wrong day."""


# ------------------------------------------------------------------------------------------------------- the switch
def value_on(index: pd.Series, day: pd.Timestamp) -> tuple:
    """The value of ``day``, or the nearest one within the six days before: ``(its date, value)``, or ``(None, nan)``."""
    held = index.loc[day - FALLBACK : day]
    return (held.index[-1], float(held.iloc[-1])) if len(held) else (None, float("nan"))


def last_wednesday(day: pd.Timestamp) -> pd.Timestamp:
    """The last Wednesday at least ten days before ``day``."""
    latest = day - MIN_AGE
    return latest - pd.Timedelta(days=(latest.day_of_week - WEDNESDAY) % 7)


def switch(
    index: pd.Series,
    decision_days: Sequence[pd.Timestamp],
    available: Callable[[pd.DatetimeIndex], pd.DatetimeIndex],
) -> pd.DataFrame:
    """1 = the dollar fell over 13 weeks (hold the five), 0 = it rose or did not move (hold the US), one row a month.

    No value on the Wednesday or 13 weeks before it: the switch stays where it was (``fresh`` is False). Before the first
    pair of values it is blank. ``available`` gives the first day a value could be used; a value used earlier raises.
    """
    index = index.dropna().sort_index()
    rows, held = {}, float("nan")
    for day in pd.DatetimeIndex(decision_days):
        wed = last_wednesday(day)
        used, now = value_on(index, wed)
        _, before = value_on(index, wed - LOOK_BACK)
        fresh = bool(np.isfinite(now) and np.isfinite(before))
        if fresh:
            if available(pd.DatetimeIndex([used]))[0] > day:
                raise EarlyDate(
                    f"the value of {used.date()} was not out on {day.date()}"
                )
            held = float(now < before)
        rows[day.to_period("M")] = {"S": held, "fresh": fresh}
    return pd.DataFrame.from_dict(rows, orient="index")


def on_wednesdays(index: pd.Series) -> pd.Series:
    """A weekly index must be dated on Wednesdays: one shifted by a day is refused."""
    off = int((index.index.day_of_week != WEDNESDAY).sum())
    if off:
        raise EarlyDate(f"{off} dates of the weekly dollar index are not a Wednesday")
    return index


def price_switch(d: pd.Series) -> pd.Series:
    """The simple rule look 1 has to beat: 1 when the five beat the US over the last three months (sum of D)."""
    m3 = d.rolling(3).sum()
    return (m3 > 0).astype(float).where(m3.notna())


def spells(s: pd.Series) -> Dict[str, float]:
    """Counts of the switch and nothing else: no return is read."""
    s = s.dropna()
    turns = int((s.diff().dropna() != 0).sum())
    run = s.groupby((s.diff() != 0).cumsum()).size()
    return {
        "months": len(s),
        "share_foreign": float(s.mean()),
        "switches": turns,
        "spells": len(run),
        "median_spell": float(run.median()),
        "one_month_spells": int((run == 1).sum()),
    }


# -------------------------------------------------------------------------------------------------- the two equations
def sample(
    d: pd.Series, u: pd.Series, s: pd.Series, c: Optional[pd.Series] = None
) -> pd.DataFrame:
    """One row per return month t+1: D and U of that month, everything else as known at the end of month t.

    ``c`` (the gap in short rates at the end of t) switches on the columns of equation (2). ``M12`` is the sum of D over
    the last twelve months without the latest one, eleven terms.
    """
    known = pd.DataFrame({"S": s})
    if c is not None:
        known["M3"] = d.rolling(3).sum()
        known["M12"] = d.shift(1).rolling(11).sum()
        known["U_last"] = u
        known["C"] = c
    known.index = known.index + 1
    return pd.DataFrame({"D": d, "U": u}).join(known, how="inner")


def fit(rows: pd.DataFrame, columns: Sequence[str] = ("S", "U")) -> Dict[str, float]:
    """b, its smaller t of the two error corrections, and the other slopes. The constant is not returned."""
    r = rows[["D", *columns]].dropna()
    if len(r) <= len(columns) + 1 or r["S"].nunique() < 2:
        return {"b": float("nan"), "t": float("nan"), "n": len(r)}
    x = np.column_stack([np.ones(len(r)), r[list(columns)]])
    fits = {lag: ols_hac(r["D"].to_numpy(), x, lags=lag) for lag in LAGS}
    out: Dict[str, float] = {"n": len(r), "b": float(fits[LAGS[0]]["beta"][1])}
    for lag, f in fits.items():
        out[f"t_{lag}"] = float(f["beta"][1] / f["se"][1])
    out["t"] = min(out[f"t_{lag}"] for lag in LAGS)
    for i, name in enumerate(columns):
        if name != "S":
            out[f"slope_{name}"] = float(fits[LAGS[0]]["beta"][i + 1])
    return out


def gain(rows: pd.DataFrame, b: float) -> float:
    """What the switch adds in a year at the same US stock risk, against a fixed mix of the same average: 12 w (1-w) b."""
    w = float(rows["S"].mean())
    return 12 * w * (1 - w) * b


def cost_a_year(
    s: pd.Series, totals: pd.DataFrame, one_way_bp: Dict[str, float]
) -> float:
    """Trading cost a year of holding the five in equal parts (S = 1) or the US (S = 0), rebalanced monthly.

    ``totals``: total returns, one column per holding, the US one named ``US``; ``s`` is indexed by the month of the RETURN.
    The first purchase is not charged; the fixed mix it is held against is not credited with its own costs.
    """
    five = [c for c in totals.columns if c != US]
    fee = pd.Series(one_way_bp).reindex(totals.columns) / 1e4
    if fee.isna().any():
        raise ValueError("a holding has no cost")
    paid, held = [], None
    for month, state in s.items():
        target = pd.Series(0.0, index=totals.columns)
        if state == 1:
            target[five] = 1 / len(five)
        else:
            target[US] = 1.0
        if held is not None:
            paid.append(float(((target - held).abs() * fee).sum()))
        grown = target * (1 + totals.loc[month])
        held = grown / grown.sum()
    return 12 * float(np.sum(paid)) / len(s)


def slope(rows: pd.DataFrame) -> float:
    """b of equation (1) alone, blank when the switch takes one side only."""
    if rows["S"].nunique() < 2:
        return float("nan")
    x = np.column_stack([np.ones(len(rows)), rows["S"], rows["U"]])
    return float(np.linalg.lstsq(x, rows["D"].to_numpy(), rcond=None)[0][1])


def without(rows: pd.DataFrame, first: pd.Period, last: pd.Period) -> pd.DataFrame:
    return rows[(rows.index < first) | (rows.index > last)]


def smallest_b(rows: pd.DataFrame, months: int = CUT) -> float:
    """The smallest b left when any ``months`` calendar months in a row are taken out; blank if one cut leaves no b."""
    starts = pd.period_range(rows.index[0], rows.index[-1] - months + 1, freq="M")
    b = [slope(without(rows, m, m + months - 1)) for m in starts]
    return float(np.min(b))  # a nan stays a nan and fails the condition


# ------------------------------------------------------------------------------------------------------- the verdicts
def look_one(
    d: pd.Series,
    u: pd.Series,
    s: pd.Series,
    totals: pd.DataFrame,
    one_way_bp: Dict[str, float],
) -> dict:
    """Look 1, the veto on the seen years. ``go_on`` is True only when both of the plan's conditions hold."""
    p = price_switch(d)
    both = sample(d, u, s).join(sample(d, u, p)[["S"]].rename(columns={"S": "P"}))
    both = both.dropna()
    out = {}
    for name, col in (("dollar_rule", "S"), ("price_rule", "P")):
        rows = both[["D", "U"]].assign(S=both[col])
        f = fit(rows)
        g = gain(rows, f["b"])
        k = cost_a_year(rows["S"], totals, one_way_bp)
        out[name] = {**f, **spells(rows["S"]), "gain": g, "cost": k, "gain_net": g - k}  # fmt: skip
    a, z = out["dollar_rule"]["gain_net"], out["price_rule"]["gain_net"]
    out["conditions"] = {"above_zero_after_costs": bool(a > 0), "better_than_price_rule": bool(a > z)}  # fmt: skip
    out["go_on"] = all(out["conditions"].values())
    out["first_return"], out["last_return"] = str(both.index[0]), str(both.index[-1])
    return out


CONTROLS = ("S", "U", "M3", "M12", "U_last", "C")


def look_two(
    d: pd.Series,
    u: pd.Series,
    s: pd.Series,
    c: pd.Series,
    totals: pd.DataFrame,
    one_way_bp: Dict[str, float],
) -> dict:
    """Look 2, the one that counts: the four conditions of the plan, ``yes`` only when all four hold.

    What is returned is all that may be printed or saved: slopes, t values, counts, the yearly gain and its cost.
    """
    rows = sample(d, u, s).dropna()
    f1 = fit(rows)
    b, g = f1["b"], gain(rows, f1["b"])
    k = cost_a_year(rows["S"], totals, one_way_bp)
    full = sample(d, u, s, c).dropna()
    f2 = fit(full, CONTROLS)
    any_24, named = smallest_b(rows), slope(without(rows, *NAMED_CUT))
    conditions = {
        "1_b_above_zero_and_t": bool(b > 0 and f1["t"] >= T_LINE),
        "2_gain_after_costs": bool(g - k >= GAIN_LINE),
        "3_no_single_stretch": bool(
            b > 0 and min(any_24, named) > 0 and min(any_24, named) >= HALF * b
        ),
        "4_not_price_trend_or_rates": bool(b > 0 and f2["b"] > 0 and f2["b"] >= HALF * b),  # fmt: skip
    }
    if not np.isfinite(any_24) or not np.isfinite(named):
        conditions["3_no_single_stretch"] = False
    return {
        "equation_1": f1,
        **{k_: v for k_, v in spells(rows["S"]).items() if k_ != "months"},
        "gain": g,
        "cost": k,
        "gain_net": g - k,
        "smallest_b_without_any_24_months": any_24,
        "b_without_1985_03_to_1987_12": named,
        "equation_2": f2,
        "b_of_equation_1_on_the_months_of_equation_2": fit(full)["b"],
        "conditions": conditions,
        "yes": all(conditions.values()),
        "first_return": str(rows.index[0]),
        "last_return": str(rows.index[-1]),
    }
