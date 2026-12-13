"""Verify the Ken French factor tables in the lake (G106, G130). Prints PASS / WARN / FAIL per check.

  L0  the clean tables come from a successful ingest; raw copies keep their sha256; rows match the manifest.
  L1  one row per date and series; no infinite values.
  L2  first dates the library's pages state: 3 factors monthly 1926-07, daily 1926-07-01; 5 factors monthly
      1963-07; momentum monthly 1927-01 (FAIL if different: a wrong block or a cut file). Monthly series have no
      missing month (WARN). Daily dates on a weekend after 1952-06-30 (the NYSE's last Saturday sessions were in
      1952): WARN.
  L2  coverage (G130): first date, last date and number of dates per table. WARN when the daily and the monthly
      3-factor tables do not end in the same month (one file is older, or cut).
  L2  sessions (G130): the weekdays of each daily table against the NYSE calendar of ``exchange_calendars``
      (holidays and special closings, kept outside the library). Missing and off-calendar weekdays together: from
      1953 none PASS, up to 5 WARN, more FAIL; before 1953 any of them WARN at most. The calendar has no Saturday
      sessions, so those are counted and not checked.
  L3  scale: the median |Mkt-RF| is 0.5%-20% a month and 0.05%-5% a day once divided by 100 (else FAIL: percent
      read as decimals or the other way round). Missing-value sentinels (-99.99, -999): WARN with the count.
  L6  daily compounds to monthly (the CIZ note: monthly returns compound daily returns): the market return
      Mkt-RF + RF compounded over each month's days against the monthly value, within 0.15 percentage points
      (rounding to 0.01% a day): >= 95% of months PASS, >= 50% WARN, else FAIL.
  L6  the daily bill rate compounds to the monthly one (G130): RF alone, within 0.02 percentage points (23 days
      rounded to 0.001% plus a month rounded to 0.01%): >= 95% of months PASS, else WARN; never FAIL. The first real
      files print two decimals, not three, so this warns. Shown with it, not graded (added after that first read):
      the printed rate's error a year, and the share of days on which the rate rebuilt from the monthly file
      (``daily_rate_from_monthly``, the definition in the daily file's preamble) rounds to the printed one.
  L6  the 3-factor and the 5-factor files carry the same Mkt-RF and RF (G130): share of common dates within
      0.005 percentage points, the worse of the two series: >= 99.9% PASS, >= 95% WARN, else FAIL.
  L6  monthly compounds to annual: RF and the market return compounded over each year against the annual block,
      within 0.10 percentage points. How the library builds its annual numbers is ASSUMED, so these can only WARN;
      both the compounded excess return and compounded market minus compounded bill are tried.
  L5  SPY from our lake (yfinance total-return index) against the market: monthly SPY return minus the library's
      own RF against Mkt-RF, and daily SPY total return against Mkt-RF + RF; correlation >= 0.98 PASS, >= 0.95
      WARN, else FAIL; overlap from 1993. The mean annual gap is reported, not graded.
  L5  known day (G130): the market's worst day in the 3-factor daily table is 1987-10-19, else FAIL.
  L5  RF against FRED's 3-month bill (G130; DTB3 in our lake, daily from 1954): the library's one-month bill return
      against the return over the same month on a 3-month bill bought at the last quote of the month before.
      Correlation >= 0.98 and median gap <= 0.50 percentage points a year PASS; >= 0.95 and <= 1.00 WARN; else FAIL.
      Timing: monthly changes must correlate most with the quote of the month before, not a month earlier or later
      (else WARN).
  L5  the market against S&P 500 futures (G130; pysystemtrade's SP500, from 1982, the only outside price we hold
      before SPY): monthly, until 2010-05 (the limit in that dataset's sign-off); correlation >= 0.97 PASS, else
      WARN. Never FAIL: the futures data are themselves only WARN.

The G106 thresholds were fixed on 2026-12-12 and the G130 ones on 2026-12-13, both before any file was seen;
changing one is a new decision, not a fix.

The report shows dates, counts, shares and correlations. It shows no mean return, Sharpe ratio or drawdown of the
factors: G127 designs a book on 1970-1992 before anyone reads that period's returns.

Usage:
  python -m alpha_research.quant_data.verify_ken_french [--no-outside] [--out DIR] [--no-record]
"""

from __future__ import annotations

import argparse
from datetime import date
from pathlib import Path
from typing import Any, Optional, Sequence

import numpy as np
import pandas as pd

