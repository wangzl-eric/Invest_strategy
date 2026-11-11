"""Federal Reserve SOMA Treasury holdings: every security, every week since 2003 (IDEA-030).

Source: the New York Fed Markets Data API (``markets.newyorkfed.org/api/soma``), free
and keyless. One record per (as-of date, CUSIP): par held, maturity, coupon, the share
of the issue the Fed owns and, for TIPS, the inflation compensation. A second endpoint
gives the weekly totals by security type (``summary``), which the verifier uses as an
accounting identity and which also carries agency debt and MBS totals.

Conventions (checked by ``verify_soma_holdings``; learned on a nine-date scratch dry run
on 2026-11-12, before the first full ingest):

* As-of dates are the H.4.1 statement dates: Wednesdays, moved a day in 14 holiday
  weeks (Tuesday 12 times, Thursday twice), so consecutive dates are 6, 7 or 8 days
  apart.
* ``par_value`` is face value in dollars. The sums by ``security_type`` equal the
  ``summary`` endpoint to the dollar. ``inflation_compensation`` is itemised per
  security from 2007-03-14. Before that the API sends a placeholder ``0`` on every
  TIPS row while the summary still reports the true total ($0.9bn to $3.5bn), so
  ``clean_rows`` turns an as-of date whose TIPS rows are all exactly zero into nulls
  (rule added 2026-11-12 after the first full verification failed the summary identity
  on those 192 dates; the verifier's thresholds were not changed, the dates now show
  as its "not itemised" WARN).
* ``change_from_prior_week`` is par now minus par on the previous as-of date for the
  same CUSIP (a new holding counts from zero).
* The API's own weighted-average maturity is par-weighted days to maturity / 365,
  rounded to two decimals: ``wam_years`` reproduces it.

Availability: the holdings as of a Wednesday are published the next day with the H.4.1
(16:30 ET), or the day after when that day is a federal holiday. Every row is stamped
17:00 ET on the first federal business day after its as-of date. This is today's
publication practice applied to the whole history; whether the security-level file was
public that fast in 2003-2009 is not verified (the H.4.1 totals were).
"""

from __future__ import annotations

import time
from typing import Any, Optional

import pandas as pd
import requests
from pandas.tseries.holiday import USFederalHolidayCalendar

ET = "America/New_York"
API_URL = "https://markets.newyorkfed.org/api/soma"
AVAILABLE_TIME = "17:00"
SECURITY_TYPES = ("Bills", "NotesBonds", "FRNs", "TIPS")
COLUMNS = (
    "date",
    "cusip",
    "security_type",
    "maturity_date",
    "coupon",
    "spread",
    "par_value",
    "inflation_compensation",
    "percent_outstanding",
    "change_from_prior_week",
    "available_at",
)
#: summary endpoint field -> clean column (dollars).
SUMMARY_FIELDS = {
    "bills": "bills",
    "notesbonds": "notes_bonds",
    "frn": "frns",
    "tips": "tips",
    "tipsInflationCompensation": "tips_inflation_compensation",
    "agencies": "agencies",
    "mbs": "mbs",
    "cmbs": "cmbs",
    "total": "total",
}
SUMMARY_COLUMNS = ("date", *SUMMARY_FIELDS.values(), "available_at")
_NUMERIC = {
    "coupon": "coupon",
    "spread": "spread",
    "parValue": "par_value",
    "inflationCompensation": "inflation_compensation",
    "percentOutstanding": "percent_outstanding",
    "changeFromPriorWeek": "change_from_prior_week",
}


def _get(path: str, *, session: Optional[requests.Session], retries: int = 4) -> dict:
    http = session or requests
    for attempt in range(retries):
        try:
            resp = http.get(f"{API_URL}/{path}", timeout=60)
            resp.raise_for_status()
            return resp.json()["soma"]
        except (requests.RequestException, ValueError, KeyError):
            if attempt == retries - 1:
                raise
            time.sleep(2.0 * (attempt + 1))
    raise RuntimeError("unreachable")  # pragma: no cover


def fetch_asof_dates(session: Optional[requests.Session] = None) -> list[str]:
    """Every as-of date the API serves, oldest first."""
    return sorted(_get("asofdates/list.json", session=session)["asOfDates"])


