"""What funds and producers did DURING the months in which SPY and IEF both fell (goal G315, joint_falls_plan.md).

Written 2026-12-28 before any data run. No commodity price is read, and no position is set against a price that comes
after it could be used: the change of positions between two report days stands beside the returns between the same two days
(repaired 2026-12-28, see the last section of the plan).

    python knowledge/studies/2026-12-27_eda_hurried-funds/joint_falls.py     # writes tables/joint_falls.json
"""

from __future__ import annotations

import json
from importlib import import_module
from pathlib import Path
from typing import Mapping, Sequence

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
FIRST, LAST = pd.Period("2010-06", "M"), pd.Period("2021-12", "M")
PRICES_FROM, PRICES_TO = "2010-05-20", "2021-12-31"
MIN_REPORTS, MIN_MARKETS, LINE, ONE_YEAR = 4, 3, 0.25, 2013


def both_fell(monthly: pd.DataFrame) -> pd.Series:
    """True where both columns are below zero; a missing return is an error, never a guess."""
    if monthly.isna().any().any():
        raise ValueError("a month without a return")
    return (monthly < 0).all(axis=1)


def month_changes(x: pd.DataFrame, size: pd.DataFrame) -> pd.DataFrame:
    """$Z$ per month (rows) and market: the month's summed change over the usual week known before its first report
    times the root of the number of reports. NaN unless every report of the month has a change and there are four.
    """
    month = x.index.to_period("M")
    n = pd.Series(1, index=x.index).groupby(month).sum()
    total = x.groupby(month).sum(min_count=1)
    whole = (
        x.notna().groupby(month).sum().eq(n, axis=0)
        & (n >= MIN_REPORTS).to_numpy()[:, None]
    )
    first = size.groupby(month).nth(0)
    first.index = first.index.to_period("M")
    return (total / first.mul(np.sqrt(n), axis=0)).where(whole)


def class_table(z: pd.DataFrame, classes: Mapping[str, Sequence[str]]) -> pd.DataFrame:
    """Mean of each class per month (at least three markets) and ``all``, the mean of the four."""
    out = pd.DataFrame(
        {
            c: z[ms].mean(axis=1).where(z[ms].notna().sum(axis=1) >= MIN_MARKETS)
            for c, ms in classes.items()
        }
    )
    out["all"] = out.mean(axis=1, skipna=False)
    return out


def taken_by(z: pd.DataFrame, other: pd.DataFrame) -> float:
    """Minus the sum of sign(Z) times the other group's change, over the sum of |Z|."""
    ok = z.notna() & other.notna()
    return float(
        -(np.sign(z) * other).where(ok).sum().sum() / z.abs().where(ok).sum().sum()
    )


def reading(inside: pd.Series, outside: pd.Series) -> str:
    classes = [c for c in inside.index if c != "all"]
    if inside["all"] <= -LINE and sum(inside[c] < outside[c] for c in classes) >= 3:
        return "funds left commodities"
    if inside["all"] >= LINE and sum(inside[c] > outside[c] for c in classes) >= 3:
        return "funds bought"
    return "no clear side"


