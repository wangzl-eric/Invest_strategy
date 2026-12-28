"""IDEA-118: the three things released before the rest of stage 1 (eda_plan.md sections 1a, 2 and 3).

Written 2026-12-28 (goal G315) before any data run. No commodity return is set beside a score, no position beside a
later price: CME returns are used only to rank skews, and SPY and the 10-year yield only to mark months.

    python knowledge/studies/2026-12-28_eda_four-commodity-premia/first_rows.py

``tables/joint_fall_months.json`` and ``tables/hedgers.json`` may be public. What the CME files give goes to ``data/``,
which git ignores; the public line of that row is a word.
"""

from __future__ import annotations

import json
from importlib import import_module
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
EARLIER = import_module("knowledge.studies.2026-12-12_eda_hedging-pressure.checks")
#: the 19 roots of IDEA-105's re-read: IDEA-061's twenty without oats
ROOTS = [r for r in EARLIER.ROOTS if r != "ZO"]
START, END = pd.Timestamp("2010-06-01"), pd.Timestamp("2021-12-31")
FOLLOWS, MIN_FOLLOW, RANK_LINE, MIN_MARKETS = 0.7, 12, 0.5, 12
WEEKS, MIN_WEEKS, DAYS, MIN_DAYS, LATE = 52, 46, 252, 230, pd.Timedelta(days=28)
FIRST_TEST = ("1995-02", "2010-05")


# ------------------------------------------------------------------------- joint falls
def bond_return(y0, y1, days, years: int = 10):
    """Par bond bought at ``y0`` and priced ``days`` later at ``y1`` (decimals), as in base_book_1970_1992/book.py."""
    v = (1 + y1 / 2) ** (-2 * years)
    return (y0 / y1 * (1 - v) + v) * (1 + y1 / 2) ** (2 * days / 365.25) - 1


def monthly_last(s: pd.Series) -> pd.DataFrame:
    """Last value of each month and its day; an empty month is an error."""
    s = s.dropna()
    m = s.index.to_period("M")
    out = pd.DataFrame(
        {
            "value": s.groupby(m).last(),
            "day": pd.Series(s.index, index=s.index).groupby(m).last(),
        }
    )
    if len(out) and not (out.index[1:] == out.index[:-1] + 1).all():
        raise ValueError("a month without a value")
    return out


def two_returns(shares: pd.Series, yields_pct: pd.Series) -> pd.DataFrame:
    """Monthly total returns of the shares index and of the 10-year par bond."""
    a, b = monthly_last(shares), monthly_last(yields_pct)
    y = b["value"] / 100
    bond = bond_return(y.shift(1), y, b["day"].diff().dt.days)
    return pd.DataFrame(
        {"shares": a["value"].pct_change(fill_method=None), "bond": bond}
    ).dropna()


def both_fell(r: pd.DataFrame) -> pd.Series:
    return (r < 0).all(axis=1)


def agreement(a: pd.Series, b: pd.Series) -> dict:
    """How two marks of the same months agree."""
    a, b = a.align(b, join="inner")
    return {
        "months": len(a),
        "first marks": int(a.sum()),
        "second marks": int(b.sum()),
        "both mark": int((a & b).sum()),
        "only first": [str(m) for m in a.index[a & ~b]],
        "only second": [str(m) for m in a.index[b & ~a]],
        "same mark, share": float((a == b).mean()),
    }


# ----------------------------------------------------------------- the two stand-in rows
def rank_agreement(a: pd.DataFrame, b: pd.DataFrame) -> pd.Series:
    """Spearman correlation across markets per month, months with at least 12 markets in both."""
    out = {}
    for m in a.index.intersection(b.index):
        both = pd.concat([a.loc[m], b.loc[m]], axis=1).dropna()
        if len(both) >= MIN_MARKETS:
            out[m] = both.iloc[:, 0].rank().corr(both.iloc[:, 1].rank())
    return pd.Series(out, dtype=float)


def slow_lean(lean: pd.DataFrame, month_ends: pd.DatetimeIndex) -> pd.DataFrame:
    """Mean of the last 52 weekly leans (at least 46) counted 28 days or more before each month-end."""
    mean = lean.rolling(WEEKS, min_periods=MIN_WEEKS).mean()
    at = lean.index.searchsorted(month_ends - LATE, side="right") - 1
    rows = [
        mean.iloc[i].to_numpy() if i >= 0 else np.full(lean.shape[1], np.nan)
        for i in at
    ]
    return pd.DataFrame(rows, index=month_ends.to_period("M"), columns=lean.columns)


def hedger_row(old: pd.DataFrame, producers: pd.DataFrame, month_ends) -> dict:
    corr = {
        r: float(old[r].corr(producers[r], min_periods=2 * WEEKS)) for r in old.columns
    }
    ranks = rank_agreement(slow_lean(old, month_ends), slow_lean(producers, month_ends))
    follow = [r for r, c in corr.items() if c >= FOLLOWS]
    holds = len(follow) >= MIN_FOLLOW and ranks.mean() >= RANK_LINE
    return {
        "status": "holds" if holds else "refuted",
        "markets that follow": len(follow),
        "of": len(corr),
        "correlation": corr,
        "rank correlation": float(ranks.mean()),
        "months": len(ranks),
    }