from alpha_research.quant_data.paths import DataLakeConfig, dataset_root
from alpha_research.quant_data.pipelines.ingest_ken_french import (
    FRENCH_ID,
    daily_rate_from_monthly,
    load_french,
)
from alpha_research.quant_data.qconfig import QuantDataSettings
from alpha_research.quant_data.spec import DatasetLayer
from alpha_research.quant_data.verify_kit import (
    FAIL,
    PASS,
    SKIP,
    WARN,
    Checks,
    band,
    cap,
    finish,
    fred_series,
    lineage,
    rows_match,
)

#: first dates stated on the library's pages (Data_Library/f-f_factors.html, f-f_5_factors_2x3.html, det_mom_factor.html)
STARTS = {
    "ff3_monthly": "1926-07-31",
    "ff3_daily": "1926-07-01",
    "ff5_monthly": "1963-07-31",
    "mom_monthly": "1927-01-31",
}
SCALE = {"monthly": (0.005, 0.2), "daily": (0.0005, 0.05)}
DAILY_TOL = 0.0015
RF_DAILY_TOL = 0.0002
ANNUAL_TOL = 0.0010
SAME_TOL = 0.00005
MIN_MONTHS = 60
#: before this date the calendar's own special closings are old and rarely used, so a difference only warns
CALENDAR_FIRM_FROM = pd.Timestamp("1953-01-01")
MAX_SESSION_GAPS = 5
WORST_DAY = pd.Timestamp("1987-10-19")
BILL = "DTB3"  # 3-month Treasury bill, secondary market, discount basis, percent
BILL_DAYS = 91
#: the pysystemtrade sign-off (2026-12-12) allows weekly and monthly returns before 2010-06 only
FUTURES_LAST_MONTH = pd.Period("2010-05", freq="M")


def compound(r: pd.Series) -> float:
    return float(np.prod(1.0 + r.to_numpy()) - 1.0)


def nyse_weekdays(first: pd.Timestamp, last: pd.Timestamp) -> pd.DatetimeIndex:
    """NYSE sessions from ``exchange_calendars``, which leaves out the Saturday sessions held until 1952."""
    import exchange_calendars as xcals

    return pd.DatetimeIndex(xcals.get_calendar("XNYS", start=first, end=last).sessions)


def against_calendar(
    days: pd.DatetimeIndex, calendar: pd.DatetimeIndex
) -> dict[str, dict[str, Any]]:
    """Weekdays of a daily table against the exchange calendar, inside the table's own first and last date."""
    weekdays = days[days.day_of_week < 5]
    due = calendar[(calendar >= days.min()) & (calendar <= days.max())]
    missing, off = due.difference(weekdays), weekdays.difference(due)

    def part(keep) -> dict[str, Any]:
        gone, extra = missing[keep(missing)], off[keep(off)]
        return {
            "calendar_weekdays": int(keep(due).sum()),
            "missing": int(len(gone)),
            "off_calendar": int(len(extra)),
            "dates": [f"missing {d.date()}" for d in gone[:10]]
            + [f"off {d.date()}" for d in extra[:10]],
        }

    early = part(lambda x: x < CALENDAR_FIRM_FROM)
    early["saturdays_not_checked"] = int((days.day_of_week == 5).sum())
    return {"from_1953": part(lambda x: x >= CALENDAR_FIRM_FROM), "before_1953": early}


def grade_sessions(res: dict[str, dict[str, Any]]) -> str:
    late = res["from_1953"]["missing"] + res["from_1953"]["off_calendar"]
    early = res["before_1953"]["missing"] + res["before_1953"]["off_calendar"]
    if late > MAX_SESSION_GAPS:
        return FAIL
    return WARN if late or early else PASS


def month_gaps(daily: pd.Series, monthly: pd.Series, tol: float) -> dict[str, Any]:
    """Daily returns compounded over each month against the monthly number, for the months in both."""
    built = daily.groupby(daily.index.to_period("M")).apply(compound)
    want = pd.Series(monthly.to_numpy(), index=monthly.index.to_period("M"))
    both = built.index.intersection(want.index)
    if not len(both):
        return {"months": 0, "share": None}
    gap = (built[both] - want[both]).abs()
    return {
        "months": int(len(both)),
        "share": float((gap <= tol).mean()),
        "median_gap_pp": float(gap.median() * 100),
        "worst": [str(p) for p in gap.nlargest(3).index],
    }