def table(
    fund: pd.DataFrame,
    producer: pd.DataFrame,
    z_week: pd.DataFrame,
    falls: pd.Series,
    classes,
) -> dict:
    """Everything the page shows, from monthly changes, weekly z and the marked months."""
    by_class = class_table(fund, classes).dropna()
    falls = falls.reindex(by_class.index)
    if falls.isna().any():
        raise ValueError("a month without a mark")
    falls = falls.astype(bool)
    inside, outside = by_class[falls], by_class[~falls]
    without = inside[inside.index.year != ONE_YEAR]
    month = z_week.index.to_period("M")
    clear = z_week.abs().ge(1).where(z_week.notna())
    in_fall = pd.Series(month.isin(inside.index), index=z_week.index)
    used = pd.Series(month.isin(by_class.index), index=z_week.index)
    marks = [str(m) for m in inside.index]
    # the plain one, as joint_falls_plan.md asks
    # no overlap: each row holds the position changes of its own month only, no report is in two rows
    error = inside.std(ddof=1) / np.sqrt(len(inside))
    rows = lambda t, idx: t.loc[t.index.isin(idx)]  # noqa: E731
    return {
        "reading": reading(inside.mean(), outside.mean()),
        "reading without 2013": reading(without.mean(), outside.mean()),
        "months": {
            "joint falls": len(inside),
            "others": len(outside),
            "joint falls without 2013": len(without),
        },
        "joint-fall months": marks,
        "mean Z, joint falls": inside.mean().to_dict(),
        "mean Z, other months": outside.mean().to_dict(),
        "mean Z, joint falls without 2013": without.mean().to_dict(),
        "standard error, joint falls": error.to_dict(),
        "share of joint falls in which funds sold": inside.lt(0).mean().to_dict(),
        "share of other months in which funds sold": outside.lt(0).mean().to_dict(),
        "producers took, joint falls": taken_by(
            rows(fund, inside.index), rows(producer, inside.index)
        ),
        "producers took, other months": taken_by(
            rows(fund, outside.index), rows(producer, outside.index)
        ),
        "share of clear market-weeks, joint falls": float(
            clear[in_fall].stack().mean()
        ),
        "share of clear market-weeks, other months": float(
            clear[used & ~in_fall].stack().mean()
        ),
        "each month": {str(m): v for m, v in inside.round(3).to_dict("index").items()},
        "by market, joint falls": fund.loc[inside.index].mean().to_dict(),
        "by market, other months": fund.loc[outside.index].mean().to_dict(),
    }


def span_returns(close: pd.DataFrame, days: pd.DatetimeIndex) -> pd.DataFrame:
    """Per month, the return from the last positions day of the month before to the month's own last positions day.

    These are the two dates between which the month's position changes happened. A day without a session takes the
    last close before it. A month without an earlier report, or outside the prices, is left out.
    """
    last = pd.Series(days, index=days.to_period("M")).groupby(level=0).last()
    at = close.reindex(close.index.union(pd.DatetimeIndex(last))).ffill().loc[last]
    at.index = last.index
    if not (last.index[1:] == last.index[:-1] + 1).all():
        raise ValueError("a month without a report")
    return at.pct_change(fill_method=None).iloc[1:]


def closes() -> pd.DataFrame:
    """Total-return index of SPY and IEF, 2010-05-20 to 2021-12-31."""
    from alpha_research.quant_data import research

    wide = research.load_wide(
        "etf_bars",
        ["SPY", "IEF"],
        PRICES_FROM,
        PRICES_TO,
        PRICES_TO,
        fields=["tr_index"],
    )["tr_index"]
    if wide.index.max() > pd.Timestamp(PRICES_TO):
        raise ValueError("a price after 2021 came through")
    return wide


def build() -> dict:
    here = f"knowledge.studies.{HERE.name}"
    calc, readers = import_module(f"{here}.calc"), import_module(f"{here}.readers")
    p = readers.positions()
    x = calc.weekly_change(p.net["MM"], p.oi)
    size = calc.usual_size(x)
    pm = calc.weekly_change(p.net["PM"], p.oi)
    fund, producer = month_changes(x, size), month_changes(pm, size)
    days = p.days[(p.days >= PRICES_FROM) & (p.days <= PRICES_TO)]
    fund, producer = fund.loc[FIRST:LAST], producer.loc[FIRST:LAST]
    return table(
        fund,
        producer,
        calc.scaled(x, size),
        both_fell(span_returns(closes(), days).loc[FIRST:LAST]),
        readers.CLASSES,
    )


if __name__ == "__main__":
    out = HERE / "tables"
    out.mkdir(exist_ok=True)
    result = build()
    (out / "joint_falls.json").write_text(json.dumps(result, indent=1) + "\n")
    print(
        json.dumps(
            {k: v for k, v in result.items() if k not in ("each month",)}, indent=1
        )
    )
