"""IDEA-117: the readers. The two cut dates of eda_plan.md stand here, and the cut happens here, once.

Written 2026-12-27 (goal G304) before any data run.

* Positions and release days: to 2025-09-30.
* Everything made from a price, the VIX included: to 2021-12-31.

On the price side the files are cut once more, at the last positions day before that date, and
what leaves ``weekly_prices`` is one row per report week that ends on its positions day. No daily
price and no price panel is handed out. The readers themselves are the repo's own; the markets,
their CFTC codes and the column names are those of the earlier look at IDEA-061.
"""

from __future__ import annotations

from importlib import import_module
from pathlib import Path
from types import SimpleNamespace

import pandas as pd

from alpha_research.backtests.native.futures import FEE_PER_CONTRACT
from alpha_research.quant_data.futures.continuous import (
    build_continuous,
    by_session,
    load_chain,
)
from alpha_research.quant_data.futures.curve_features import curve_features
from alpha_research.quant_data.futures.returns import continuous_returns
from alpha_research.quant_data.futures.spec import BDAY, get_spec

HERE = Path(__file__).resolve().parent

POSITIONS_START = pd.Timestamp(
    "2006-06-13"
)  # the past that the scale and the slow lean need
FIRST_REPORT = pd.Timestamp("2010-06-08")  # the first the price files cover
POSITIONS_END = pd.Timestamp("2025-09-30")
PRICE_START = pd.Timestamp("2010-06-01")
PRICE_END = pd.Timestamp("2021-12-31")
CUT = pd.Timestamp("2018-01-01")  # before / from
SINCE = pd.Timestamp("2021-01-01")  # takers_since_2021
CALENDAR = (
    "2006-06-01",
    "2026-03-31",
)  # dates only; it must reach day 10 of a late release
NOT_USABLE = "not usable"  # release_dates.csv: only a second source gives the day
VIOLENT = 25.0  # VIX close of the positions day


# these folders are no packages with an __init__, but Python finds a module in them by its path
weekly = import_module(f"knowledge.studies.{HERE.name}.weekly")
earlier = import_module("knowledge.studies.2026-12-12_eda_hedging-pressure.checks")

CODE = dict(earlier.CODE)  # root -> CFTC contract market code
MARKETS = list(earlier.MARKETS)
CLASSES = {
    c: [m for m in MARKETS if earlier.CLASSES[m] == c]
    for c in ("energy", "metals", "grains", "livestock")
}
#: trader class -> its short name in the report's columns
TRADERS = {"PM": "pm", "SD": "sd", "MM": "mm", "OR": "or", "NR": "nr"}


def _days(values) -> pd.DatetimeIndex:
    """Plain days, all in the same unit."""
    return pd.DatetimeIndex(pd.to_datetime(values)).normalize().as_unit("ns")


# ------------------------------------------------------------------------ positions


def positions() -> SimpleNamespace:
    """The weekly report, positions day x market, 2006-06-13 to 2025-09-30: ``net`` contracts of
    each trader class, open interest ``oi``, the producers' ``long`` and ``short``, and the same
    of the old report's commercials (``old_net, old_long, old_short``)."""
    rows = earlier._cot_rows("disaggregated", CODE, POSITIONS_END, earlier.DISAGG)
    old = earlier._cot_rows("legacy", CODE, POSITIONS_END, earlier.LEGACY)

    def wide(frame: pd.DataFrame, values: pd.Series) -> pd.DataFrame:
        out = earlier._weekly(frame, values)
        out.index = _days(out.index)
        return out

    net = {k: wide(rows, rows[f"{a}_l"] - rows[f"{a}_s"]) for k, a in TRADERS.items()}
    oi = wide(rows, rows["oi"])
    days = oi.index
    _one_report_a_week(days)
    legacy = {
        "old_net": old["c_l"] - old["c_s"],
        "old_long": old["c_l"],
        "old_short": old["c_s"],
    }
    return SimpleNamespace(
        days=days,
        net={k: v.reindex(days) for k, v in net.items()},
        oi=oi,
        long=wide(rows, rows["pm_l"]).reindex(days),
        short=wide(rows, rows["pm_s"]).reindex(days),
        **{k: wide(old, v).reindex(days) for k, v in legacy.items()},
    )


def _one_report_a_week(days: pd.DatetimeIndex) -> None:
    """The past is counted in rows, so a row must be a week: 6 to 8 days between reports."""
    step = pd.Series(days, index=days).diff().dt.days.iloc[1:]
    odd = step[~step.between(6, 8)]
    if len(odd):
        raise ValueError(
            f"reports not a week apart: {[str(d.date()) for d in odd.index]}"
        )
    if len(days) and days.max() > POSITIONS_END:
        raise ValueError(f"a report after {POSITIONS_END.date()} came through")