def daily_to_monthly(daily: pd.DataFrame, monthly: pd.DataFrame) -> dict[str, Any]:
    """Market return (Mkt-RF + RF) compounded from daily rows against the monthly row, per month in both."""
    d = daily.dropna(subset=["Mkt-RF", "RF"])
    m = monthly.dropna(subset=["Mkt-RF", "RF"])
    return month_gaps(d["Mkt-RF"] + d["RF"], m["Mkt-RF"] + m["RF"], DAILY_TOL)


def printed_rate_error(daily_rf: pd.Series, monthly_rf: pd.Series) -> dict[str, Any]:
    """How far the printed daily bill rate is from the one rebuilt from the monthly file. Shown, not graded."""
    exact = daily_rate_from_monthly(monthly_rf, daily_rf.index)
    gap = (daily_rf - exact).dropna()
    if gap.empty:  # the two files share no month
        return {}
    yearly = gap.groupby(gap.index.year).sum() * 100
    worst = yearly.abs().idxmax()
    return {
        "rebuilt_rate_prints_the_same": float((gap.abs() <= SAME_TOL + 1e-9).mean()),
        "printed_error_pp_a_year": float(yearly.abs().mean()),
        "printed_error_worst_year": [int(worst), round(float(yearly[worst]), 2)],
    }


def same_series(a: pd.DataFrame, b: pd.DataFrame) -> dict[str, Any]:
    """Mkt-RF and RF of two files on their common dates: the share that agrees to the printed digit."""
    both = a.index.intersection(b.index)
    out: dict[str, Any] = {"dates": int(len(both))}
    if not len(both):
        return {**out, "share": None}
    for col in ("Mkt-RF", "RF"):
        gap = (a.loc[both, col] - b.loc[both, col]).abs()
        out[f"share_{col}"] = float((gap <= SAME_TOL + 1e-12).mean())
        out[f"largest_gap_pp_{col}"] = float(gap.max() * 100)
    out["share"] = min(out["share_Mkt-RF"], out["share_RF"])
    return out


def bill_month_returns(discount: pd.Series) -> pd.Series:
    """Return over the next month on a 3-month bill bought at a month's last quote (percent, discount basis)."""
    d = discount.dropna()
    last = d.groupby(d.index.to_period("M")).last()
    price = 1 - last.to_numpy() / 100 * BILL_DAYS / 360
    held = last.index + 1
    days = held.days_in_month.to_numpy()
    return pd.Series((1 / price) ** (days / BILL_DAYS) - 1, index=held)


def rf_against_bills(rf: pd.Series, bills: pd.Series) -> dict[str, Any]:
    """The library's one-month bill return against :func:`bill_month_returns`, both by the month they are earned."""
    both = rf.index.intersection(bills.index)
    if len(both) < MIN_MONTHS:
        return {"months": int(len(both)), "corr": None}
    gap = (rf[both] - bills[both]) * 1200
    change = rf[both].diff()
    by_shift = {}
    for shift in (-1, 0, 1):  # 0: the quote at the end of the month before
        moved = pd.Series(bills.to_numpy(), index=bills.index + shift)
        by_shift[str(shift)] = float(change.corr(moved.diff().reindex(both)))
    return {
        "months": int(len(both)),
        "first": str(both.min()),
        "last": str(both.max()),
        "corr": float(rf[both].corr(bills[both])),
        "median_abs_gap_pp_a_year": float(gap.abs().median()),
        "corr_of_changes_by_shift": by_shift,
        "best_shift": int(max(by_shift, key=lambda k: by_shift[k])),
    }


def grade_bills(res: dict[str, Any]) -> str:
    if res["corr"] is None:
        return SKIP
    by = {
        band(res["corr"], pass_at=0.98, warn_at=0.95),
        band(
            res["median_abs_gap_pp_a_year"],
            pass_at=0.50,
            warn_at=1.00,
            higher_is_better=False,
        ),
    }
    return FAIL if FAIL in by else WARN if WARN in by else PASS


def futures_month_returns(stitched: pd.Series, held: pd.Series) -> pd.Series:
    """Month returns of a rolled future: the change of the stitched price over the price held a month earlier.

    The stitched (Panama) price moves as the held contract does, so its change is right across rolls while its level
    is not; the level comes from ``held``, the price of the contract itself.
    """
    last = stitched.groupby(stitched.index.to_period("M")).last()
    level = held.groupby(held.index.to_period("M")).last()
    months = pd.period_range(last.index.min(), last.index.max(), freq="M")
    last, level = last.reindex(months), level.reindex(months)
    return (last.diff() / level.shift()).dropna()


