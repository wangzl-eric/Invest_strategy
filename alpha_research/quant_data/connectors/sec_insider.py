"""SEC insider transactions data sets (Forms 3, 4 and 5, as filed) and each issuer's SIC code (IDEA-084, G89).

The SEC flattens the XML part of every ownership filing (Forms 3, 4, 5 and their amendments) into eight tab-separated
tables and posts one zip a quarter, from 2006 Q1 (https://www.sec.gov/data-research/sec-markets-data/
insider-transactions-data-sets; readme https://www.sec.gov/files/insider_transactions_readme.pdf). A filing made
after 17:30 ET on a quarter's last business day is posted with the next quarter. Data are as filed: amendments are
separate rows and nothing is corrected.

Three tables are read:

- ``SUBMISSION``: one row per accession (filing date, period of report, document type, issuer CIK and symbol);
- ``REPORTINGOWNER``: one row per accession and reporting owner (relationship: officer, director, ten-percent owner,
  other). Names and street addresses of the owners are not kept;
- ``NONDERIV_TRANS``: one row per accession and non-derivative transaction (Table I: date, code, shares, price,
  acquired or disposed).

Each issuer's SIC code comes from EDGAR's submissions API (``data.sec.gov/submissions/CIK##########.json``), which
holds the company's current code, not a dated history.

The read-back check compares sample accessions with the original filing in the EDGAR archive
(``/Archives/edgar/data/<cik>/<accession>.txt``, the full submission text with the ownership XML inside).

Fair access (https://www.sec.gov/os/accessing-edgar-data): at most 10 requests a second and a declared User-Agent
with a contact. sec.gov refused a generic client name (403, 2026-12-09), so the User-Agent is the owner's
``SEC_USER_AGENT`` ("<name> <email>"), set in the repo-root ``.env`` that ``core.config`` loads. Without it no request
is sent, and there is no fallback. The value goes into the request header only: it is never printed, logged, put in an
exception, a manifest or a tracker event. The client paces itself at ``MAX_RATE``.
"""

from __future__ import annotations

import io
import os
import re
import threading
import time
import zipfile
from datetime import date
from typing import Any, Optional
from xml.etree import ElementTree

import pandas as pd
import requests

SEC = "https://www.sec.gov"
DATA_SETS = (
    SEC + "/files/structureddata/data/insider-transactions-data-sets/",
    SEC + "/files/datastandardsinnovation/data/insider-transactions-data-sets/",
)
SUBMISSIONS_API = "https://data.sec.gov/submissions/CIK{cik:010d}.json"
ARCHIVE = SEC + "/Archives/edgar/data/{cik}/{accession}.txt"
ENV_VAR = "SEC_USER_AGENT"
MAX_RATE = 5.0  # requests a second, half the SEC's limit
FIRST_QUARTER = "2006q1"

TABLES: dict[str, list[str]] = {
    "SUBMISSION": [
        "ACCESSION_NUMBER",
        "FILING_DATE",
        "PERIOD_OF_REPORT",
        "DATE_OF_ORIG_SUB",
        "NO_SECURITIES_OWNED",
        "NOT_SUBJECT_SEC16",
        "FORM3_HOLDINGS_REPORTED",
        "FORM4_TRANS_REPORTED",
        "DOCUMENT_TYPE",
        "ISSUERCIK",
        "ISSUERNAME",
        "ISSUERTRADINGSYMBOL",
        "AFF10B5ONE",
    ],
    "REPORTINGOWNER": [
        "ACCESSION_NUMBER",
        "RPTOWNERCIK",
        "RPTOWNER_RELATIONSHIP",
        "RPTOWNER_TITLE",
        "RPTOWNER_TXT",
    ],
    "NONDERIV_TRANS": [
        "ACCESSION_NUMBER",
        "NONDERIV_TRANS_SK",
        "SECURITY_TITLE",
        "TRANS_DATE",
        "DEEMED_EXECUTION_DATE",
        "TRANS_FORM_TYPE",
        "TRANS_CODE",
        "EQUITY_SWAP_INVOLVED",
        "TRANS_TIMELINESS",
        "TRANS_SHARES",
        "TRANS_PRICEPERSHARE",
        "TRANS_ACQUIRED_DISP_CD",
        "SHRS_OWND_FOLWNG_TRANS",
        "DIRECT_INDIRECT_OWNERSHIP",
        "NATURE_OF_OWNERSHIP",
    ],
}
#: the unique key of each table (readme section 3)
KEYS = {
    "SUBMISSION": ["ACCESSION_NUMBER"],
    "REPORTINGOWNER": ["ACCESSION_NUMBER", "RPTOWNERCIK"],
    "NONDERIV_TRANS": ["ACCESSION_NUMBER", "NONDERIV_TRANS_SK"],
}
#: columns that must be present in the published file (AFF10B5ONE exists only in the 2023+ files)
OPTIONAL = {"AFF10B5ONE"}
#: other spellings of a column seen in the published files, mapped to the name kept
ALIASES = {"FORM3_HOLDING_REPORTED": "FORM3_HOLDINGS_REPORTED"}
DATE_COLUMNS = {
    "FILING_DATE",
    "PERIOD_OF_REPORT",
    "DATE_OF_ORIG_SUB",
    "TRANS_DATE",
    "DEEMED_EXECUTION_DATE",
}
#: yes/no flags, published as 1/0 or true/false (both in the same 2026 file): kept as "1", "0" or "" (not reported)
FLAG_COLUMNS = {"AFF10B5ONE"}
FLAG_VALUES = {"1": "1", "TRUE": "1", "0": "0", "FALSE": "0", "": ""}
NUMBER_COLUMNS = {
    "NONDERIV_TRANS_SK",
    "TRANS_SHARES",
    "TRANS_PRICEPERSHARE",
    "SHRS_OWND_FOLWNG_TRANS",
}


