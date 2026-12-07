"""CFTC Commitments of Traders, futures only: the historical files and the public API (IDEA-073, G61).

Three reports, each one row per market and report week (positions as of a Tuesday, published the Friday after,
Monday in a holiday week):

- ``legacy``: commercial, noncommercial and nonreportable traders, from 1986 (``deacot{YYYY}.zip``);
- ``disaggregated``: producer/merchant, swap dealer, managed money and other reportables, from 2006-06
  (``fut_disagg_txt_hist_2006_2016.zip``, then ``fut_disagg_txt_{YYYY}.zip``);
- ``financial`` (traders in financial futures): dealer, asset manager, leveraged money and other reportables,
  from 2006-06 (``fin_fut_txt_2006_2016.zip``, then ``fut_fin_txt_{YYYY}.zip``).

The files are free at https://www.cftc.gov/files/dea/history/ and carry the full history; the same reports are
served by the CFTC's public API (publicreporting.cftc.gov), which the ingest uses to read a sample of rows back.
Columns are kept as published, with names normalised to snake case. ``report_date`` is the as-of Tuesday; when a
report may be used is the reader's rule, not stored here (the IDEA-073 EDA uses as-of plus 7 calendar days).
"""

from __future__ import annotations

import io
import re
import time
import zipfile
from datetime import date
from typing import Any, Optional

import pandas as pd
import requests

BASE_URL = "https://www.cftc.gov/files/dea/history/"
API_URL = "https://publicreporting.cftc.gov/resource/"
USER_AGENT = "Mozilla/5.0 (research data client)"

#: report -> (first year, combined history file through 2016 or None, annual file pattern)
REPORTS: dict[str, tuple[int, Optional[str], str]] = {
    "legacy": (1986, None, "deacot{year}.zip"),
    "disaggregated": (
        2006,
        "fut_disagg_txt_hist_2006_2016.zip",
        "fut_disagg_txt_{year}.zip",
    ),
    "financial": (2006, "fin_fut_txt_2006_2016.zip", "fut_fin_txt_{year}.zip"),
}
#: the public API dataset of each report (futures only)
API_DATASETS = {
    "legacy": "6dca-aqww",
    "disaggregated": "72hh-3qpy",
    "financial": "gpe5-46if",
}
#: report -> (normalised file column, API field) pairs read back by the ingest's API check
API_FIELDS = {
    "legacy": [
        ("open_interest_all", "open_interest_all"),
        ("commercial_positions_long_all", "comm_positions_long_all"),
        ("commercial_positions_short_all", "comm_positions_short_all"),
        ("noncommercial_positions_long_all", "noncomm_positions_long_all"),
        ("noncommercial_positions_short_all", "noncomm_positions_short_all"),
    ],
    "disaggregated": [
        ("open_interest_all", "open_interest_all"),
        ("prod_merc_positions_long_all", "prod_merc_positions_long"),
        ("prod_merc_positions_short_all", "prod_merc_positions_short"),
    ],
    "financial": [
        ("open_interest_all", "open_interest_all"),
        ("dealer_positions_long_all", "dealer_positions_long_all"),
        ("dealer_positions_short_all", "dealer_positions_short_all"),
    ],
}
_DATE_COLUMNS = ("as_of_date_in_form_yyyy_mm_dd", "report_date_as_yyyy_mm_dd")
_TEXT_COLUMNS = {
    "market_and_exchange_names",
    "cftc_contract_market_code",
    "cftc_market_code_in_initials",
    "cftc_market_code",
    "cftc_region_code",
    "cftc_commodity_code",
    "contract_units",
    "cftc_subgroup_code",
    "futonly_or_combined",
}


def file_names(report: str, last_year: Optional[int] = None) -> list[str]:
    """Every file of a report, oldest first, through ``last_year`` (default: this year)."""
    first, combined, pattern = REPORTS[report]
    last_year = last_year or date.today().year
    if combined:
        return [combined] + [pattern.format(year=y) for y in range(2017, last_year + 1)]
    return [pattern.format(year=y) for y in range(first, last_year + 1)]


def fetch_file(
    name: str, session: Optional[requests.Session] = None, retries: int = 4
) -> bytes:
    """One history file, as received."""
    http = session or requests
    for attempt in range(retries):
        try:
            r = http.get(
                BASE_URL + name, headers={"User-Agent": USER_AGENT}, timeout=120
            )
            r.raise_for_status()
            if not r.content.startswith(b"PK"):
                raise ValueError(f"{name} is not a zip file")
            return r.content
        except (requests.RequestException, ValueError):
            if attempt == retries - 1:
                raise
            time.sleep(2**attempt)
    raise RuntimeError("unreachable")