# --------------------------------------------------------------- release days, calendar


def releases(path: Path = HERE / "release_dates.csv") -> pd.DataFrame:
    """Positions day -> ``published`` (NaT when no day is known), ``second_source`` (the day rests
    on a second source: that Monday is taken and the week is marked) and ``cause``."""
    table = pd.read_csv(path, dtype=str, keep_default_na=False)
    second = table["published_date"] == NOT_USABLE
    day = table["published_date"].where(~second, table["second_source_date"])
    out = pd.DataFrame(
        {
            "published": pd.to_datetime(day.where(day != "")).dt.as_unit("ns"),
            "second_source": second & (day != ""),
            "cause": table["cause"],
        }
    )
    out.index = _days(table["positions_date"])
    return out[out.index <= POSITIONS_END]


def sessions() -> pd.DatetimeIndex:
    """Every session on the repo's CME holiday calendar. Dates only, for all years."""
    return pd.DatetimeIndex(pd.date_range(*CALENDAR, freq=BDAY)).as_unit("ns")


# ------------------------------------------------------------------------- the VIX


def vix_on(days: pd.DatetimeIndex) -> pd.Series:
    """The VIX close of each positions day to 2021-12-31, NaN where that day has none (no
    neighbour's value is taken)."""
    from alpha_research.quant_data import research

    frame = research.load(
        "fred", ["VIXCLS"], start=PRICE_START, end=PRICE_END, research_clock=PRICE_END
    )
    close = pd.Series(
        frame["value"].to_numpy(float), index=_days(frame["reference_date"])
    )
    close = close[close.index <= PRICE_END]
    return close[~close.index.duplicated(keep="last")].reindex(days[days <= PRICE_END])


# ----------------------------------------------------------------------- the prices


def last_price_day(days: pd.DatetimeIndex) -> pd.Timestamp:
    """The last positions day on or before 2021-12-31: no price after it is read at all."""
    return days[days <= PRICE_END].max()


def _daily(root: str, stop: pd.Timestamp) -> pd.DataFrame:
    """One market by session, up to ``stop`` and never beyond 2021-12-31: the held contract's
    ``ret``, ``settle`` and ``contract`` and the curve's ``carry``. A row is there when any
    contract of the market has a settle that session. Stays inside this module."""
    stop = min(pd.Timestamp(stop), PRICE_END)
    prices, liquidity = load_chain(root, PRICE_START, stop)
    prices, liquidity = (
        frame[pd.to_datetime(frame["reference_date"]) <= stop]
        for frame in (prices, liquidity)
    )
    spec = get_spec(root)
    series = by_session(build_continuous(prices, liquidity, spec))
    held = series.series[["unadjusted", "contract"]].rename(
        columns={"unadjusted": "settle"}
    )
    held = held.assign(ret=continuous_returns(series))
    held.index = _days(held.index)
    curve = curve_features(prices, liquidity, spec).dropna(subset=["reference_date"])
    curve = curve.drop_duplicates("reference_date", keep="last")
    carry = pd.Series(
        curve["carry"].to_numpy(float), index=_days(curve["reference_date"])
    )
    known = prices.dropna(subset=["settle"])["reference_date"]
    if spec.data_start is not None:
        known = known[pd.to_datetime(known) >= spec.data_start]
    index = _days(known.unique()).sort_values()
    out = held.reindex(index)
    out["carry"] = carry.reindex(index)
    if len(index) and index.max() > stop:
        raise ValueError(f"{root}: a price after {stop.date()} came through")
    return out[["ret", "settle", "contract", "carry"]]


def weekly_prices(
    days: pd.DatetimeIndex, calendar: pd.DatetimeIndex
) -> SimpleNamespace:
    """All that leaves the price side: weekly tables that end on each positions day
    (``weekly.week_tables``) and, per market, the sessions the files lack."""
    stop = last_price_day(days)
    weeks = days[(days >= PRICE_START) & (days <= stop)]
    daily = {root: _daily(root, stop) for root in MARKETS}
    tables = weekly.week_tables(daily, weeks, calendar)
    missing = {root: weekly.holes(t, calendar, weeks) for root, t in daily.items()}
    return SimpleNamespace(**tables, holes=missing)


# ------------------------------------------------------------------- contract facts


def contract_facts() -> pd.DataFrame:
    """Multiplier, tick value in USD and the fee estimate of one contract, one side."""
    rows = {}
    for root in MARKETS:
        spec = get_spec(root)
        rows[root] = (
            float(spec.multiplier),
            float(spec.tick_value),
            FEE_PER_CONTRACT["full"],
        )
    return pd.DataFrame.from_dict(
        rows, orient="index", columns=["multiplier", "tick_usd", "fee"]
    )