def sp500_futures(settings: QuantDataSettings) -> pd.Series:
    """Month returns of pysystemtrade's SP500, inside its sign-off's limits; empty when the lake has none."""
    from alpha_research.quant_data.pipelines.ingest_pysystemtrade import (
        load_pysystemtrade,
    )

    prices = []
    for table in ("adjusted", "multiple"):
        frame = load_pysystemtrade(table, ["SP500"], daily=True, settings=settings)
        if frame.empty:
            return pd.Series(dtype="float64")
        prices.append(frame.set_index("session_date")["price"].sort_index().dropna())
    r = futures_month_returns(*prices)
    return r[r.index <= FUTURES_LAST_MONTH]


def market_against_futures(mkt_rf: pd.Series, futures: pd.Series) -> dict[str, Any]:
    """Monthly Mkt-RF against the futures' return: both are returns over cash."""
    both = mkt_rf.index.intersection(futures.index)
    if len(both) < MIN_MONTHS:
        return {"months": int(len(both)), "corr": None}
    early = both[both <= pd.Period("1992-12", freq="M")]
    return {
        "months": int(len(both)),
        "first": str(both.min()),
        "last": str(both.max()),
        "corr": float(mkt_rf[both].corr(futures[both])),
        "corr_to_1992": float(mkt_rf[early].corr(futures[early]))
        if len(early) > 2
        else None,
    }


def monthly_to_annual(monthly: pd.DataFrame, annual: pd.DataFrame) -> dict[str, Any]:
    """RF and the market's annual numbers against compounded months (two readings of Mkt-RF)."""
    m = monthly.dropna(subset=["Mkt-RF", "RF"])
    years = m.groupby(m.index.year)
    full = [y for y, g in years if len(g) == 12]
    a = annual.dropna(subset=["Mkt-RF", "RF"])
    a = pd.DataFrame(a.to_numpy(), index=a.index.year, columns=a.columns)
    both = [y for y in full if y in a.index]
    if not both:
        return {"years": 0}
    rf, excess, difference = [], [], []
    for y in both:
        g = years.get_group(y)
        rf_y = compound(g["RF"])
        rf.append(abs(rf_y - a.loc[y, "RF"]))
        excess.append(abs(compound(g["Mkt-RF"]) - a.loc[y, "Mkt-RF"]))
        difference.append(
            abs(compound(g["Mkt-RF"] + g["RF"]) - rf_y - a.loc[y, "Mkt-RF"])
        )

    def share(gaps: list[float]) -> float:
        return float(np.mean(np.array(gaps) <= ANNUAL_TOL))

    return {
        "years": len(both),
        "rf_share": share(rf),
        "mkt_share_compounded_excess": share(excess),
        "mkt_share_market_minus_bill": share(difference),
    }


def spy_total_return(settings: QuantDataSettings) -> pd.Series:
    """SPY daily total-return index from our ETF lake, by session date (read-only)."""
    from alpha_research.quant_data.pipelines.ingest_etf_bars import BARS_ID

    lake = DataLakeConfig(root=Path(settings.data_lake_root))
    path = (
        dataset_root(lake, layer=DatasetLayer.CLEAN, dataset_id=BARS_ID)
        / "symbol=SPY"
        / "part-000.parquet"
    )
    if not path.exists():
        return pd.Series(dtype="float64")
    bars = pd.read_parquet(path, columns=["session_date", "tr_index"])
    return bars.set_index("session_date")["tr_index"].sort_index().dropna()


def spy_against_market(
    tr: pd.Series, monthly: pd.DataFrame, daily: Optional[pd.DataFrame]
) -> dict[str, Any]:
    out: dict[str, Any] = {}
    # no fill: a month without a session leaves that month and the next out, never a two-month return
    month_ret = (
        tr.resample(pd.offsets.MonthEnd()).last().pct_change(fill_method=None).dropna()
    )
    month_ret.index = month_ret.index.to_period("M")
    m = monthly.dropna(subset=["Mkt-RF", "RF"]).copy()
    m.index = m.index.to_period("M")
    both = month_ret.index.intersection(m.index)
    if len(both) >= MIN_MONTHS:
        spy_x = month_ret[both] - m.loc[both, "RF"]
        out["monthly"] = {
            "months": int(len(both)),
            "first": str(both.min()),
            "corr": float(np.corrcoef(spy_x, m.loc[both, "Mkt-RF"])[0, 1]),
            "mean_gap_pp_a_year": float((m.loc[both, "Mkt-RF"] - spy_x).mean() * 1200),
        }
    if daily is not None and not daily.empty:
        day_ret = tr.pct_change(
            fill_method=None
        ).dropna()  # tr has no gaps: missing sessions were dropped
        d = daily.dropna(subset=["Mkt-RF", "RF"])
        both_d = day_ret.index.intersection(d.index)
        if len(both_d) >= MIN_MONTHS * 21:
            out["daily"] = {
                "days": int(len(both_d)),
                "corr": float(
                    np.corrcoef(
                        day_ret[both_d], d.loc[both_d, "Mkt-RF"] + d.loc[both_d, "RF"]
                    )[0, 1]
                ),
            }
    return out