def skews(daily: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Month-end skewness of 52 Friday weeks and of 252 sessions, each market on its own sessions."""
    weekly, day = {}, {}
    for r in daily:
        s = daily[r].dropna()
        w = (1 + s).resample("W-FRI").prod() - 1
        w = w.where(s.resample("W-FRI").count() > 0)
        last = s.index[-1]  # the last week may be cut
        w.index = pd.DatetimeIndex([min(d, last) for d in w.index])
        for out, x, n, least in (
            (weekly, w, WEEKS, MIN_WEEKS),
            (day, s, DAYS, MIN_DAYS),
        ):
            k = x.rolling(n, min_periods=least).skew().dropna()
            out[r] = k.groupby(k.index.to_period("M")).last()
    return pd.DataFrame(weekly).sort_index(), pd.DataFrame(day).sort_index()


def skew_row(daily: pd.DataFrame) -> dict:
    ranks = rank_agreement(*skews(daily))
    return {
        "status": "holds" if ranks.mean() >= RANK_LINE else "refuted",
        "rank correlation": float(ranks.mean()),
        "months": len(ranks),
        "by year": ranks.groupby(ranks.index.year).mean().to_dict(),
    }


# ------------------------------------------------------------------------------- readers
def read_marks() -> pd.DataFrame:
    """SPY and IEF total-return index and the 10-year yield by the day it was observed, 1993 to 2021."""
    from alpha_research.quant_data import research
    from alpha_research.quant_data.qconfig import QuantDataSettings

    tr = research.load_wide(
        "etf_bars", ["SPY", "IEF"], "1993-01-01", END, END, fields=["tr_index"]
    )["tr_index"]
    root = Path(QuantDataSettings.from_env().data_lake_root)
    raw = pd.read_parquet(
        root / "clean/fred/macro/global/native/series_id=DGS10/part-000.parquet",
        columns=["date", "value"],
    )
    y = raw.assign(date=pd.to_datetime(raw["date"])).set_index("date")["value"].dropna()
    y = y.loc["1992-12-01":END].sort_index()
    if max(tr.index.max(), y.index.max()) > END:
        raise ValueError("a value after 2021 came through")
    return tr, y


def read_leans() -> tuple[pd.DataFrame, pd.DataFrame]:
    """Weekly lean (short - long)/(short + long) of the old commercials and of the producers, 2006-06 to 2021-12."""
    codes = {r: EARLIER.CODE[r] for r in ROOTS}
    old = EARLIER._cot_rows("legacy", codes, END, EARLIER.LEGACY)
    new = EARLIER._cot_rows("disaggregated", codes, END, EARLIER.DISAGG)
    return tuple(
        EARLIER._weekly(f, (f[s] - f[b]) / (f[s] + f[b]))[ROOTS]
        for f, s, b in ((old, "c_s", "c_l"), (new, "pm_s", "pm_l"))
    )


def read_daily() -> pd.DataFrame:
    """Daily returns of the 19 roots on their own sessions, CME, 2010-06 to 2021-12."""
    from alpha_research.quant_data.futures.continuous import (
        build_continuous,
        load_chain,
    )
    from alpha_research.quant_data.futures.returns import continuous_returns
    from alpha_research.quant_data.futures.spec import get_spec

    out = {}
    for r in ROOTS:
        prices, liquidity = load_chain(r, START, END)
        cs = build_continuous(prices, liquidity, get_spec(r))
        raw = pd.DataFrame(
            {
                "ret": continuous_returns(cs, dated="available"),
                "session": cs.series["reference_date"],
            }
        )
        raw = raw[raw.index <= END].dropna()
        out[r] = (1 + raw["ret"]).groupby(pd.to_datetime(raw["session"])).prod() - 1
    return pd.DataFrame(out).sort_index()


def months_report() -> dict:
    tr, y = read_marks()
    r = two_returns(tr["SPY"], y)
    mark = both_fell(r)
    last = tr.groupby(tr.index.to_period("M")).last()
    funds = last.pct_change(fill_method=None).dropna()
    reread = pd.read_csv(
        HERE.parent
        / "2026-12-19_eda_commodity-trend-carry/results/signoff_reread_monthly.csv",
        index_col=0,
        parse_dates=True,
    )["label_6040"].dropna()
    down = pd.Series(
        (reread < 0).to_numpy(), index=pd.DatetimeIndex(reread.index).to_period("M")
    )
    inside = mark.loc[FIRST_TEST[0] : FIRST_TEST[1]]
    return {
        "joint falls": [str(m) for m in mark.index[mark]],
        "in the first test": int(inside.sum()),
        "in 2010-06 to 2021-12": int(mark.loc["2010-06":"2021-12"].sum()),
        "by year": {
            int(k): int(v) for k, v in mark.groupby(mark.index.year).sum().items() if v
        },
        "beside the funds SPY and IEF": agreement(mark, both_fell(funds)),
        "bond beside IEF, correlation": float(
            r["bond"].corr(funds["IEF"], min_periods=24)
        ),
        "beside the down months of 60/40 in IDEA-105": agreement(mark, down),
    }


def main() -> None:
    for d in ("tables", "data"):
        (HERE / d).mkdir(exist_ok=True)

    def save(name: str, x: dict) -> None:
        (HERE / name).write_text(json.dumps(x, indent=1) + "\n")
        print(name, json.dumps(x)[:2500])

    save("tables/joint_fall_months.json", months_report())
    old, new = read_leans()
    ends = pd.date_range("2007-06-30", END, freq="ME")
    save("tables/hedgers.json", hedger_row(old, new, ends))
    save("data/skew.json", skew_row(read_daily()))


if __name__ == "__main__":
    main()
