"""IDEA-119, failure review: what was known before the joint falls of 2006-02 to 2025-09 (goal G316).

Written after the lead stopped the card on 2026-12-28; everything here is after the fact and on years already seen.
Three things: nine warnings against the dates of the joint falls (no return is averaged by warning), each joint fall
with the state before it and the dollar's move in the same month, and 60/40 beside 60/20/20 with a fixed dollar part.
The switch of the card is not computed. The broad dollar index starts in 2006 and is not reserved; no other currency
series is opened. Run from the repo root; writes ``seen_years.json`` beside this file.
"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
from count_months import last_of_month, month_table, read

from alpha_research.quant_data.pit import as_of

ERAS = {
    "2006-02 to 2021-12": ("2006-02", "2021-12"),
    "2022-01 to 2025-09": ("2022-01", "2025-09"),
}
WHOLE = ("2006-02", "2025-09")
FRED = "fred/macro/global/native/series_id={}/**/*.parquet"


def evening(s: pd.Series) -> pd.Series:
    """The value at the last session but one of a month: known the evening before the trade at the month's last close."""
    return s.groupby(s.index.to_period("M")).apply(
        lambda x: x.iloc[-2] if len(x) > 1 else float("nan")
    )


def warnings_table(
    m: pd.DataFrame, daily: pd.DataFrame, cpi: pd.Series
) -> pd.DataFrame:
    """One column per warning, true or false for the month that follows; every input is known before the month starts."""
    both = (m.shares < 0) & (m.treasuries < 0)
    up63, funds = daily.y - daily.y.shift(63), daily.funds.shift(1)
    bond12 = (1 + m.treasuries).rolling(12).apply(lambda x: x.prod(), raw=True)
    cash12 = (1 + m.cash).rolling(12).apply(lambda x: x.prod(), raw=True)
    # the index of month M is out in the middle of M + 1, so the month t knows the figure of t - 2
    inflation = (cpi / cpi.shift(12) - 1).reindex(m.index).shift(2)
    return pd.DataFrame(
        {
            "63-day correlation above zero (the card)": m.rho > 0,
            "10-year yield up more than 0.5 points in 63 days": (
                evening(up63) > 0.005
            ).shift(1),
            "10-year yield up in 63 days": (evening(up63) > 0).shift(1),
            "Treasuries below cash over 12 months": (bond12 < cash12).shift(1),
            "Fed funds up more than 0.75 points in 126 days": (
                evening(funds - funds.shift(126)) > 0.0075
            ).shift(1),
            "21-day correlation above zero": (evening(daily.rho21) > 0).shift(1),
            "both fell last month": both.shift(1),
            "inflation above 4%": inflation > 0.04,
            "inflation above 3%": inflation > 0.03,
        }
    )


def share_of_falls(w: pd.DataFrame, both: pd.Series) -> dict:
    out = {}
    for name in w:
        out[name] = {}
        for era, (a, b) in ERAS.items():
            on, fall = w[name].loc[a:b].astype(bool), both.loc[a:b]
            out[name][era] = {
                "on": f"{int((on & fall).sum())} of {int(on.sum())}",
                "off": f"{int((~on & fall).sum())} of {int((~on).sum())}",
                "on, %": round(100 * float(fall[on].mean()), 1),
                "off, %": round(100 * float(fall[~on].mean()), 1),
            }
    return out


def sharpe(x: pd.Series) -> float:
    return round(float(x.mean() / x.std() * 12**0.5), 3)


def fixed_mixes(m: pd.DataFrame, ief: pd.Series, dollar: pd.Series) -> dict:
    """Above cash, by month. The dollar part is the index's own change, the interest difference is left out."""
    e, d = m.shares - m.cash, last_of_month(dollar).pct_change()
    out = {}
    for bond, r in (
        ("IEF", last_of_month(ief).pct_change()),
        ("par bond", m.treasuries),
    ):
        b = r - m.cash
        mixes = {"60/40": 0.6 * e + 0.4 * b, "60/20/20": 0.6 * e + 0.2 * b + 0.2 * d}
        out[bond] = {
            era: {k: sharpe(v.loc[a:z].dropna()) for k, v in mixes.items()}
            for era, (a, z) in {"2006-02 to 2025-09": WHOLE, **ERAS}.items()
        }
    return out


def dollar_by_fund(spy: pd.Series, ief: pd.Series, dollar: pd.Series) -> dict:
    """The broad dollar index by month, Treasuries as the fund IEF: both fell, shares alone fell, the rest."""
    s, i, d = (
        last_of_month(x).pct_change().loc[WHOLE[0] : WHOLE[1]]
        for x in (spy, ief, dollar)
    )
    both = (s < 0) & (i < 0)
    return {
        k: {
            "months": int(w.sum()),
            "rose": int((d[w] > 0).sum()),
            "mean %": round(100 * float(d[w].mean()), 2),
        }
        for k, w in (
            ("both fell", both),
            ("shares fell, Treasuries did not", (s < 0) & ~both),
            ("all months but the joint falls", ~both),
        )
    }


def main() -> None:
    spy = read(
        "yfinance/bars/etf_us/1d/symbol=SPY/*.parquet", "session_date", "tr_index"
    )
    ief = read(
        "yfinance/bars/etf_us/1d/symbol=IEF/*.parquet", "session_date", "tr_index"
    )
    y = read(FRED.format("DGS10"), "date", "value") / 100
    bills = read(FRED.format("DTB3"), "date", "value") / 100
    funds = read(FRED.format("DFF"), "date", "value") / 100
    cpi = read(FRED.format("CPIAUCSL"), "date", "value")
    cpi.index = cpi.index.to_period("M")
    dollar = read(FRED.format("DTWEXBGS"), "date", "value")
    assert dollar.index[0].year == 2006
    m = month_table(spy, y, bills)
    daily = pd.DataFrame(
        {
            "y": as_of(y, spy.index),
            "funds": as_of(funds, spy.index),
        }
    )
    # for the 21-day window the daily bond return is minus the yield change: the sign of the correlation is what counts
    daily["rho21"] = spy.pct_change().rolling(21).corr(-daily.y.diff())
    x = m.loc[WHOLE[0] : WHOLE[1]]
    both = (x.shares < 0) & (x.treasuries < 0)
    move = last_of_month(dollar).pct_change().reindex(x.index)
    rows = {
        str(p): {
            "correlation before": round(float(x.rho[p]), 2),
            "shares %": round(100 * float(x.shares[p]), 1),
            "Treasuries %": round(100 * float(x.treasuries[p]), 1),
            "dollar index %": round(100 * float(move[p]), 1),
        }
        for p in x.index[both]
    }
    on = x.rho > 0
    out = {
        "warnings: joint falls among months with the warning on and off": share_of_falls(
            warnings_table(m, daily, cpi).loc[WHOLE[0] : WHOLE[1]], both
        ),
        "joint falls one by one": rows,
        "dollar index in the joint falls, by the state before": {
            k: {
                "months": int(w.sum()),
                "rose": int((move[w] > 0).sum()),
                "mean %": round(100 * float(move[w].mean()), 2),
            }
            for k, w in (("on", both & on), ("off", both & ~on))
        },
        "dollar index, Treasuries as the fund IEF": dollar_by_fund(spy, ief, dollar),
        "fixed mixes, Sharpe ratio above cash": fixed_mixes(m, ief, dollar),
    }
    Path(__file__).with_name("seen_years.json").write_text(
        json.dumps(out, indent=1) + "\n"
    )
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