def _outside_checks(
    checks: Checks, wide: dict[str, pd.DataFrame], settings: QuantDataSettings
) -> None:
    """L5: the library against three datasets that do not come from it (SPY, FRED's bill, S&P 500 futures)."""
    names = ("spy_vs_market_monthly", "rf_vs_fred_bill", "market_vs_sp500_futures")
    if "ff3_monthly" not in wide:
        for name in names:
            checks.add("L5", name, SKIP, "no ff3_monthly table")
        return
    monthly = wide["ff3_monthly"]
    by_month = monthly.set_axis(monthly.index.to_period("M"))

    tr = spy_total_return(settings)
    res = spy_against_market(tr, monthly, wide.get("ff3_daily")) if len(tr) else {}
    if "monthly" not in res:
        why = "overlap shorter than 60 months" if len(tr) else "no SPY in this lake"
        checks.add("L5", names[0], SKIP, why)
    for freq in ("monthly", "daily"):
        if freq in res:
            checks.add(
                "L5",
                f"spy_vs_market_{freq}",
                band(res[freq]["corr"], pass_at=0.98, warn_at=0.95),
                res[freq],
            )

    bill = fred_series(settings, BILL)
    if bill.empty:
        checks.add("L5", names[1], SKIP, f"no FRED {BILL} in this lake")
    else:
        res = rf_against_bills(by_month["RF"].dropna(), bill_month_returns(bill))
        checks.add("L5", names[1], grade_bills(res), res)
        if res["corr"] is not None:
            checks.add(
                "L5",
                "rf_timing_vs_fred_bill",
                PASS if res["best_shift"] == 0 else WARN,
                {"best_shift_months": res["best_shift"]},
            )

    futures = sp500_futures(settings)
    if futures.empty:
        checks.add("L5", names[2], SKIP, "no pysystemtrade SP500 in this lake")
    else:
        res = market_against_futures(by_month["Mkt-RF"].dropna(), futures)
        grade = cap(band(res["corr"], pass_at=0.97, warn_at=0.94))
        checks.add("L5", names[2], grade, res)