class _Pacer:
    """At most ``rate`` requests a second across every caller in the process."""

    def __init__(self, rate: float = MAX_RATE):
        self.gap = 1.0 / rate
        self.next = 0.0
        self.lock = threading.Lock()

    def wait(self) -> None:
        with self.lock:
            now = time.monotonic()
            if now < self.next:
                time.sleep(self.next - now)
            self.next = max(now, self.next) + self.gap


PACER = _Pacer()


class Refused(RuntimeError):
    """sec.gov refused the client (HTTP 403): the User-Agent question goes to the owner."""


class NoUserAgent(RuntimeError):
    """``SEC_USER_AGENT`` is missing or malformed: the owner sets it in the repo-root ``.env``."""


def _load_env() -> None:
    """Load the shared ``.env`` into the environment (``core.config`` does it on import; existing values win)."""
    import core.config  # noqa: F401


def user_agent() -> str:
    """The owner's declared User-Agent. Raises ``NoUserAgent`` (never echoing the value) when unusable."""
    _load_env()
    value = os.environ.get(ENV_VAR, "").strip()
    if not value:
        raise NoUserAgent(
            f'{ENV_VAR} is not set: the owner sets it in the repo-root .env as "<name> <email>"; '
            "no request was sent"
        )
    if not value.isascii() or "@" not in value:
        raise NoUserAgent(
            f'{ENV_VAR} is set but is not an ASCII "<name> <email>" string (value not shown): the owner fixes '
            "it in the repo-root .env; no request was sent"
        )
    return value


def get(url: str, session: Optional[requests.Session] = None, retries: int = 4):
    """One paced GET with the declared User-Agent. 404 is returned to the caller; 403 raises ``Refused``."""
    http = session or requests
    agent = user_agent()  # before any HTTP call
    for attempt in range(retries):
        PACER.wait()
        try:
            r = http.get(
                url,
                headers={"User-Agent": agent, "Accept-Encoding": "gzip, deflate"},
                timeout=120,
            )
        except requests.RequestException:
            if attempt == retries - 1:
                raise
            time.sleep(2**attempt)
            continue
        if r.status_code == 403:
            raise Refused(
                f"403 from {url}: sec.gov refused the declared User-Agent ({ENV_VAR})"
            )
        if r.status_code == 404:
            return r
        if r.status_code in (429, 500, 502, 503, 504) and attempt < retries - 1:
            time.sleep(2 ** (attempt + 1))
            continue
        r.raise_for_status()
        return r
    raise RuntimeError("unreachable")


# ---------------------------------------------------------------------------
# Quarters and files
# ---------------------------------------------------------------------------


def quarter_name(year: int, q: int) -> str:
    return f"{year}q{q}"


def quarters(first: str = FIRST_QUARTER, last: Optional[str] = None) -> list[str]:
    """Every quarter from ``first`` to ``last`` (default: the quarter before today's)."""
    if last is None:
        today = date.today()
        q = (today.month - 1) // 3 + 1
        y, q = (today.year, q - 1) if q > 1 else (today.year - 1, 4)
        last = quarter_name(y, q)
    y0, q0 = int(first[:4]), int(first[5])
    y1, q1 = int(last[:4]), int(last[5])
    out = []
    y, q = y0, q0
    while (y, q) <= (y1, q1):
        out.append(quarter_name(y, q))
        y, q = (y, q + 1) if q < 4 else (y + 1, 1)
    return out


def quarter_window(name: str) -> tuple[pd.Timestamp, pd.Timestamp]:
    """First and last calendar day of a quarter."""
    start = pd.Timestamp(int(name[:4]), 3 * (int(name[5]) - 1) + 1, 1)
    return start, start + pd.offsets.QuarterEnd(0)


def file_name(quarter: str) -> str:
    return f"{quarter}_form345.zip"


def fetch_quarter(
    quarter: str, session: Optional[requests.Session] = None
) -> Optional[tuple[bytes, str]]:
    """One quarter's zip as received and the URL it came from, or None if no location has it."""
    for base in DATA_SETS:
        url = base + file_name(quarter)
        r = get(url, session)
        if r.status_code == 404:
            continue
        if not r.content.startswith(b"PK"):
            raise ValueError(f"{url} is not a zip file")
        return r.content, url
    return None


# ---------------------------------------------------------------------------
# Parsing
# ---------------------------------------------------------------------------


