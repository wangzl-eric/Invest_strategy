"""Verify the files of the dollar-trend test: French's country returns and the Fed's G-10 dollar index (G297).

Prints PASS / WARN / FAIL per check. It prints **no return and no index level**: counts, dates, header words and
yes / no only, because the years 1978-09 to 1996-03 are held for one test.

  L0  the country table comes from a successful ingest; raw copy keeps its sha256; rows match the manifest.
  L1  one row per date and country; no infinite value.
  L2  the header of each country file says local currency (FAIL otherwise; the reader already refuses it).
  L2  the header says dividends are included: PASS; unsaid: WARN (only the file name then says so).
  L2  five countries, each complete (no missing month, no missing code) from 1979-01 to its last month, and that
      month not before 1996-03: else FAIL.
  L2  dates: month ends, none after the run date (FAIL).
  L3  units of the returns: every country's median absolute month lies in 0.5%-20% after dividing by 100 and no
      month is beyond +-100%: else FAIL.
  L2  TWEX (FRED, weekly): every date a Wednesday; no week missing between the first and last date; covers
      1978-06 to 1996-03 (FAIL).
  L2  TWEXMTHY (FRED, monthly): every date the first of a month; no month missing (FAIL).
  L3  both indices: every value between 50 and 250 (March 1973 = 100): else FAIL.
  L5  in every month both hold, the mean of TWEX's weeks dated in that month is within 1% of TWEXMTHY (FAIL).

A FRED series that is not in the lake is SKIP, which counts as WARN. Thresholds were fixed on 2026-12-24, before
any of the three files was on this computer; changing one is a new decision. Nothing here is a sign-off.

Usage:
  python -m alpha_research.quant_data.verify_ken_french_countries [--out DIR] [--no-record]
"""

from __future__ import annotations

import argparse
from datetime import date
from pathlib import Path
from typing import Optional, Sequence

import numpy as np
import pandas as pd

from alpha_research.quant_data.connectors import ken_french_countries as kfc
from alpha_research.quant_data.connectors.local_files import read_table
from alpha_research.quant_data.pipelines.ingest_ken_french_countries import COUNTRIES_ID
from alpha_research.quant_data.qconfig import QuantDataSettings
from alpha_research.quant_data.verify_kit import (
    FAIL,
    PASS,
    SKIP,
    WARN,
    Checks,
    finish,
    fred_series,
    lineage,
    rows_match,
)

FIRST_MONTH = pd.Period("1979-01", "M")
LAST_NEEDED = pd.Period("1996-03", "M")
INDEX_FROM, INDEX_TO = pd.Timestamp("1978-06-30"), pd.Timestamp("1996-03-27")
INDEX_RANGE = (50.0, 250.0)
MONTH_TOL = 0.01


def check_countries(checks: Checks, table: pd.DataFrame, headers: dict) -> None:
    dup = int(table.duplicated(["date", "series"]).sum())
    infinite = int(np.isinf(table["value"]).sum())
    checks.add(
        "L1",
        "one_row_per_date_country",
        FAIL if dup or infinite else PASS,
        {"duplicates": dup, "infinite": infinite},
    )
    codes = sorted(kfc.COUNTRIES)
    local = [c for c in codes if headers.get(c, {}).get("currency") == "local"]
    checks.add(
        "L2",
        "header_local_currency",
        PASS if local == codes else FAIL,
        {"countries_saying_local": len(local), "of": len(codes)},
    )
    stated = [c for c in codes if headers.get(c, {}).get("dividends") == "stated"]
    checks.add(
        "L2",
        "header_dividends",
        PASS if stated == codes else WARN,
        {"countries_saying_dividends": len(stated), "of": len(codes)},
    )

    complete, units = {}, {}
    for code in codes:
        s = table[table["series"] == code].set_index("date")["value"]
        months = s.index.to_period("M")
        last = months.max() if len(s) else None
        if last is None or last < FIRST_MONTH:
            complete[code] = {"missing_months": None, "reaches_1996_03": False}
            units[code] = False
            continue
        held = months[s.notna().to_numpy()]
        missing = pd.period_range(FIRST_MONTH, last, freq="M").difference(held)
        complete[code] = {
            "missing_months": len(missing),
            "reaches_1996_03": bool(last >= LAST_NEEDED),
        }
        used = s[months >= FIRST_MONTH].dropna().abs()
        units[code] = bool(
            len(used) and 0.005 <= used.median() <= 0.2 and (used <= 1).all()
        )
    ok = all(
        c["missing_months"] == 0 and c["reaches_1996_03"] for c in complete.values()
    )
    checks.add(
        "L2", "five_countries_complete_from_1979_01", PASS if ok else FAIL, complete
    )
    today = pd.Timestamp(checks.run_date)
    off = int((~table["date"].dt.is_month_end).sum())
    future = int((table["date"] > today + pd.offsets.MonthEnd(0)).sum())
    checks.add(
        "L2",
        "month_end_dates",
        FAIL if off or future else PASS,
        {"not_month_end": off, "after_run_month": future},
    )
    checks.add(
        "L3",
        "returns_are_decimals",
        PASS if all(units.values()) else FAIL,
        {"plausible": units},
    )