def verify(
    settings: Optional[QuantDataSettings] = None,
    today: Optional[str] = None,
    outside: bool = True,
) -> Checks:
    settings = settings or QuantDataSettings.from_env()
    checks = Checks(FRENCH_ID.slug(), today or date.today().isoformat())
    manifest = lineage(checks, ds=FRENCH_ID, settings=settings)
    if manifest is None:
        return checks
    names = [k for k, v in manifest.get("outputs", {}).items() if isinstance(v, dict)]
    long = {}
    for name in names:
        long[name] = load_french(name, settings=settings)
        rows_match(checks, manifest, name, len(long[name]))
    wide = {
        n: f.pivot(index="date", columns="series", values="value").sort_index()
        for n, f in long.items()
    }

    dup = {n: int(f.duplicated(["date", "series"]).sum()) for n, f in long.items()}
    checks.add("L1", "unique_date_series", FAIL if any(dup.values()) else PASS, dup)
    inf = {n: int(np.isinf(f["value"]).sum()) for n, f in long.items()}
    checks.add("L1", "values_finite", FAIL if any(inf.values()) else PASS, inf)

    for name, first in STARTS.items():
        if name in wide:
            got = str(wide[name].index.min().date())
            checks.add(
                "L2",
                f"start_{name}",
                PASS if got == first else FAIL,
                {"first": got, "stated": first},
            )
    coverage = {
        n: [str(w.index.min().date()), str(w.index.max().date()), len(w)]
        for n, w in wide.items()
    }
    ends = {
        wide[n].index.max().to_period("M")
        for n in ("ff3_daily", "ff3_monthly")
        if n in wide
    }
    checks.add("L2", "coverage", PASS if len(ends) == 1 else WARN, coverage)
    gaps = {}
    for name, w in wide.items():
        if name.endswith("_monthly"):
            per = w.index.to_period("M")
            gaps[name] = int(
                len(pd.period_range(per.min(), per.max(), freq="M")) - per.nunique()
            )
    checks.add(
        "L2", "monthly_no_missing_month", WARN if any(gaps.values()) else PASS, gaps
    )
    weekend = {
        n: int(((w.index > "1952-06-30") & (w.index.day_of_week >= 5)).sum())
        for n, w in wide.items()
        if n.endswith("_daily")
    }
    checks.add(
        "L2",
        "daily_weekdays_after_1952",
        WARN if any(weekend.values()) else PASS,
        weekend,
    )
    daily_names = [n for n in wide if n.endswith("_daily")]
    if daily_names:
        calendar = nyse_weekdays(
            min(wide[n].index.min() for n in daily_names),
            max(wide[n].index.max() for n in daily_names),
        )
        for name in daily_names:
            res = against_calendar(wide[name].index, calendar)
            checks.add("L2", f"sessions_{name}", grade_sessions(res), res)

    for name, w in wide.items():
        freq = name.rsplit("_", 1)[1]
        if freq in SCALE and "Mkt-RF" in w:
            med = float(w["Mkt-RF"].abs().median())
            lo, hi = SCALE[freq]
            checks.add(
                "L3",
                f"scale_{name}",
                PASS if lo <= med <= hi else FAIL,
                {"median_abs_mkt_rf": med},
            )
    sentinels = {
        k: v
        for k, v in manifest.get("anomalies", {}).items()
        if k.endswith("missing_sentinels") and v
    }
    checks.add("L3", "missing_sentinels", WARN if sentinels else PASS, sentinels)

    for kind in ("ff3", "ff5"):
        daily, monthly = wide.get(f"{kind}_daily"), wide.get(f"{kind}_monthly")
        if daily is not None and monthly is not None:
            res = daily_to_monthly(daily, monthly)
            checks.add(
                "L6",
                f"daily_compounds_to_monthly_{kind}",
                band(res["share"], pass_at=0.95, warn_at=0.5),
                res,
            )
            rf_d, rf_m = daily["RF"].dropna(), monthly["RF"].dropna()
            res = {
                **month_gaps(rf_d, rf_m, RF_DAILY_TOL),
                **printed_rate_error(rf_d, rf_m),
            }
            checks.add(
                "L6",
                f"daily_rf_compounds_to_monthly_{kind}",
                cap(band(res["share"], pass_at=0.95, warn_at=0.5)),
                res,
            )
    for freq in ("daily", "monthly"):
        three, five = wide.get(f"ff3_{freq}"), wide.get(f"ff5_{freq}")
        if three is not None and five is not None:
            res = same_series(three, five)
            checks.add(
                "L6",
                f"ff3_equals_ff5_{freq}",
                band(res["share"], pass_at=0.999, warn_at=0.95),
                res,
            )
    monthly, annual = wide.get("ff3_monthly"), wide.get("ff3_annual")
    if monthly is not None and annual is not None:
        res = monthly_to_annual(monthly, annual)
        if res["years"]:
            best = max(
                res["mkt_share_compounded_excess"], res["mkt_share_market_minus_bill"]
            )
            ok = res["rf_share"] >= 0.95 and best >= 0.95
            checks.add(
                "L6", "monthly_compounds_to_annual_ff3", PASS if ok else cap(FAIL), res
            )

    if "ff3_daily" in wide:
        d = wide["ff3_daily"]
        worst = (d["Mkt-RF"] + d["RF"]).idxmin()
        checks.add(
            "L5",
            "worst_market_day",
            PASS if worst == WORST_DAY else FAIL,
            {"worst": str(worst.date()), "known": str(WORST_DAY.date())},
        )
    if outside:
        _outside_checks(checks, wide, settings)
    return checks


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        description="Verify the Ken French factor tables in the lake (G106)"
    )
    ap.add_argument(
        "--no-outside",
        action="store_true",
        help="skip the comparisons with SPY, FRED's bill and the S&P 500 futures",
    )
    ap.add_argument(
        "--out",
        type=Path,
        default=None,
        help="report folder (default data/verification/<slug>/<date>)",
    )
    ap.add_argument(
        "--no-record", action="store_true", help="do not write a data-tracker event"
    )
    args = ap.parse_args(argv)
    checks = verify(outside=not args.no_outside)
    return finish(checks, out=args.out, record=not args.no_record)


if __name__ == "__main__":
    raise SystemExit(main())