def fetch_holdings(
    day: str, session: Optional[requests.Session] = None
) -> list[dict[str, Any]]:
    """Treasury holdings as of ``day``, as received (strings; ``""`` for missing)."""
    return _get(f"tsy/get/asof/{day}.json", session=session)["holdings"]


def fetch_summary(session: Optional[requests.Session] = None) -> list[dict[str, Any]]:
    """Weekly totals by security type for the whole history, as received."""
    return _get("summary.json", session=session)["summary"]


def fetch_wam(day: str, session: Optional[requests.Session] = None) -> float:
    """The API's own weighted-average maturity (years) of all Treasury holdings."""
    return float(_get(f"tsy/wam/all/asof/{day}.json", session=session)["wam"])


def available_instant(day: pd.Series) -> pd.Series:
    """17:00 ET on the first federal business day after each as-of date (UTC)."""
    day = pd.to_datetime(day)
    if day.empty:
        return pd.Series([], dtype="datetime64[ns, UTC]", index=day.index)
    unique = pd.DatetimeIndex(day.dt.normalize().unique())
    holidays = USFederalHolidayCalendar().holidays(
        unique.min(), unique.max() + pd.Timedelta(days=14)
    )
    bday = pd.offsets.CustomBusinessDay(holidays=holidays)
    release = pd.DatetimeIndex([d + bday for d in unique]) + pd.Timedelta(
        AVAILABLE_TIME + ":00"
    )
    stamp = pd.Series(release.tz_localize(ET).tz_convert("UTC"), index=unique)
    out = stamp.reindex(day.dt.normalize())
    out.index = day.index
    return out


def _numeric(col: pd.Series) -> pd.Series:
    return pd.to_numeric(col.replace("", None), errors="raise").astype(float)


def clean_rows(records: list[dict[str, Any]]) -> pd.DataFrame:
    """Typed holdings rows with an availability stamp, sorted on (date, CUSIP)."""
    if not records:
        return pd.DataFrame(columns=list(COLUMNS))
    raw = pd.DataFrame(records)
    out = pd.DataFrame(
        {
            "date": pd.to_datetime(raw["asOfDate"]),
            "cusip": raw["cusip"].astype(str),
            "security_type": raw["securityType"].astype(str),
            "maturity_date": pd.to_datetime(raw["maturityDate"]),
        }
    )
    for src, col in _NUMERIC.items():
        out[col] = _numeric(raw[src])
    tips = out["security_type"].eq("TIPS")
    all_zero = out.loc[tips, "inflation_compensation"].eq(0).groupby(out["date"]).all()
    placeholder = tips & out["date"].map(all_zero).fillna(False).astype(bool)
    out.loc[placeholder, "inflation_compensation"] = float("nan")
    out["available_at"] = available_instant(out["date"])
    out = out.sort_values(["date", "cusip"]).reset_index(drop=True)
    return out[list(COLUMNS)]


def clean_summary(records: list[dict[str, Any]]) -> pd.DataFrame:
    """Typed weekly totals by security type (dollars), sorted on date."""
    raw = pd.DataFrame(records)
    out = pd.DataFrame({"date": pd.to_datetime(raw["asOfDate"])})
    for src, col in SUMMARY_FIELDS.items():
        out[col] = _numeric(raw[src])
    out["available_at"] = available_instant(out["date"])
    out = out.sort_values("date").reset_index(drop=True)
    return out[list(SUMMARY_COLUMNS)]


def wam_years(holdings: pd.DataFrame) -> pd.Series:
    """Par-weighted average maturity per as-of date, in years of 365 days."""
    days = (holdings["maturity_date"] - holdings["date"]).dt.days
    weighted = (days * holdings["par_value"]).groupby(holdings["date"]).sum()
    return weighted / holdings["par_value"].groupby(holdings["date"]).sum() / 365.0


__all__ = [
    "API_URL",
    "COLUMNS",
    "SECURITY_TYPES",
    "SUMMARY_COLUMNS",
    "SUMMARY_FIELDS",
    "available_instant",
    "clean_rows",
    "clean_summary",
    "fetch_asof_dates",
    "fetch_holdings",
    "fetch_summary",
    "fetch_wam",
    "wam_years",
]