def normalise(name: str) -> str:
    """``' Total Reportable Positions-Long (All)'`` -> ``total_reportable_positions_long_all``."""
    return re.sub(r"_+", "_", re.sub(r"[^0-9a-z]+", "_", name.strip().lower())).strip(
        "_"
    )


def parse_file(blob: bytes) -> pd.DataFrame:
    """The rows of one history file: published columns under normalised names, ``report_date``, ``market_code``."""
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        members = [n for n in z.namelist() if not n.endswith("/")]
        if len(members) != 1:
            raise ValueError(f"expected one member, found {members}")
        raw = pd.read_csv(z.open(members[0]), dtype=str, keep_default_na=False)
    raw.columns = [normalise(c) for c in raw.columns]
    if raw.columns.duplicated().any():
        raise ValueError(
            f"duplicate columns after normalising: {list(raw.columns[raw.columns.duplicated()])}"
        )
    date_col = next((c for c in _DATE_COLUMNS if c in raw.columns), None)
    if date_col is None or "cftc_contract_market_code" not in raw.columns:
        raise ValueError("no report date or contract market code column")
    out = pd.DataFrame(
        {
            "report_date": parse_dates(raw[date_col]),
            "market_code": raw["cftc_contract_market_code"].str.strip().str.zfill(6),
            "market_name": raw["market_and_exchange_names"].str.strip(),
        }
    )
    for col in raw.columns:
        if col in _DATE_COLUMNS or col in ("as_of_date_in_form_yymmdd",):
            continue
        if col in _TEXT_COLUMNS:
            out[col] = raw[col].str.strip()
        else:
            text = raw[col].str.strip().replace({"": None, ".": None})
            out[col] = pd.to_numeric(text, errors="coerce")
    return out


def parse_dates(text: pd.Series) -> pd.Series:
    """``2017-01-03`` (annual files) or ``12/27/2016 12:00:00 AM`` (the 2006-2016 history files)."""
    text = text.str.strip()
    iso = pd.to_datetime(text, format="%Y-%m-%d", errors="coerce")
    us = pd.to_datetime(text, format="%m/%d/%Y %I:%M:%S %p", errors="coerce")
    out = iso.fillna(us)
    if out.isna().any():
        raise ValueError(
            f"unreadable report dates: {sorted(text[out.isna()].unique())[:5]}"
        )
    return out


def legacy_identity_breaks(frame: pd.DataFrame) -> pd.DataFrame:
    """Legacy rows whose long or short side does not add up to open interest (all months).

    Long: noncommercial long + spreading + commercial long + nonreportable long = open interest; the same for
    short. Returns the breaking rows with the two gaps.
    """
    oi = frame["open_interest_all"]
    spread = frame["noncommercial_positions_spreading_all"]
    long_gap = (
        frame["noncommercial_positions_long_all"]
        + spread
        + frame["commercial_positions_long_all"]
        + frame["nonreportable_positions_long_all"]
        - oi
    )
    short_gap = (
        frame["noncommercial_positions_short_all"]
        + spread
        + frame["commercial_positions_short_all"]
        + frame["nonreportable_positions_short_all"]
        - oi
    )
    bad = (long_gap.abs() > 0) | (short_gap.abs() > 0)
    return frame.loc[bad, ["report_date", "market_code"]].assign(
        long_gap=long_gap[bad], short_gap=short_gap[bad]
    )


def fetch_api_rows(
    report: str, code: str, day: str, session: Optional[requests.Session] = None
) -> list[dict[str, Any]]:
    """The API's futures-only row(s) of one market and report date (``YYYY-MM-DD``)."""
    http = session or requests
    fields = ",".join(
        ["report_date_as_yyyy_mm_dd", "cftc_contract_market_code"]
        + [a for _, a in API_FIELDS[report]]
    )
    params = {
        "$select": fields,
        "$where": f"cftc_contract_market_code='{code}' AND report_date_as_yyyy_mm_dd='{day}T00:00:00.000'",
        "$limit": 5,
    }
    r = http.get(API_URL + API_DATASETS[report] + ".json", params=params, timeout=60)
    r.raise_for_status()
    return r.json()
