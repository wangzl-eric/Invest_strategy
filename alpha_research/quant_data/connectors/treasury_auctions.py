"""US Treasury auction results: every marketable auction since 1979 (IDEA-005).

Source: Treasury Fiscal Data ``auctions_query`` (Bureau of the Fiscal Service), free and
keyless, one record per auction (CUSIP x auction date), 114 fields. It carries the
announced offering, the accepted amounts by bidder class and, from 2008, the Federal
Reserve's (SOMA) take-up at the auction.

Conventions (checked by ``verify_treasury_auctions``):

* ``total_accepted`` includes SOMA: from 2008 it equals competitive + non-competitive +
  FIMA + SOMA accepted exactly, and ``total_accepted - soma_accepted`` is the public
  issue. Before 2008 the bidder breakdown and SOMA are null and ``total_accepted`` runs
  a median 12% above ``offering_amt`` (Fed and foreign add-ons), so ``offering_amt`` is
  the only clean public-supply number there.
* ``tenor`` names the curve sector the auction supplies: the term *remaining* at the
  auction (``security_term``), snapped to the nearest standard tenor, ties up (a
  10-year reopening sells "9-Year 10-Month" into 10Y). Not the original term: the
  regular 2-year auction sometimes reopens an old 5- or 7-year note (2015-05-26,
  912828SY7), which supplies the 2-year sector. TIPS and FRNs snap to their own
  tenors and get a prefix. Bills use the offered term (``BILL13W``); cash-management
  bills are ``CMB``.

Availability: announced quantities (``offering_amt``, the maturing SOMA and public
holdings) are known on the announcement date, results on the auction date. Each is
stamped 16:00 ET, after every competitive close on record (10:00-14:30 ET) and the
results release that follows within minutes. Results are not revised; the API serves
the current record only, so the ingest diffs each snapshot against the last one.
"""

from __future__ import annotations

import re
from typing import Any, Optional

import pandas as pd
import requests

ET = "America/New_York"
API_URL = (
    "https://api.fiscaldata.treasury.gov/services/api/fiscal_service"
    "/v1/accounting/od/auctions_query"
)
PAGE_SIZE = 10000
AVAILABLE_TIME = "16:00"
#: Standard tenors (years) that a coupon's remaining term snaps to, by kind.
STANDARD_YEARS = {
    "": (2, 3, 4, 5, 7, 10, 15, 20, 30),
    "TIPS": (5, 10, 20, 30),
    "FRN": (2,),
}
#: Value columns known when the auction is announced.
ANNOUNCED = ("offering_amt", "soma_holdings", "est_pub_held_mat_by_type_amt")
#: Value columns known when the results are released.
RESULTS = (
    "total_tendered",
    "total_accepted",
    "comp_accepted",
    "noncomp_accepted",
    "fima_noncomp_accepted",
    "soma_accepted",
    "primary_dealer_accepted",
    "direct_bidder_accepted",
    "indirect_bidder_accepted",
    "bid_to_cover_ratio",
    "high_yield",
    "high_discnt_rate",
    "high_investment_rate",
    "high_discnt_margin",
    "int_rate",
)
VALUES = ANNOUNCED + RESULTS
COLUMNS = (
    "date",
    "cusip",
    "security_type",
    "security_term",
    "original_security_term",
    "tenor",
    "tenor_years",
    "reopening",
    "tips",
    "frn",
    "cmb",
    "announcement_date",
    "issue_date",
    "maturity_date",
    *VALUES,
    *(f"{c}_available_at" for c in VALUES),
)
_TERM = re.compile(r"^(?:(\d+)-Year)?\s*(?:(\d+)-Month)?$")
_BILL_TERM = re.compile(r"^(\d+)-(Week|Day)$")


def fetch_records(
    *, page_size: int = PAGE_SIZE, session: Optional[requests.Session] = None
) -> list[dict[str, Any]]:
    """Every auction record, as received (strings; ``"null"`` for missing).

    Pages are sorted on (auction date, CUSIP), a unique key, so no record can shift
    between pages; the count is checked against the API's ``total-count``.
    """
    http = session or requests.Session()
    records: list[dict[str, Any]] = []
    page, total = 1, None
    while total is None or len(records) < total:
        resp = http.get(
            API_URL,
            params={
                "sort": "auction_date,cusip",
                "page[size]": page_size,
                "page[number]": page,
            },
            timeout=120,
        )
        resp.raise_for_status()
        body = resp.json()
        total = int(body["meta"]["total-count"])
        if not body["data"]:
            break
        records.extend(body["data"])
        page += 1
    if len(records) != total:
        raise RuntimeError(f"auctions_query: got {len(records)} of {total} records")
    return records