def parse_dates(text: pd.Series) -> tuple[pd.Series, int]:
    """``05-JAN-2006`` → Timestamp; returns the parsed series and the count of non-empty text that did not parse."""
    text = text.fillna("").str.strip()
    got = pd.to_datetime(text.str.title(), format="%d-%b-%Y", errors="coerce")
    return got, int(((text != "") & got.isna()).sum())


def _member(z: zipfile.ZipFile, table: str) -> str:
    for n in z.namelist():
        base = n.rsplit("/", 1)[-1].upper()
        if base in (f"{table}.TSV", f"{table}.TXT"):
            return n
    raise ValueError(f"no {table} table in the zip ({z.namelist()})")


def parse_quarter(blob: bytes) -> tuple[dict[str, pd.DataFrame], dict[str, int]]:
    """The three tables of one quarter, typed; and the count of unparseable values per column."""
    frames: dict[str, pd.DataFrame] = {}
    bad: dict[str, int] = {}
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        for table, cols in TABLES.items():
            raw = pd.read_csv(
                z.open(_member(z, table)),
                sep="\t",
                dtype=str,
                keep_default_na=False,
                quoting=3,  # csv.QUOTE_NONE: the files are plain tab-separated text
                encoding="utf-8",
                on_bad_lines="error",
            )
            raw.columns = [
                ALIASES.get(c.strip().upper(), c.strip().upper()) for c in raw.columns
            ]
            missing = [c for c in cols if c not in raw.columns and c not in OPTIONAL]
            if missing:
                raise ValueError(f"{table} lacks columns {missing}")
            out = pd.DataFrame(index=raw.index)
            for c in cols:
                col = (
                    raw[c].str.strip()
                    if c in raw.columns
                    else pd.Series("", index=raw.index)
                )
                if c in DATE_COLUMNS:
                    out[c], n = parse_dates(col)
                elif c in FLAG_COLUMNS:
                    out[c] = col.str.upper().map(FLAG_VALUES).fillna("")
                    n = int((~col.str.upper().isin(FLAG_VALUES)).sum())
                elif c in NUMBER_COLUMNS:
                    num = pd.to_numeric(col.replace({"": None}), errors="coerce")
                    n = int(((col != "") & num.isna()).sum())
                    out[c] = num
                else:
                    out[c], n = col, 0
                if n:
                    bad[f"{table}.{c}"] = n
            frames[table] = out.rename(columns=str.lower)
    return frames, bad


# ---------------------------------------------------------------------------
# Issuer SIC codes
# ---------------------------------------------------------------------------


def fetch_issuer(
    cik: int, session: Optional[requests.Session] = None
) -> dict[str, Any]:
    """The company fields of one CIK from the submissions API (``status`` 404 when EDGAR has none)."""
    r = get(SUBMISSIONS_API.format(cik=cik), session)
    if r.status_code == 404:
        return {"cik": cik, "status": 404}
    j = r.json()
    sic = str(j.get("sic") or "").strip()
    return {
        "cik": cik,
        "status": 200,
        "name": j.get("name"),
        "sic": int(sic) if sic.isdigit() else None,
        "sic_description": j.get("sicDescription") or None,
        "entity_type": j.get("entityType") or None,
        "tickers": ",".join(t for t in (j.get("tickers") or []) if t) or None,
        "exchanges": ",".join(e for e in (j.get("exchanges") or []) if e) or None,
    }


# ---------------------------------------------------------------------------
# Read-back from the original filing
# ---------------------------------------------------------------------------


def _text(node: Optional[ElementTree.Element], path: str) -> str:
    hit = node.find(path) if node is not None else None
    return (hit.text or "").strip() if hit is not None and hit.text else ""


def parse_original(text: str) -> list[dict[str, Any]]:
    """Table I transactions of one original filing (``<ownershipDocument>`` inside the submission text)."""
    m = re.search(r"<ownershipDocument>.*?</ownershipDocument>", text, re.S)
    if not m:
        raise ValueError("no ownershipDocument in the filing")
    doc = ElementTree.fromstring(m.group(0))
    out = []
    for t in doc.iter("nonDerivativeTransaction"):
        shares = _text(t, "transactionAmounts/transactionShares/value")
        price = _text(t, "transactionAmounts/transactionPricePerShare/value")
        out.append(
            {
                "trans_code": _text(t, "transactionCoding/transactionCode"),
                "trans_date": pd.to_datetime(
                    _text(t, "transactionDate/value")[:10], errors="coerce"
                ),
                "trans_shares": float(shares) if shares else None,
                "trans_pricepershare": float(price) if price else None,
                "trans_acquired_disp_cd": _text(
                    t, "transactionAmounts/transactionAcquiredDisposedCode/value"
                ),
            }
        )
    return out


def fetch_original(
    cik: int, accession: str, session: Optional[requests.Session] = None
) -> Optional[str]:
    """The full submission text of one filing, or None when the archive has no such file."""
    r = get(ARCHIVE.format(cik=int(cik), accession=accession), session)
    return None if r.status_code == 404 else r.text
