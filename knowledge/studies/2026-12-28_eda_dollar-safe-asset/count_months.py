"""IDEA-119: which months shares and Treasuries both fell, and which state was known the evening before (goal G316).

Reads SPY, the 10-year yield and the bill rate only. No currency series is opened here: the test stretch of this card
lies in a reserved window (RES-003) and stays closed until the lead's written release. From 2006 on only dates are
counted. Run from the repo root; writes ``months.json`` beside this file.
"""

from __future__ import annotations

import json
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

from alpha_research.quant_data.lake import _lake_root
from alpha_research.quant_data.pit import as_of
from alpha_research.research.strategies.base_book_1970_1992.book import par_bond_return

FIRST, LAST = "1993-01-01", "2025-09-30"
WINDOW = 63  # sessions: the repo's one definition of this state, signals/regimes.py `stock_bond_corr_positive`


def read(pattern: str, day: str, value: str) -> pd.Series:
    rows = (
        duckdb.connect()
        .execute(
            f"select {day}::date d, {value} v from read_parquet('{_lake_root()}/{pattern}', union_by_name=true) "
            f"where {value} is not null and {day} between '{FIRST}' and '{LAST}' order by 1"
        )
        .df()
    )
    return pd.Series(rows.v.to_numpy(), index=pd.to_datetime(rows.d))


def last_of_month(s: pd.Series) -> pd.Series:
    return s.groupby(s.index.to_period("M")).last()


def month_table(shares: pd.Series, yields: pd.Series, bills: pd.Series) -> pd.DataFrame:
    """Per month: returns of shares and of a 10-year par bond, cash, the state known the evening before the month's start."""
    on_days = as_of(yields, shares.index)
    gap = np.diff(shares.index.to_numpy()).astype("timedelta64[D]").astype(float)
    bond_day = pd.Series(
        par_bond_return(
            on_days.shift(1).to_numpy(),
            on_days.to_numpy(),
            10.0,
            np.r_[np.nan, gap] / 365.25,
        ),
        shares.index,
    )
    rho = shares.pct_change().rolling(WINDOW).corr(bond_day)
    # the trade is at the last close of a month; the state uses closes up to the session before it
    evening = rho.groupby(rho.index.to_period("M")).apply(
        lambda x: x.iloc[-2] if len(x) > 1 else np.nan
    )
    y = last_of_month(on_days)
    ends = last_of_month(pd.Series(shares.index, shares.index))
    days = ends.diff().dt.days
    bond = pd.Series(
        par_bond_return(y.shift(1).to_numpy(), y.to_numpy(), 10.0, 1 / 12), y.index
    )
    return pd.DataFrame(
        {
            "shares": last_of_month(shares).pct_change(),
            "treasuries": bond,
            "treasuries, coupon by days": pd.Series(
                par_bond_return(
                    y.shift(1).to_numpy(), y.to_numpy(), 10.0, days.to_numpy() / 365.25
                ),
                y.index,
            ),
            "cash": last_of_month(bills).reindex(y.index).shift(1) / 12,
            "rho": evening.shift(1),
        }
    )


def counts(m: pd.DataFrame, first: str, last: str) -> dict:
    x = m.loc[first:last].dropna(subset=["shares", "treasuries"])
    both = (x.shares < 0) & (x.treasuries < 0)
    by_days = (x.shares < 0) & (x["treasuries, coupon by days"] < 0)
    known, on = x.rho.notna(), x.rho > 0
    turns = on[known]
    return {
        "months": len(x),
        "joint falls": int(both.sum()),
        "shares fell, Treasuries did not": int(
            ((x.shares < 0) & (x.treasuries >= 0)).sum()
        ),
        "months with a state": int(known.sum()),
        "state on": int(on.sum()),
        "state off": int((known & ~on).sum()),
        "state changes": int((turns != turns.shift()).sum() - 1),
        "joint falls, state on": int((both & on).sum()),
        "joint falls, state off": int((both & known & ~on).sum()),
        "joint falls only by convention: gone if the coupon runs by days, not a twelfth": [
            str(p) for p in x.index[both & ~by_days]
        ],
        "joint falls only if the coupon runs by days": [
            str(p) for p in x.index[by_days & ~both]
        ],
        "joint-fall months": {
            str(p): "on" if on[p] else "off" if known[p] else "none"
            for p in x.index[both]
        },
    }


def treasuries_above_cash(m: pd.DataFrame, first: str, last: str) -> dict:
    """What the switch gives up: percent a month, by state and by joint falls."""
    x = m.loc[first:last].dropna()
    both, e = (x.shares < 0) & (x.treasuries < 0), (x.treasuries - x.cash) * 100
    return {
        name: {
            "all": round(float(e[w].mean()), 2),
            "joint falls": round(float(e[w & both].mean()), 2),
            "other months": round(float(e[w & ~both].mean()), 2),
            "standard deviation": round(float(e[w].std()), 2),
        }
        for name, w in (("state on", x.rho > 0), ("state off", x.rho <= 0))
    }


def main() -> None:
    fred = "fred/macro/global/native/series_id={}/**/*.parquet"
    m = month_table(
        read(
            "yfinance/bars/etf_us/1d/symbol=SPY/*.parquet", "session_date", "tr_index"
        ),
        read(fred.format("DGS10"), "date", "value") / 100,
        read(fred.format("DTB3"), "date", "value") / 100,
    )
    out = {
        "test stretch, 1993-02 to 2005-12": counts(m, "1993-02", "2005-12"),
        "used up, 2006-02 to 2025-09 (dates only)": counts(m, "2006-02", "2025-09"),
        "Treasuries above cash, 1993-06 to 2005-12, % a month": treasuries_above_cash(
            m, "1993-06", "2005-12"
        ),
    }
    Path(__file__).with_name("months.json").write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