def coupon_years(term: str) -> float:
    """``"9-Year 10-Month"`` -> 9.833; raises on anything else."""
    m = _TERM.match(str(term).strip())
    if not m or not any(m.groups()):
        raise ValueError(f"unparseable coupon term {term!r}")
    years, months = (int(g) if g else 0 for g in m.groups())
    return years + months / 12


def tenor_of(row: dict[str, Any]) -> tuple[str, float]:
    """The curve sector an auction supplies, and its remaining term in years."""
    if row["security_type"] == "Bill":
        if row.get("cash_management_bill_cmb") == "Yes":
            m = _BILL_TERM.match(str(row["security_term"]))
            days = int(m.group(1)) * (7 if m.group(2) == "Week" else 1) if m else 0
            return "CMB", days / 364
        m = _BILL_TERM.match(str(row["security_term"]))
        if not m or m.group(2) != "Week":
            raise ValueError(f"unparseable bill term {row['security_term']!r}")
        return f"BILL{m.group(1)}W", int(m.group(1)) / 52
    years = coupon_years(row["security_term"])
    prefix = (
        "TIPS"
        if row.get("inflation_index_security") == "Yes"
        else "FRN"
        if row.get("floating_rate") == "Yes"
        else ""
    )
    snapped = min(STANDARD_YEARS[prefix], key=lambda s: (abs(s - years), -s))
    return f"{prefix}{snapped}Y", years


def available_instant(day: pd.Series) -> pd.Series:
    local = pd.to_datetime(day.dt.strftime("%Y-%m-%d") + f" {AVAILABLE_TIME}")
    return local.dt.tz_localize(ET).dt.tz_convert("UTC")


def clean_rows(records: list[dict[str, Any]]) -> pd.DataFrame:
    """Typed, sector-labelled rows with an availability stamp on every value."""
    raw = pd.DataFrame(records).replace("null", None)
    sectors = [tenor_of(r) for r in raw.to_dict("records")]
    out = pd.DataFrame(
        {
            "date": pd.to_datetime(raw["auction_date"]),
            "cusip": raw["cusip"],
            "security_type": raw["security_type"],
            "security_term": raw["security_term"],
            "original_security_term": raw["original_security_term"],
            "tenor": [s[0] for s in sectors],
            "tenor_years": [s[1] for s in sectors],
            "reopening": raw["reopening"].eq("Yes"),
            "tips": raw["inflation_index_security"].eq("Yes"),
            "frn": raw["floating_rate"].eq("Yes"),
            "cmb": raw["cash_management_bill_cmb"].eq("Yes"),
            "announcement_date": pd.to_datetime(raw["announcemt_date"]),
            "issue_date": pd.to_datetime(raw["issue_date"]),
            "maturity_date": pd.to_datetime(raw["maturity_date"]),
        }
    )
    for col in VALUES:
        out[col] = pd.to_numeric(raw[col], errors="raise").astype(float)
    announced = available_instant(out["announcement_date"])
    results = available_instant(out["date"])
    for col in VALUES:
        out[f"{col}_available_at"] = announced if col in ANNOUNCED else results
    out = out.sort_values(["date", "cusip"]).reset_index(drop=True)
    return out[list(COLUMNS)]


def revisions(previous: pd.DataFrame, current: pd.DataFrame) -> dict[str, Any]:
    """Auctions whose values changed, or that disappeared, since the last snapshot."""
    key = ["date", "cusip"]
    cols = list(VALUES)
    old = previous.set_index(key)[cols]
    new = current.set_index(key)[cols]
    both = old.index.intersection(new.index)
    a, b = old.loc[both], new.loc[both]
    changed = ~((a == b) | (a.isna() & b.isna())).all(axis=1)
    gone = old.index.difference(new.index)
    return {
        "revised": int(changed.sum()),
        "deleted": len(gone),
        "sample": [f"{d.date()} {c}" for d, c in list(changed[changed].index)[:10]],
    }


__all__ = [
    "API_URL",
    "COLUMNS",
    "VALUES",
    "clean_rows",
    "coupon_years",
    "fetch_records",
    "revisions",
    "tenor_of",
]