def month_average_gaps(weekly: pd.Series, monthly: pd.Series) -> dict[str, int]:
    """Months in both series whose mean of weeks is more than 1% from the monthly value: counts only."""
    mean = weekly.groupby(weekly.index.to_period("M")).mean()
    have = monthly.set_axis(monthly.index.to_period("M"))
    both = pd.concat([mean, have], axis=1, join="inner")
    both.columns = ["weekly", "monthly"]
    far = (both["weekly"] / both["monthly"] - 1).abs() > MONTH_TOL
    return {
        "months_compared": len(both),
        "months_beyond_1pct": int(far.sum()),
        "beyond_1pct_from_1978_09": int(far[both.index >= pd.Period("1978-09")].sum()),
    }


def check_dollar(checks: Checks, weekly: pd.Series, monthly: pd.Series) -> None:
    for name, s in (("twex", weekly), ("twexmthy", monthly)):
        if s.empty:
            checks.add("L2", f"{name}_dates", SKIP, "series not in the FRED lake")
            continue
        if name == "twex":
            off = int((s.index.day_of_week != 2).sum())
            weeks = s.index.to_period("W-WED")
            gaps = len(pd.period_range(weeks.min(), weeks.max()).difference(weeks))
            covers = bool(s.index[0] <= INDEX_FROM and s.index[-1] >= INDEX_TO)
            ok = not off and not gaps and covers and not s.index.has_duplicates
            detail = {
                "weeks": len(s),
                "not_wednesday": off,
                "missing_weeks": gaps,
                "covers_1978_06_to_1996_03": covers,
            }
        else:
            off = int((s.index.day != 1).sum())
            months = s.index.to_period("M")
            gaps = len(pd.period_range(months.min(), months.max()).difference(months))
            ok = not off and not gaps and not months.has_duplicates
            detail = {
                "months": len(s),
                "not_first_of_month": off,
                "missing_months": gaps,
            }
        checks.add("L2", f"{name}_dates", PASS if ok else FAIL, detail)
        outside = int((~s.between(*INDEX_RANGE)).sum())
        checks.add(
            "L3",
            f"{name}_units",
            FAIL if outside else PASS,
            {"values_outside_50_250": outside},
        )
    if weekly.empty or monthly.empty:
        checks.add("L5", "twex_months_match_twexmthy", SKIP, "series not in the lake")
        return
    res = month_average_gaps(weekly, monthly)
    ok = res["months_compared"] > 0 and res["months_beyond_1pct"] == 0
    checks.add("L5", "twex_months_match_twexmthy", PASS if ok else FAIL, res)


def verify(
    settings: Optional[QuantDataSettings] = None, today: Optional[str] = None
) -> Checks:
    settings = settings or QuantDataSettings.from_env()
    checks = Checks(COUNTRIES_ID.slug(), today or date.today().isoformat())
    manifest = lineage(checks, ds=COUNTRIES_ID, settings=settings)
    table = read_table(settings, COUNTRIES_ID, kfc.TABLE)
    if manifest is not None and not table.empty:
        rows_match(checks, manifest, kfc.TABLE, len(table))
        check_countries(checks, table, manifest.get("condition", {}).get("headers", {}))
    else:
        checks.add("L1", "country_table", FAIL, "no clean table: run the ingest first")
    check_dollar(
        checks, fred_series(settings, "TWEX"), fred_series(settings, "TWEXMTHY")
    )
    return checks


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", type=Path, default=None, help="report folder")
    ap.add_argument(
        "--no-record", action="store_true", help="do not write a data-tracker event"
    )
    args = ap.parse_args(argv)
    return finish(verify(), out=args.out, record=not args.no_record)


if __name__ == "__main__":
    raise SystemExit(main())
