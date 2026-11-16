"""EIA history of NYMEX energy futures settlement prices, contracts 1 to 4 (IDEA-060).

Source: the U.S. Energy Information Administration's "NYMEX Futures Prices" history
files (``www.eia.gov/dnav/{pet,ng}/hist_xls/<series>d.xls``), free and keyless. One
legacy Excel file per series: crude oil (Cushing WTI), New York Harbor heating oil,
New York Harbor RBOB gasoline and Henry Hub natural gas, each for the four nearest
contracts, daily.

Conventions (learned on a scratch sample of nine of the sixteen files on 2026-11-15,
before any ingest; checked by ``verify_eia_futures``):

* The source is **frozen**: EIA stopped publishing these series and every one ends on
  2024-04-05. The dataset is history only.
* Sheet ``Data 1``: row 2 holds the series key, row 3 the column titles, data from
  row 4 as (date, price). The site refuses a request without a browser-like
  User-Agent.
* "Contract k" is the k-th nearest contract on that session: EIA's contract k equals
  rank k-1 of the CME chain in the lake.
* Prices are in the contract's quoting unit: dollars per barrel (crude), dollars per
  gallon (heating oil, RBOB), dollars per million Btu (natural gas). Natural gas is
  rounded to two decimals in the earlier years.
* One non-positive price is real: crude contract 1 on 2020-04-20 (-37.63).

Availability: every row is stamped 18:00 New York time on its session date. The
settlement was public that evening; EIA's own copy appeared days later, so the stamp
is the settlement's availability, not this file's (a stated limitation).
"""

from __future__ import annotations

import io
import time
from dataclasses import dataclass
from typing import Optional

import pandas as pd
import requests

ET = "America/New_York"
AVAILABLE_TIME = "18:00"
SOURCE = "https://www.eia.gov/dnav"
USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0 Safari/537.36"
)
SHEET = "Data 1"
CONTRACTS = (1, 2, 3, 4)
COLUMNS = ("date", "product", "contract", "series", "settle", "unit", "available_at")
#: product -> (EIA site section, series key template, quoting unit)
PRODUCTS = {
    "CL": ("pet", "RCLC{k}", "USD/bbl"),
    "HO": ("pet", "EER_EPD2F_PE{k}_Y35NY_DPG", "USD/gal"),
    "RB": ("pet", "EER_EPMRR_PE{k}_Y35NY_DPG", "USD/gal"),
    "NG": ("ng", "RNGC{k}", "USD/MMBtu"),
}


@dataclass(frozen=True)
class Series:
    product: str
    contract: int
    key: str
    unit: str
    url: str


def all_series() -> list[Series]:
    """The sixteen series, in (product, contract) order."""
    out = []
    for product, (section, template, unit) in PRODUCTS.items():
        for k in CONTRACTS:
            key = template.format(k=k)
            url = f"{SOURCE}/{section}/hist_xls/{key}d.xls"
            out.append(Series(product, k, key, unit, url))
    return out


def fetch_file(
    series: Series, session: Optional[requests.Session] = None, retries: int = 4
) -> bytes:
    """The series' history file, as received."""
    http = session or requests
    for attempt in range(retries):
        try:
            resp = http.get(series.url, headers={"User-Agent": USER_AGENT}, timeout=120)
            resp.raise_for_status()
            return resp.content
        except requests.RequestException:
            if attempt == retries - 1:
                raise
            time.sleep(2.0 * (attempt + 1))
    raise RuntimeError("unreachable")  # pragma: no cover


def parse_file(blob: bytes, series: Series) -> pd.DataFrame:
    """(date, settle) rows of one history file; raises if it is not that series."""
    raw = pd.read_excel(io.BytesIO(blob), sheet_name=SHEET, header=None, engine="xlrd")
    if raw.shape[1] != 2 or len(raw) < 4:
        raise ValueError(f"{series.key}: unexpected sheet shape {raw.shape}")
    if str(raw.iat[1, 0]).strip() != "Sourcekey" or str(raw.iat[1, 1]).strip() != (
        series.key
    ):
        raise ValueError(f"{series.key}: file carries series {raw.iat[1, 1]!r}")
    body = raw.iloc[3:]
    out = pd.DataFrame(
        {
            "date": pd.to_datetime(body[0], errors="raise").dt.normalize(),
            "settle": pd.to_numeric(body[1], errors="raise").astype(float),
        }
    )
    return out.reset_index(drop=True)


def available_instant(day: pd.Series) -> pd.Series:
    """18:00 New York time on each session date (UTC)."""
    stamp = pd.to_datetime(day).dt.normalize() + pd.Timedelta(AVAILABLE_TIME + ":00")
    return stamp.dt.tz_localize(ET).dt.tz_convert("UTC")


def clean_rows(parsed: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Long table of every series, sorted on (date, product, contract).

    ``parsed`` maps a series key to its ``parse_file`` output. Rows are kept exactly as
    the source has them (no de-duplication, no dropped nulls): the verifier grades them.
    """
    frames = []
    for s in all_series():
        if s.key not in parsed:
            continue
        part = parsed[s.key].copy()
        part["product"] = s.product
        part["contract"] = s.contract
        part["series"] = s.key
        part["unit"] = s.unit
        frames.append(part)
    if not frames:
        return pd.DataFrame(columns=list(COLUMNS))
    out = pd.concat(frames, ignore_index=True)
    out["contract"] = out["contract"].astype("int64")
    out["available_at"] = available_instant(out["date"])
    out = out.sort_values(["date", "product", "contract"], kind="stable")
    return out.reset_index(drop=True)[list(COLUMNS)]


__all__ = [
    "COLUMNS",
    "CONTRACTS",
    "PRODUCTS",
    "SOURCE",
    "Series",
    "all_series",
    "available_instant",
    "clean_rows",
    "fetch_file",
    "parse_file",
]
